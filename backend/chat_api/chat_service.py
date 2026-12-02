import io
import json
import logging
import mimetypes
import re
from datetime import datetime
from pathlib import Path
from threading import Lock
from time import monotonic
from typing import Any, Dict, List, Optional, Tuple
from urllib.parse import urlparse
from uuid import uuid4

import docx2txt
import PyPDF2
from openai import OpenAI
from docx import Document as WordDocument
from docx.enum.text import WD_ALIGN_PARAGRAPH
from docx.shared import Pt
from reportlab.lib.colors import HexColor
from reportlab.lib.enums import TA_CENTER
from reportlab.lib.pagesizes import A4
from reportlab.lib.styles import ParagraphStyle, getSampleStyleSheet
from reportlab.lib.units import mm
from reportlab.pdfbase.cidfonts import UnicodeCIDFont
from reportlab.pdfbase.pdfmetrics import registerFont
from reportlab.platypus import Paragraph, SimpleDocTemplate, Spacer

from langchain_community.vectorstores import FAISS
from langchain_core.documents import Document
from langchain_openai import OpenAIEmbeddings

from .config import get_model_config


logger = logging.getLogger(__name__)


ANSWER_FORMAT_GUIDANCE = (
    "排版要求：简单问题直接回答；需要分步骤、分天、分主题或比较时，先用一两句概括，"
    "再用简短的 ## 小标题和 Markdown 列表分组。"
    "行程按“第 1 天”“第 2 天”分节，上午、下午等安排用列表呈现；"
    "每个列表项尽量只讲一个要点，避免连续的大段文字。"
    "关键结论或提醒可用 **加粗**，但不要整段加粗；不要为了排版虚构内容。"
)

try:
    from langchain_text_splitters import RecursiveCharacterTextSplitter
except ImportError:  # pragma: no cover
    from langchain.text_splitter import RecursiveCharacterTextSplitter


class ChatService:
    def _uses_deepseek(self) -> bool:
        hostname = urlparse(self.base_url).hostname or ""
        return hostname == "deepseek.com" or hostname.endswith(".deepseek.com")

    def _chat_completion_options(self, thinking: bool = False) -> Dict[str, Any]:
        # DeepSeek enables thinking by default; with a short output limit it may
        # spend every token on reasoning and return no visible answer.
        if self._uses_deepseek():
            if thinking:
                return {
                    "extra_body": {"thinking": {"type": "enabled"}},
                    "reasoning_effort": "low",
                }
            return {"extra_body": {"thinking": {"type": "disabled"}}}
        return {}

    def __init__(self, storage_dir: Path) -> None:
        self.base_dir = Path(__file__).resolve().parent.parent
        self.storage_dir = Path(storage_dir)
        self.kb_dir = self.storage_dir / "knowledge_base"
        self.kb_files_dir = self.kb_dir / "files"
        self.kb_texts_dir = self.kb_dir / "texts"
        self.kb_index_path = self.kb_dir / "index.json"
        self.sessions_path = self.storage_dir / "chat_sessions.json"

        for path in [self.storage_dir, self.kb_dir, self.kb_files_dir, self.kb_texts_dir]:
            path.mkdir(parents=True, exist_ok=True)

        config = get_model_config()
        self.api_key = config.chat_api_key
        self.base_url = config.chat_base_url
        self.chat_model = config.chat_model
        self.embedding_api_key = config.embedding_api_key
        self.embedding_base_url = config.embedding_base_url
        self.embedding_model = config.embedding_model

        self.client: Optional[OpenAI] = None
        if self.api_key:
            self.client = OpenAI(api_key=self.api_key, base_url=self.base_url)

        self.current_chat_id: Optional[str] = None
        self.current_chat_title: str = "新对话"
        self.current_messages: List[Dict[str, Any]] = []
        self.chat_sessions: Dict[str, Dict[str, Any]] = {}

        self.knowledge_base: Dict[str, Dict[str, Any]] = {}
        self.keyword_chunks: List[Document] = []
        self.retriever = None
        self.retrieval_status = "知识库为空"
        self.is_processing = False
        self._processing_lock = Lock()

        self._load_chat_sessions()
        self._load_knowledge_base()
        self.update_retriever()
        self.start_new_chat()

    def start_new_chat(self) -> Dict[str, Any]:
        self.current_chat_id = f"chat_{int(datetime.now().timestamp() * 1000)}"
        self.current_chat_title = "新对话"
        self.current_messages = []
        return {
            "chat_id": self.current_chat_id,
            "title": self.current_chat_title,
            "messages": self.current_messages,
        }

    def _begin_processing(self) -> bool:
        if not self._processing_lock.acquire(blocking=False):
            return False
        self.is_processing = True
        return True

    def _finish_processing(self) -> None:
        self.is_processing = False
        self._processing_lock.release()

    def get_current_chat(self) -> Dict[str, Any]:
        return {
            "success": True,
            "chat_id": self.current_chat_id,
            "title": self.current_chat_title,
            "messages": self._sanitize_session_messages(list(self.current_messages)),
            "is_processing": self.is_processing,
        }

    def _build_welcome_message(self) -> Dict[str, Any]:
        return {
            "id": f"msg_{uuid4().hex}",
            "role": "assistant",
            "content": (
                "# 欢迎使用智能问答助手\n\n"
                "- 支持上传 `TXT`、`MD`、`PDF`、`DOCX` 文档到知识库\n"
                "- 上传后可以直接围绕文档内容提问\n"
                "- 我会优先基于检索到的片段回答，并给出来源"
            ),
            "timestamp": self._time_string(),
            "is_welcome": True,
            "status": "",
            "sources": [],
            "retrieval_mode": "none",
        }

    def _message_error_result(self, status_text: str, error_code: str) -> Dict[str, Any]:
        return {
            "success": False,
            "answer": "",
            "status": status_text,
            "messages": self.current_messages,
            "chat_id": self.current_chat_id,
            "chat_title": self.current_chat_title,
            "sources": [],
            "retrieval_mode": "none",
            "error": error_code,
        }

    def _append_user_message(self, question: str, attachments: List[Dict[str, Any]]) -> Dict[str, Any]:
        user_message = {
            "id": f"msg_{uuid4().hex}",
            "role": "user",
            "content": question,
            "timestamp": self._time_string(),
            "attachments": self._attachment_metadata(attachments),
        }
        self.current_messages.append(user_message)
        return user_message

    def _append_assistant_message(
        self,
        answer: str,
        status_text: str,
        sources: List[Dict[str, Any]],
        retrieval_mode: str,
        response_seconds: Optional[float] = None,
        process_steps: Optional[List[Dict[str, Any]]] = None,
        reasoning_content: str = "",
        thinking_seconds: Optional[float] = None,
    ) -> Dict[str, Any]:
        assistant_message = {
            "id": f"msg_{uuid4().hex}",
            "role": "assistant",
            "content": answer,
            "timestamp": self._time_string(),
            "status": status_text,
            "sources": sources,
            "retrieval_mode": retrieval_mode,
            "is_welcome": False,
            "is_error": retrieval_mode == "error",
        }
        if response_seconds is not None:
            assistant_message["response_seconds"] = response_seconds
        if process_steps:
            assistant_message["process_steps"] = process_steps
        if reasoning_content:
            assistant_message["reasoning_content"] = reasoning_content
        if thinking_seconds is not None:
            assistant_message["thinking_seconds"] = thinking_seconds
        self.current_messages.append(assistant_message)
        self._refresh_chat_title()
        self._save_current_chat()
        return assistant_message

    def _build_system_prompt(self, docs: List[Document]) -> str:
        if docs:
            context = self._format_docs_for_prompt(docs)
            return (
                "你是一个基于知识库回答问题的中文 AI 助手。\n"
                "回答要求：\n"
                "1. 优先依据提供的文档片段回答问题。\n"
                "2. 使用自然、清晰、好读的中文。\n"
                "3. 不要编造文档中不存在的事实。\n"
                "4. 如果证据不足，要明确说明信息不足。\n"
                "5. 如果涉及数学公式，行内使用 $...$，独立公式使用 $$...$$。\n"
                "6. 不要额外输出“来源”“参考文档”等小节。\n"
                f"{ANSWER_FORMAT_GUIDANCE}\n\n"
                f"当前检索到的上下文：\n{context}"
            )

        return (
            "你是一个专业、友好的中文 AI 助手。\n"
            "当前没有可用的知识库文档，请直接基于通用能力回答用户问题。\n"
            "回答要求：\n"
            "1. 使用自然、清晰的中文。\n"
            f"2. {ANSWER_FORMAT_GUIDANCE}\n"
            "3. 如涉及数学公式，行内使用 $...$，独立公式使用 $$...$$。"
        )

    def _build_completion_payload(self, question: str, docs: List[Document]) -> List[Dict[str, str]]:
        history_messages = self._build_recent_history()
        system_prompt = self._build_system_prompt(docs)
        return [
            {"role": "system", "content": system_prompt},
            *history_messages,
            {"role": "user", "content": question},
        ]

    def _stream_text_chunks(self, text: str, chunk_size: int = 14):
        content = text or ""
        for start in range(0, len(content), chunk_size):
            yield content[start:start + chunk_size]

    def _build_history_text(self) -> str:
        messages = [msg for msg in self.current_messages if not msg.get("is_welcome")]
        if messages and messages[-1].get("role") == "user":
            messages = messages[:-1]

        history_lines: List[str] = []
        for message in messages[-8:]:
            role = "用户" if message.get("role") == "user" else "助手"
            content = (message.get("content") or "").strip()
            if content:
                history_lines.append(f"{role}: {content}")
        return "\n".join(history_lines)

    def _compose_prompt(self, question: str, docs: List[Document]) -> str:
        sections: List[str] = []

        if docs:
            sections.append("你是一个基于知识库回答问题的中文 AI 助手。")
            sections.append(
                "回答要求：\n"
                "1. 优先依据提供的文档片段回答问题。\n"
                "2. 用自然、清晰、好读的中文回答。\n"
                "3. 不要编造文档中不存在的事实。\n"
                "4. 如果证据不足，要明确说明信息不足。\n"
                "5. 涉及数学公式时，行内使用 $...$，独立公式使用 $$...$$。\n"
                "6. 不要额外输出“来源”“参考文档”等小节。\n"
                f"{ANSWER_FORMAT_GUIDANCE}"
            )
            sections.append(f"当前检索到的上下文：\n{self._format_docs_for_prompt(docs)}")
        else:
            sections.append("你是一个专业、友好的中文 AI 助手。")
            sections.append("当前没有可用知识库文档，请直接基于你的通用知识回答用户问题。")
            sections.append(
                "回答要求：\n"
                "1. 用自然、清晰的中文回答。\n"
                f"2. {ANSWER_FORMAT_GUIDANCE}\n"
                "3. 保持内容准确、具体，不要用空洞的小节填充回答。\n"
                "4. 涉及数学公式时，行内使用 $...$，独立公式使用 $$...$$。"
            )

        history_text = self._build_history_text()
        if history_text:
            sections.append(f"对话历史：\n{history_text}")

        sections.append(f"用户问题：\n{question}")
        return "\n\n".join(sections)

    def _extract_response_text(self, response: Any) -> str:
        text = (getattr(response, "output_text", "") or "").strip()
        if text:
            return text

        output = getattr(response, "output", None) or []
        chunks: List[str] = []
        for item in output:
            content = getattr(item, "content", None) or []
            for part in content:
                part_text = getattr(part, "text", "")
                if part_text:
                    chunks.append(part_text)
        return "".join(chunks).strip()

    def edit_message(self, message_id: str, question: str) -> Dict[str, Any]:
        question = (question or "").strip()
        if not question:
            return {"success": False, "error": "消息不能为空。"}
        if self.is_processing:
            return {"success": False, "error": "请等待当前回复完成。"}
        target_index = next(
            (index for index, message in enumerate(self.current_messages)
             if message.get("id") == message_id and message.get("role") == "user"),
            None,
        )
        if target_index is None:
            return {"success": False, "error": "未找到这条用户消息。"}

        original_messages = self.current_messages
        original_title = self.current_chat_title
        backup_id = f"chat_{uuid4().hex}"
        now_iso = datetime.now().isoformat()
        self.chat_sessions[backup_id] = {
            "id": backup_id,
            "title": f"{original_title}（编辑前）",
            "messages": original_messages,
            "created_at": now_iso,
            "updated_at": now_iso,
        }
        self._persist_chat_sessions()
        self.current_messages = original_messages[:target_index]
        try:
            result = self.send_message(question)
            if not result.get("success"):
                self.current_messages = original_messages
                self.current_chat_title = original_title
                del self.chat_sessions[backup_id]
                self._persist_chat_sessions()
            return result
        except Exception:
            self.current_messages = original_messages
            self.current_chat_title = original_title
            del self.chat_sessions[backup_id]
            self._persist_chat_sessions()
            raise

    def send_message(self, question: str, attachments: Optional[List[Dict[str, Any]]] = None) -> Dict[str, Any]:
        response_started_at = monotonic()
        question = (question or "").strip()
        attachments = self._normalize_attachments(attachments)
        if not question:
            return {
                "success": False,
                "answer": "",
                "status": "请输入问题后再发送。",
                "messages": self.current_messages,
                "chat_id": self.current_chat_id,
                "chat_title": self.current_chat_title,
                "sources": [],
                "retrieval_mode": "none",
                "error": "empty_question",
            }

        if not self._begin_processing():
            return {
                "success": False,
                "answer": "",
                "status": "上一条消息仍在处理中，请稍候。",
                "messages": self.current_messages,
                "chat_id": self.current_chat_id,
                "chat_title": self.current_chat_title,
                "sources": [],
                "retrieval_mode": "none",
                "error": "busy",
            }

        try:
            self.current_messages.append(
                {
                    "id": f"msg_{uuid4().hex}",
                    "role": "user",
                    "content": question,
                    "timestamp": self._time_string(),
                    "attachments": self._attachment_metadata(attachments),
                }
            )

            answer, status_text, sources, retrieval_mode = self.generate_response_strict(
                question, self._attachment_context(attachments)
            )
            assistant_message = {
                "id": f"msg_{uuid4().hex}",
                "role": "assistant",
                "content": answer,
                "timestamp": self._time_string(),
                "status": status_text,
                "sources": sources,
                "retrieval_mode": retrieval_mode,
                "is_welcome": False,
                "is_error": retrieval_mode == "error",
                "response_seconds": round(monotonic() - response_started_at, 1),
            }
            self.current_messages.append(assistant_message)

            self._refresh_chat_title()
            self._save_current_chat()

            return {
                "success": True,
                "answer": answer,
                "status": status_text,
                "messages": self.current_messages,
                "chat_id": self.current_chat_id,
                "chat_title": self.current_chat_title,
                "sources": sources,
                "retrieval_mode": retrieval_mode,
                "error": "",
            }
        finally:
            self._finish_processing()

    def stream_message_events(
        self,
        question: str,
        attachments: Optional[List[Dict[str, Any]]] = None,
        retry: bool = False,
        edit_message_id: str = "",
    ):
        question = (question or "").strip()
        attachments = self._normalize_attachments(attachments)
        if not question:
            yield {"event": "error", "success": False, "error": "请输入问题后再发送。", "code": "empty_question"}
            return
        if not self._begin_processing():
            yield {"event": "error", "success": False, "error": "上一条消息仍在处理中，请稍候。", "code": "busy"}
            return

        answer = ""
        reasoning_content = ""
        thinking_seconds: Optional[float] = None
        response_started_at = monotonic()
        process_steps: List[Dict[str, Any]] = []
        first_content_received = False
        first_reasoning_received = False
        model_started_at: Optional[float] = None

        def record_step(label: str) -> None:
            process_steps.append({"label": label, "seconds": round(monotonic() - response_started_at, 1)})

        sources: List[Dict[str, Any]] = []
        stream = None
        message_saved = False
        user_message_added = False
        try:
            if edit_message_id:
                target_index = next(
                    (index for index, message in enumerate(self.current_messages)
                     if message.get("id") == edit_message_id and message.get("role") == "user"),
                    None,
                )
                if target_index is None:
                    yield {"event": "error", "success": False, "error": "未找到要编辑的消息。"}
                    return
                original_messages = list(self.current_messages)
                backup_id = f"chat_{uuid4().hex}"
                now_iso = datetime.now().isoformat()
                self.chat_sessions[backup_id] = {
                    "id": backup_id,
                    "title": f"{self.current_chat_title}（编辑前）",
                    "messages": original_messages,
                    "created_at": now_iso,
                    "updated_at": now_iso,
                }
                self._persist_chat_sessions()
                self.current_messages = original_messages[:target_index]
            if retry and len(self.current_messages) >= 2:
                previous_user, previous_answer = self.current_messages[-2:]
                if (previous_user.get("role") == "user"
                        and previous_user.get("content") == question
                        and previous_answer.get("role") == "assistant"
                        and previous_answer.get("retrieval_mode") in {"error", "interrupted"}):
                    del self.current_messages[-2:]
            self._append_user_message(question, attachments)
            user_message_added = True
            record_step("已接收问题")
            if attachments:
                record_step(f"已读取本条消息的 {len(attachments)} 个附件")
            yield {
                "event": "start",
                "success": True,
                "chat_id": self.current_chat_id,
                "chat_title": self.current_chat_title,
                "messages": list(self.current_messages),
            }

            docs, retrieval_mode, status_text = self._retrieve(question)
            sources = self._build_sources(docs)
            record_step(f"知识库检索完成，找到 {len(docs)} 条相关片段" if docs else "知识库检索完成，未找到相关片段")
            if not self.client:
                raise RuntimeError("模型服务未配置，请检查 API Key。")

            prompt = self._compose_prompt(question, docs)
            attachment_context = self._attachment_context(attachments)
            if attachment_context:
                prompt += f"\n\n以下文件仅供本条消息参考，不属于全局知识库：\n{attachment_context}"
            enable_model_reasoning = self._uses_deepseek()
            model_started_at = monotonic()
            stream = self.client.chat.completions.create(
                model=self.chat_model,
                messages=[{"role": "user", "content": prompt}],
                temperature=0.2,
                max_tokens=8192 if enable_model_reasoning else 1800,
                stream=True,
                **self._chat_completion_options(thinking=enable_model_reasoning),
            )
            record_step("已连接模型，等待回答")
            for chunk in stream:
                choices = getattr(chunk, "choices", None) or []
                if not choices:
                    continue
                reasoning_delta = getattr(choices[0].delta, "reasoning_content", None)
                if reasoning_delta:
                    if not first_reasoning_received:
                        first_reasoning_received = True
                        record_step("开始接收模型思考内容")
                    reasoning_content += reasoning_delta
                    yield {"event": "reasoning_delta", "delta": reasoning_delta}
                delta = getattr(choices[0].delta, "content", None)
                if delta:
                    if not first_content_received:
                        first_content_received = True
                        if reasoning_content and model_started_at is not None:
                            thinking_seconds = round(monotonic() - model_started_at, 1)
                            yield {"event": "reasoning_done", "seconds": thinking_seconds}
                        record_step("开始接收回答正文")
                    answer += delta
                    yield {"event": "delta", "delta": delta}

            answer = answer.strip()
            if not answer:
                raise RuntimeError("模型没有返回内容。")
            if not docs:
                status_text = "当前未使用知识库，已按通用对话模式回答。"
                sources = []
                retrieval_mode = "general"

            record_step("回答生成完成")
            assistant_message = self._append_assistant_message(
                answer, status_text, sources, retrieval_mode,
                response_seconds=round(monotonic() - response_started_at, 1),
                process_steps=process_steps,
                reasoning_content=reasoning_content,
                thinking_seconds=thinking_seconds,
            )
            message_saved = True
            yield {
                "event": "done",
                "success": True,
                "answer": answer,
                "status": status_text,
                "sources": sources,
                "retrieval_mode": retrieval_mode,
                "chat_id": self.current_chat_id,
                "chat_title": self.current_chat_title,
                "message_id": assistant_message["id"],
                "messages": list(self.current_messages),
            }
        except Exception:
            logger.exception("stream_message_events failed")
            record_step("回答生成中断")
            error_text = answer.strip() or "回答生成失败，请检查模型连接后重试。"
            assistant_message = self._append_assistant_message(
                error_text, "生成中断", sources, "error",
                response_seconds=round(monotonic() - response_started_at, 1),
                process_steps=process_steps,
                reasoning_content=reasoning_content,
                thinking_seconds=thinking_seconds,
            )
            message_saved = True
            yield {
                "event": "error",
                "success": False,
                "error": "回答生成中断，请重试。",
                "answer": error_text,
                "chat_id": self.current_chat_id,
                "chat_title": self.current_chat_title,
                "message_id": assistant_message["id"],
                "messages": list(self.current_messages),
            }
        finally:
            try:
                if stream is not None:
                    close = getattr(stream, "close", None)
                    if callable(close):
                        try:
                            close()
                        except Exception:
                            pass
                if user_message_added and not message_saved:
                    record_step("已停止生成")
                    self._append_assistant_message(
                        answer.strip() or "生成已停止。", "已停止生成", sources, "interrupted",
                        response_seconds=round(monotonic() - response_started_at, 1),
                        process_steps=process_steps,
                        reasoning_content=reasoning_content,
                        thinking_seconds=thinking_seconds,
                    )
            finally:
                self._finish_processing()

    def generate_response(self, question: str) -> Tuple[str, str, List[Dict[str, Any]], str]:
        docs, retrieval_mode, status_text = self._retrieve(question)
        sources = self._build_sources(docs)
        has_docs = bool(docs)

        if not self.client:
            return self._fallback_answer(question, docs, status_text, retrieval_mode)

        system_prompt = self._build_system_prompt(docs)

        history_messages = self._build_recent_history()
        payload = [{"role": "system", "content": system_prompt}, *history_messages, {"role": "user", "content": question}]

        try:
            completion = self.client.chat.completions.create(
                model=self.chat_model,
                messages=payload,
                temperature=0.2,
                max_tokens=1800,
                **self._chat_completion_options(),
            )
            answer = (completion.choices[0].message.content or "").strip()
            if not answer:
                return self._fallback_answer(question, docs, status_text, retrieval_mode)
            if has_docs and self._looks_like_unhelpful_answer(answer):
                fallback_answer, _, fallback_sources, _ = self._fallback_answer(
                    question,
                    docs,
                    status_text,
                    retrieval_mode,
                )
                improved_status = f"{status_text}；模型回答未充分利用检索结果，已自动回退为片段总结。"
                return fallback_answer, improved_status, fallback_sources, retrieval_mode
            if not has_docs:
                general_status = "当前未使用知识库，已直接按通用对话模式回答。"
                return answer, general_status, [], "general"
            return answer, status_text, sources, retrieval_mode
        except Exception as exc:
            fallback_answer, _, fallback_sources, _ = self._fallback_answer(question, docs, status_text, "error")
            error_status = f"{status_text}；模型调用失败，已退回知识片段摘要模式: {exc}"
            return fallback_answer, error_status, fallback_sources, "error"

    def generate_response_v2(self, question: str) -> Tuple[str, str, List[Dict[str, Any]], str]:
        docs, retrieval_mode, status_text = self._retrieve(question)
        sources = self._build_sources(docs)
        has_docs = bool(docs)

        if not self.client:
            return self._fallback_answer(question, docs, status_text, retrieval_mode)

        try:
            response = self.client.responses.create(
                model=self.chat_model,
                input=[{"role": "user", "content": self._compose_prompt(question, docs)}],
                max_output_tokens=1800,
            )
            answer = self._extract_response_text(response)
            if not answer:
                raise RuntimeError("Empty model response")

            if has_docs and self._looks_like_unhelpful_answer(answer):
                fallback_answer, _, fallback_sources, _ = self._fallback_answer(
                    question,
                    docs,
                    status_text,
                    retrieval_mode,
                )
                improved_status = f"{status_text}；模型回答未充分利用检索结果，已自动回退为片段总结。"
                return fallback_answer, improved_status, fallback_sources, retrieval_mode

            if not has_docs:
                return answer, "当前未使用知识库，已直接按通用对话模式回答。", [], "general"

            return answer, status_text, sources, retrieval_mode
        except Exception as exc:
            if has_docs:
                fallback_answer, _, fallback_sources, _ = self._fallback_answer(question, docs, status_text, "error")
                error_status = f"{status_text}；模型调用失败，已回退到知识片段摘要模式: {exc}"
                return fallback_answer, error_status, fallback_sources, "error"

            return (
                "当前模型接口不可用，请先检查 API Key、模型权限或额度后再试。",
                f"模型调用失败: {exc}",
                [],
                "error",
            )

    def generate_response_strict(self, question: str, attachment_context: str = "") -> Tuple[str, str, List[Dict[str, Any]], str]:
        docs, retrieval_mode, status_text = self._retrieve(question)
        sources = self._build_sources(docs)

        if not self.client:
            message = "模型客户端未配置，无法回答。"
            return message, message, sources, "error"

        prompt = self._compose_prompt(question, docs)
        if attachment_context:
            prompt += f"\n\n以下文件仅供本条消息参考，不属于全局知识库：\n{attachment_context}"
        try:
            completion = self.client.chat.completions.create(
                model=self.chat_model,
                messages=[{"role": "user", "content": prompt}],
                temperature=0.2,
                max_tokens=1800,
                **self._chat_completion_options(),
            )
            answer = (completion.choices[0].message.content or "").strip()
            if not answer:
                message = "模型未返回内容。"
                return message, message, sources, "error"

            if not docs:
                return answer, "当前未使用知识库，已按通用对话模式回答。", [], "general"

            return answer, status_text, sources, retrieval_mode
        except Exception as exc:
            message = f"模型调用失败: {exc}"
            return message, message, sources, "error"

    def _fallback_answer(
        self,
        question: str,
        docs: List[Document],
        status_text: str,
        retrieval_mode: str,
    ) -> Tuple[str, str, List[Dict[str, Any]], str]:
        if not docs:
            answer = (
                "当前没有检索到可用文档内容，而且模型接口暂时不可用，所以我现在还不能稳定回答这个问题。\n\n"
                "你可以先检查模型配置，或者先上传文档后再继续提问。"
            )
            return answer, status_text, [], "general"

        sources = self._build_sources(docs)
        top_excerpt = sources[0]["excerpt"].replace("\n", " ").strip()
        answer = (
            f"我先根据文档里最相关的内容回答你：{top_excerpt}\n\n"
            "当前模型接口暂时不可用，所以这里返回的是基于检索片段整理出的简要结论。"
        )
        return answer, status_text, sources, retrieval_mode

    def _normalize_attachments(self, attachments: Optional[List[Dict[str, Any]]]) -> List[Dict[str, Any]]:
        normalized: List[Dict[str, Any]] = []
        for item in attachments or []:
            if not isinstance(item, dict):
                continue
            name = str(item.get("name") or "").strip()
            if not name:
                continue
            cleaned = {
                "name": name,
                "type_label": str(item.get("type_label") or "文件").strip() or "文件",
            }
            file_id = str(item.get("file_id") or "").strip()
            if file_id:
                cleaned["file_id"] = file_id
            local_id = str(item.get("local_id") or "").strip()
            if local_id:
                cleaned["local_id"] = local_id
            content = str(item.get("content") or "").strip()
            if content:
                cleaned["content"] = content[:12000]
            normalized.append(cleaned)
        return normalized

    def _attachment_metadata(self, attachments: List[Dict[str, Any]]) -> List[Dict[str, Any]]:
        return [{key: value for key, value in item.items() if key != "content"} for item in attachments]

    def _attachment_context(self, attachments: List[Dict[str, Any]]) -> str:
        return "\n\n".join(
            f"文件：{item['name']}\n{item['content']}"
            for item in attachments if item.get("content")
        )

    def get_source_file(self, file_id: Optional[str] = None, file_name: Optional[str] = None) -> Dict[str, Any]:
        file_info: Optional[Dict[str, Any]] = None

        if file_id:
            file_info = self.knowledge_base.get(file_id)

        if not file_info and file_name:
            matches = [
                info for info in self.knowledge_base.values()
                if info.get("name") == file_name
            ]
            if matches:
                matches.sort(key=lambda item: item.get("upload_time", ""), reverse=True)
                file_info = matches[0]

        if not file_info:
            return {"success": False, "error": "未找到对应的源文件。"}

        original_path = self.kb_files_dir / file_info.get("stored_name", "")
        if not original_path.exists():
            return {"success": False, "error": "源文件已不存在。"}

        content_type = mimetypes.guess_type(file_info.get("name", ""))[0] or "application/octet-stream"
        return {
            "success": True,
            "path": str(original_path),
            "filename": file_info.get("name", original_path.name),
            "content_type": content_type,
        }

    def get_file_preview(self, file_id: str) -> Dict[str, Any]:
        file_info = self.knowledge_base.get(file_id)
        if not file_info:
            return {"success": False, "error": "文件不存在。"}
        content = file_info.get("content") or ""
        return {
            "success": True,
            "name": file_info.get("name", ""),
            "text": content[:100000],
            "truncated": len(content) > 100000,
        }

    def _build_recent_history(self) -> List[Dict[str, str]]:
        history: List[Dict[str, str]] = []
        valid_messages = [msg for msg in self.current_messages if not msg.get("is_welcome")]
        for message in valid_messages[-8:]:
            history.append({"role": message["role"], "content": message["content"]})
        return history

    def _retrieve(self, question: str) -> Tuple[List[Document], str, str]:
        if not self.knowledge_base:
            return [], "none", "当前知识库为空，请先上传文档。"

        docs: List[Document] = []
        mode = "keyword"
        status = self.retrieval_status

        if self.retriever is not None:
            try:
                docs = self.retriever.invoke(question) or []
                mode = "vector"
                status = f"已通过向量检索命中 {len(docs)} 个相关片段。"
            except Exception as exc:
                status = f"向量检索失败，已自动切换到关键词检索: {exc}"

        if not docs:
            docs = self._keyword_retrieve(question)
            if docs:
                mode = "keyword"
                status = f"已通过关键词检索命中 {len(docs)} 个相关片段。"
            else:
                mode = "none"
                status = "知识库中暂未找到与当前问题直接相关的片段。"

        return docs, mode, status

    def _keyword_retrieve(self, question: str, top_k: int = 4) -> List[Document]:
        query = (question or "").lower().strip()
        if not query or not self.keyword_chunks:
            return []

        tokens = re.findall(r"[\u4e00-\u9fffA-Za-z0-9_]+", query)
        tokens = [token for token in tokens if len(token) > 1]

        scored_docs: List[Tuple[int, Document]] = []
        for doc in self.keyword_chunks:
            content = (doc.page_content or "").lower()
            score = 0

            if query in content:
                score += 10

            for token in tokens:
                if token in content:
                    score += 2

            if score > 0:
                scored_docs.append((score, doc))

        scored_docs.sort(key=lambda item: item[0], reverse=True)
        return [doc for _, doc in scored_docs[:top_k]]

    def _format_docs_for_prompt(self, docs: List[Document]) -> str:
        if not docs:
            return "没有检索到相关文档片段。"

        formatted = []
        for index, doc in enumerate(docs, start=1):
            metadata = doc.metadata or {}
            source = metadata.get("source", "未知文件")
            chunk_index = metadata.get("chunk_index", index)
            snippet = (doc.page_content or "").strip()
            formatted.append(
                f"[片段 {index} | 文件: {source} | 段落: {chunk_index}]\n{snippet}"
            )
        return "\n\n".join(formatted)

    def _build_sources(self, docs: List[Document]) -> List[Dict[str, Any]]:
        sources: List[Dict[str, Any]] = []
        seen = set()

        for doc in docs:
            metadata = doc.metadata or {}
            key = (metadata.get("file_id"), metadata.get("chunk_index"))
            if key in seen:
                continue
            seen.add(key)
            sources.append(
                {
                    "file_id": metadata.get("file_id"),
                    "file_name": metadata.get("source", "未知文件"),
                    "chunk_index": metadata.get("chunk_index", 1),
                    "excerpt": (doc.page_content or "").strip()[:180],
                }
            )

        return sources

    def _looks_like_unhelpful_answer(self, answer: str) -> bool:
        lowered = answer.lower()
        markers = [
            "没有直接依据",
            "无法理解",
            "无法回答",
            "无法确定",
            "未找到",
            "没有相关信息",
            "抱歉",
        ]
        return any(marker in lowered for marker in markers)

    def add_to_knowledge_base(self, file_content: bytes, filename: str) -> Dict[str, Any]:
        content, message = self.process_file_content(file_content, filename)
        if not content:
            return {
                "success": False,
                "error": message,
                "files": self.get_knowledge_base(),
                "knowledge_base": self.get_knowledge_base(),
            }

        file_id = f"kb_{uuid4().hex}"
        safe_name = self._safe_filename(filename)
        original_path = self.kb_files_dir / f"{file_id}_{safe_name}"
        text_path = self.kb_texts_dir / f"{file_id}.txt"

        original_path.write_bytes(file_content)
        text_path.write_text(content, encoding="utf-8")

        chunks = self._split_text(content, file_id=file_id, source=filename)
        metadata = {
            "id": file_id,
            "name": filename,
            "stored_name": original_path.name,
            "text_name": text_path.name,
            "size": len(file_content),
            "content_length": len(content),
            "chunk_count": len(chunks),
            "upload_time": datetime.now().isoformat(),
            "is_local": False,
            "content": content,
        }
        self.knowledge_base[file_id] = metadata
        self._persist_knowledge_base()
        self.update_retriever()

        return {
            "success": True,
            "message": message,
            "file_id": file_id,
            "retriever_ready": self.retriever is not None,
            "retrieval_status": self.retrieval_status,
            "file": self._public_file_info(metadata),
            "files": self.get_knowledge_base(),
            "knowledge_base": self.get_knowledge_base(),
        }

    def remove_from_knowledge_base(self, file_id: str) -> Dict[str, Any]:
        file_info = self.knowledge_base.get(file_id)
        if not file_info:
            return {
                "success": False,
                "error": "文件不存在。",
                "files": self.get_knowledge_base(),
                "knowledge_base": self.get_knowledge_base(),
            }

        original_path = self.kb_files_dir / file_info.get("stored_name", "")
        text_path = self.kb_texts_dir / file_info.get("text_name", "")
        if original_path.exists():
            original_path.unlink()
        if text_path.exists():
            text_path.unlink()

        del self.knowledge_base[file_id]
        self._persist_knowledge_base()
        self.update_retriever()

        return {
            "success": True,
            "message": f"已从知识库删除 {file_info['name']}",
            "files": self.get_knowledge_base(),
            "knowledge_base": self.get_knowledge_base(),
        }

    def get_knowledge_base(self) -> List[Dict[str, Any]]:
        files = [self._public_file_info(item) for item in self.knowledge_base.values()]
        files.sort(key=lambda item: item["upload_time"], reverse=True)
        return files

    def process_file_content(self, file_content: bytes, filename: str) -> Tuple[str, str]:
        extension = Path(filename).suffix.lower()
        try:
            if extension in {".txt", ".md"}:
                text = self._decode_text(file_content)
            elif extension == ".pdf":
                text = self._extract_pdf_text(file_content)
            elif extension == ".docx":
                text = self._extract_docx_text(file_content)
            elif extension == ".doc":
                return "", "暂不支持解析 .doc 老式 Word 文档，请另存为 .docx 后再上传。"
            else:
                return "", "暂不支持该文件格式。"

            cleaned = self._normalize_text(text)
            if len(cleaned) < 5:
                return "", f"{filename} 内容过短或无法提取有效文本。"
            return cleaned, f"已成功解析 {filename}，共提取 {len(cleaned)} 个字符。"
        except Exception as exc:
            return "", f"解析 {filename} 失败: {exc}"

    def update_retriever(self) -> None:
        documents = self._all_documents()
        self.keyword_chunks = documents

        if not documents:
            self.retriever = None
            self.retrieval_status = "知识库为空"
            return

        if not self.embedding_api_key:
            self.retriever = None
            self.retrieval_status = "未配置向量检索所需的 API Key，已启用关键词检索。"
            return

        try:
            embeddings = OpenAIEmbeddings(
                api_key=self.embedding_api_key,
                base_url=self.embedding_base_url,
                model=self.embedding_model,
            )
            vector_store = FAISS.from_documents(documents, embeddings)
            self.retriever = vector_store.as_retriever(search_kwargs={"k": 4})
            self.retrieval_status = f"知识库已就绪，共建立 {len(documents)} 个检索片段。"
        except Exception as exc:
            self.retriever = None
            self.retrieval_status = f"向量索引构建失败，已回退到关键词检索: {exc}"

    def search_messages(self, query: str) -> Dict[str, Any]:
        query = (query or "").strip().lower()
        if not query:
            return {"messages": self.current_messages, "count": len(self.current_messages)}

        matched: List[Dict[str, Any]] = []
        all_sessions = {**self.chat_sessions}

        if self.current_chat_id and self.current_messages:
            all_sessions[self.current_chat_id] = {
                "id": self.current_chat_id,
                "title": self.current_chat_title,
                "messages": self.current_messages,
            }

        for session in all_sessions.values():
            for message in session.get("messages", []):
                if query in (message.get("content") or "").lower():
                    matched.append(
                        {
                            **message,
                            "chat_id": session.get("id"),
                            "chat_title": session.get("title", "未命名对话"),
                        }
                    )

        return {"messages": matched, "count": len(matched)}

    def get_chat_sessions(self) -> List[Dict[str, Any]]:
        sessions = []
        for chat_id, session in self.chat_sessions.items():
            sessions.append(
                {
                    "id": chat_id,
                    "title": session.get("title", "未命名对话"),
                    "updated_at": session.get("updated_at", ""),
                    "message_count": len(
                        [msg for msg in session.get("messages", []) if not msg.get("is_welcome")]
                    ),
                }
            )
        sessions.sort(key=lambda item: item.get("updated_at", ""), reverse=True)
        return sessions

    def load_chat_session(self, chat_id: str) -> Dict[str, Any]:
        if not self._processing_lock.acquire(blocking=False):
            return {"success": False, "error": "上一条消息仍在处理中，请稍候。", "code": "busy"}
        try:
            return self._load_chat_session_unlocked(chat_id)
        finally:
            self._processing_lock.release()

    def _load_chat_session_unlocked(self, chat_id: str) -> Dict[str, Any]:
        session = self.chat_sessions.get(chat_id)
        if not session:
            return {"success": False, "error": "会话不存在。"}

        self.current_chat_id = chat_id
        self.current_chat_title = session.get("title", "未命名对话")
        self.current_messages = self._sanitize_session_messages(session.get("messages", []))
        return {
            "success": True,
            "chat_id": chat_id,
            "title": self.current_chat_title,
            "messages": self.current_messages,
        }

    def delete_chat_session(self, chat_id: str) -> Dict[str, Any]:
        if not self._processing_lock.acquire(blocking=False):
            return {"success": False, "error": "上一条消息仍在处理中，请稍候。", "code": "busy"}
        try:
            return self._delete_chat_session_unlocked(chat_id)
        finally:
            self._processing_lock.release()

    def _delete_chat_session_unlocked(self, chat_id: str) -> Dict[str, Any]:
        if chat_id not in self.chat_sessions:
            return {"success": False, "error": "会话不存在。"}

        del self.chat_sessions[chat_id]
        self._persist_chat_sessions()

        if self.current_chat_id == chat_id:
            self.start_new_chat()

        return {"success": True, "message": "会话已删除。"}

    def clear_chat(self) -> Dict[str, Any]:
        if not self._processing_lock.acquire(blocking=False):
            return {"success": False, "error": "上一条消息仍在处理中，请稍候。", "code": "busy"}
        try:
            return self._clear_chat_unlocked()
        finally:
            self._processing_lock.release()

    def _clear_chat_unlocked(self) -> Dict[str, Any]:
        if self._has_meaningful_messages(self.current_messages):
            self._save_current_chat()
        result = self.start_new_chat()
        return {"success": True, "message": "已开始新对话。", **result}

    def export_chat(self, chat_id: Optional[str], format_type: str = "md") -> Dict[str, Any]:
        target_id = chat_id or self.current_chat_id
        if not target_id:
            return {"success": False, "error": "没有可导出的会话。"}

        if target_id == self.current_chat_id:
            session = {
                "title": self.current_chat_title,
                "messages": self.current_messages,
            }
        else:
            session = self.chat_sessions.get(target_id)

        if not session:
            return {"success": False, "error": "会话不存在。"}

        title = session.get("title", "chat")
        messages = [msg for msg in session.get("messages", []) if not msg.get("is_welcome")]
        filename_base = self._safe_filename(title) or "chat"

        if format_type == "txt":
            content = self._export_txt(title, messages)
            return {
                "success": True,
                "filename": f"{filename_base}.txt",
                "content": content,
                "content_type": "text/plain; charset=utf-8",
            }

        if format_type == "json":
            content = json.dumps({"title": title, "messages": messages}, ensure_ascii=False, indent=2)
            return {
                "success": True,
                "filename": f"{filename_base}.json",
                "content": content,
                "content_type": "application/json; charset=utf-8",
            }

        if format_type == "docx":
            content = self._export_docx(title, messages)
            return {
                "success": True,
                "filename": f"{filename_base}.docx",
                "content": content,
                "content_type": "application/vnd.openxmlformats-officedocument.wordprocessingml.document",
            }

        if format_type == "pdf":
            content = self._export_pdf(title, messages)
            return {
                "success": True,
                "filename": f"{filename_base}.pdf",
                "content": content,
                "content_type": "application/pdf",
            }

        content = self._export_markdown(title, messages)
        return {
            "success": True,
            "filename": f"{filename_base}.md",
            "content": content,
            "content_type": "text/markdown; charset=utf-8",
        }

    def get_available_export_formats(self) -> List[Dict[str, Any]]:
        return [
            {"value": "md", "label": "Markdown (.md)", "available": True},
            {"value": "txt", "label": "文本文件 (.txt)", "available": True},
            {"value": "json", "label": "结构化 JSON (.json)", "available": True},
            {"value": "docx", "label": "Word文档 (.docx)", "available": True},
            {"value": "pdf", "label": "PDF文档 (.pdf)", "available": True},
        ]

    def _export_txt(self, title: str, messages: List[Dict[str, Any]]) -> str:
        lines = [title, f"导出时间: {datetime.now().strftime('%Y-%m-%d %H:%M:%S')}", ""]
        for message in messages:
            role = "用户" if message["role"] == "user" else "AI"
            lines.append(f"[{role}] {message.get('timestamp', '')}")
            lines.append(message.get("content", ""))
            lines.append("")
        return "\n".join(lines).strip() + "\n"

    def _export_markdown(self, title: str, messages: List[Dict[str, Any]]) -> str:
        lines = [f"# {title}", "", f"- 导出时间：{datetime.now().strftime('%Y-%m-%d %H:%M:%S')}", ""]
        for message in messages:
            role = "用户" if message["role"] == "user" else "AI"
            lines.append(f"## {role} · {message.get('timestamp', '')}")
            lines.append("")
            lines.append(message.get("content", ""))
            lines.append("")
        return "\n".join(lines).strip() + "\n"

    def _export_docx(self, title: str, messages: List[Dict[str, Any]]) -> bytes:
        document = WordDocument()
        normal_style = document.styles["Normal"]
        normal_style.font.name = "Microsoft YaHei"
        normal_style.font.size = Pt(10.5)

        title_paragraph = document.add_paragraph()
        title_paragraph.alignment = WD_ALIGN_PARAGRAPH.CENTER
        title_run = title_paragraph.add_run(title)
        title_run.bold = True
        title_run.font.size = Pt(18)
        title_run.font.name = "Microsoft YaHei"

        meta_paragraph = document.add_paragraph()
        meta_paragraph.alignment = WD_ALIGN_PARAGRAPH.CENTER
        meta_run = meta_paragraph.add_run(f"导出时间：{datetime.now().strftime('%Y-%m-%d %H:%M:%S')}")
        meta_run.font.size = Pt(10.5)
        meta_run.font.name = "Microsoft YaHei"

        document.add_paragraph("")

        for index, message in enumerate(messages, start=1):
            role = "用户" if message["role"] == "user" else "AI"
            heading = document.add_paragraph()
            heading_run = heading.add_run(f"{index}. {role}  {message.get('timestamp', '')}")
            heading_run.bold = True
            heading_run.font.size = Pt(12)
            heading_run.font.name = "Microsoft YaHei"

            content = self._prepare_export_text(message.get("content", ""))
            content_lines = content.splitlines() or [content]
            for line in content_lines:
                paragraph = document.add_paragraph()
                run = paragraph.add_run(line or " ")
                run.font.name = "Microsoft YaHei"
                run.font.size = Pt(10.5)

            if index != len(messages):
                document.add_paragraph("")

        buffer = io.BytesIO()
        document.save(buffer)
        return buffer.getvalue()

    def _export_pdf(self, title: str, messages: List[Dict[str, Any]]) -> bytes:
        registerFont(UnicodeCIDFont("STSong-Light"))

        buffer = io.BytesIO()
        document = SimpleDocTemplate(
            buffer,
            pagesize=A4,
            leftMargin=18 * mm,
            rightMargin=18 * mm,
            topMargin=18 * mm,
            bottomMargin=18 * mm,
        )

        styles = getSampleStyleSheet()
        title_style = ParagraphStyle(
            "ChatExportTitle",
            parent=styles["Title"],
            fontName="STSong-Light",
            fontSize=18,
            leading=24,
            alignment=TA_CENTER,
            textColor=HexColor("#1f2937"),
            spaceAfter=8,
        )
        meta_style = ParagraphStyle(
            "ChatExportMeta",
            parent=styles["Normal"],
            fontName="STSong-Light",
            fontSize=10,
            leading=16,
            alignment=TA_CENTER,
            textColor=HexColor("#6b7280"),
            spaceAfter=14,
        )
        heading_style = ParagraphStyle(
            "ChatExportHeading",
            parent=styles["Heading3"],
            fontName="STSong-Light",
            fontSize=12,
            leading=18,
            textColor=HexColor("#334155"),
            spaceBefore=10,
            spaceAfter=6,
        )
        body_style = ParagraphStyle(
            "ChatExportBody",
            parent=styles["Normal"],
            fontName="STSong-Light",
            fontSize=10.5,
            leading=17,
            textColor=HexColor("#111827"),
            spaceAfter=5,
        )

        story = [
            Paragraph(self._escape_pdf_text(title), title_style),
            Paragraph(
                self._escape_pdf_text(f"导出时间：{datetime.now().strftime('%Y-%m-%d %H:%M:%S')}"),
                meta_style,
            ),
        ]

        for index, message in enumerate(messages, start=1):
            role = "用户" if message["role"] == "user" else "AI"
            story.append(
                Paragraph(
                    self._escape_pdf_text(f"{index}. {role}  {message.get('timestamp', '')}"),
                    heading_style,
                )
            )

            content = self._prepare_export_text(message.get("content", ""))
            for line in content.splitlines() or [content]:
                story.append(Paragraph(self._escape_pdf_text(line or " "), body_style))

            if index != len(messages):
                story.append(Spacer(1, 6))

        document.build(story)
        return buffer.getvalue()

    def _prepare_export_text(self, content: str) -> str:
        text = content or ""
        text = text.replace("\r\n", "\n").replace("\r", "\n")
        text = re.sub(r"```(?:[\w+-]+)?\n?", "", text)
        text = text.replace("```", "")
        text = re.sub(r"^\s{0,3}#{1,6}\s*", "", text, flags=re.MULTILINE)
        text = re.sub(r"\*\*(.*?)\*\*", r"\1", text)
        text = re.sub(r"__(.*?)__", r"\1", text)
        text = re.sub(r"`([^`]*)`", r"\1", text)
        text = re.sub(r"\n{3,}", "\n\n", text)
        return text.strip()

    def _escape_pdf_text(self, text: str) -> str:
        return (
            (text or "")
            .replace("&", "&amp;")
            .replace("<", "&lt;")
            .replace(">", "&gt;")
            .replace("\n", "<br/>")
        )

    def _load_chat_sessions(self) -> None:
        if not self.sessions_path.exists():
            self.chat_sessions = {}
            return

        try:
            data = json.loads(self.sessions_path.read_text(encoding="utf-8"))
            self.chat_sessions = data if isinstance(data, dict) else {}
            changed = False
            for session in self.chat_sessions.values():
                sanitized = self._sanitize_session_messages(session.get("messages", []))
                if sanitized != session.get("messages", []):
                    session["messages"] = sanitized
                    changed = True
            if changed:
                self._persist_chat_sessions()
        except Exception:
            self.chat_sessions = {}

    def _sanitize_session_messages(self, messages: List[Dict[str, Any]]) -> List[Dict[str, Any]]:
        sanitized: List[Dict[str, Any]] = []
        for message in messages or []:
            if not isinstance(message, dict) or message.get("is_welcome"):
                continue
            cleaned = dict(message)
            cleaned["attachments"] = self._normalize_attachments(message.get("attachments"))
            sanitized.append(cleaned)
        return sanitized

    def _persist_chat_sessions(self) -> None:
        self.sessions_path.write_text(
            json.dumps(self.chat_sessions, ensure_ascii=False, indent=2),
            encoding="utf-8",
        )

    def _save_current_chat(self) -> None:
        if not self.current_chat_id or not self._has_meaningful_messages(self.current_messages):
            return

        now_iso = datetime.now().isoformat()
        self.chat_sessions[self.current_chat_id] = {
            "id": self.current_chat_id,
            "title": self.current_chat_title,
            "messages": self._sanitize_session_messages(self.current_messages),
            "updated_at": now_iso,
            "created_at": self.chat_sessions.get(self.current_chat_id, {}).get("created_at", now_iso),
        }
        self._persist_chat_sessions()

    def _refresh_chat_title(self) -> None:
        if self.current_chat_title != "新对话":
            return

        first_user_message = next(
            (msg.get("content", "") for msg in self.current_messages if msg.get("role") == "user"),
            "",
        )
        if first_user_message:
            self.current_chat_title = first_user_message[:24] + ("..." if len(first_user_message) > 24 else "")

    def _has_meaningful_messages(self, messages: List[Dict[str, Any]]) -> bool:
        return any(msg.get("role") == "user" for msg in messages)

    def _load_knowledge_base(self) -> None:
        if not self.kb_index_path.exists():
            self.knowledge_base = {}
            return

        try:
            raw = json.loads(self.kb_index_path.read_text(encoding="utf-8"))
            loaded: Dict[str, Dict[str, Any]] = {}
            for file_id, meta in raw.items():
                text_name = meta.get("text_name")
                text_path = self.kb_texts_dir / text_name if text_name else None
                content = ""
                if text_path and text_path.exists():
                    content = text_path.read_text(encoding="utf-8")
                meta["content"] = content
                loaded[file_id] = meta
            self.knowledge_base = loaded
        except Exception:
            self.knowledge_base = {}

    def _persist_knowledge_base(self) -> None:
        serializable: Dict[str, Dict[str, Any]] = {}
        for file_id, meta in self.knowledge_base.items():
            serializable[file_id] = {key: value for key, value in meta.items() if key != "content"}
        self.kb_index_path.write_text(
            json.dumps(serializable, ensure_ascii=False, indent=2),
            encoding="utf-8",
        )

    def _all_documents(self) -> List[Document]:
        documents: List[Document] = []
        for file_id, info in self.knowledge_base.items():
            documents.extend(
                self._split_text(
                    info.get("content", ""),
                    file_id=file_id,
                    source=info.get("name", "未知文件"),
                )
            )
        return documents

    def _split_text(self, text: str, file_id: str, source: str) -> List[Document]:
        splitter = RecursiveCharacterTextSplitter(
            chunk_size=900,
            chunk_overlap=160,
            separators=["\n\n", "\n", "。", "！", "？", "；", "，", " ", ""],
        )
        docs = splitter.create_documents([text], metadatas=[{"file_id": file_id, "source": source}])
        for index, doc in enumerate(docs, start=1):
            doc.metadata["chunk_index"] = index
        return docs

    def _decode_text(self, file_content: bytes) -> str:
        for encoding in ["utf-8", "gbk", "gb2312"]:
            try:
                return file_content.decode(encoding)
            except UnicodeDecodeError:
                continue
        return file_content.decode("utf-8", errors="ignore")

    def _extract_pdf_text(self, file_content: bytes) -> str:
        reader = PyPDF2.PdfReader(io.BytesIO(file_content))
        pages = []
        for index, page in enumerate(reader.pages, start=1):
            text = page.extract_text() or ""
            if text.strip():
                pages.append(f"[第 {index} 页]\n{text}")
        return "\n\n".join(pages)

    def _extract_docx_text(self, file_content: bytes) -> str:
        temp_path = self.kb_dir / f"tmp_{uuid4().hex}.docx"
        temp_path.write_bytes(file_content)
        try:
            return docx2txt.process(str(temp_path)) or ""
        finally:
            if temp_path.exists():
                temp_path.unlink()

    def _normalize_text(self, text: str) -> str:
        text = (text or "").replace("\r\n", "\n").replace("\r", "\n")
        text = re.sub(r"\n{3,}", "\n\n", text)
        text = re.sub(r"[ \t]{2,}", " ", text)
        return text.strip()

    def _public_file_info(self, file_info: Dict[str, Any]) -> Dict[str, Any]:
        return {
            "id": file_info["id"],
            "name": file_info["name"],
            "size": file_info["size"],
            "content_length": file_info["content_length"],
            "chunk_count": file_info.get("chunk_count", 0),
            "upload_time": file_info["upload_time"],
            "is_local": file_info.get("is_local", False),
        }

    def _safe_filename(self, name: str) -> str:
        safe = re.sub(r"[^\w.\-\u4e00-\u9fff]+", "_", name).strip("._")
        return safe or uuid4().hex

    def _time_string(self) -> str:
        return datetime.now().strftime("%H:%M")



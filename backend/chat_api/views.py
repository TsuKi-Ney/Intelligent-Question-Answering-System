import json
import logging
from urllib.parse import quote

from django.http import FileResponse, HttpResponse, JsonResponse, StreamingHttpResponse
from django.views.decorators.http import require_http_methods

from .service_registry import get_chat_service


logger = logging.getLogger(__name__)

MAX_UPLOAD_SIZE = 20 * 1024 * 1024
MAX_CHAT_ATTACHMENTS = 5
ALLOWED_EXTENSIONS = {".txt", ".md", ".pdf", ".docx"}


def _json_error(message: str, status: int = 400) -> JsonResponse:
    return JsonResponse({"success": False, "error": message}, status=status)


def _json_body(request) -> dict:
    if not request.body:
        return {}
    return json.loads(request.body.decode("utf-8"))


def _service(request):
    return get_chat_service(request.user.id)


def _sse_event(name: str, payload: dict) -> str:
    return f"event: {name}\ndata: {json.dumps(payload, ensure_ascii=False)}\n\n"


def _message_payload(request):
    if not (request.content_type or "").startswith("multipart/form-data"):
        data = _json_body(request)
        return data.get("question", ""), data.get("attachments") or []

    files = request.FILES.getlist("files")
    if len(files) > MAX_CHAT_ATTACHMENTS:
        raise ValueError("每条消息最多添加 5 个文件。")
    try:
        attachment_ids = json.loads(request.POST.get("attachment_ids", "[]"))
    except json.JSONDecodeError as exc:
        raise ValueError("附件标识格式错误。") from exc

    attachments = []
    for index, uploaded_file in enumerate(files):
        if uploaded_file.size > MAX_UPLOAD_SIZE:
            raise ValueError("单个聊天文件不能超过 20MB。")
        extension = f".{uploaded_file.name.rsplit('.', 1)[-1].lower()}"
        if extension not in ALLOWED_EXTENSIONS:
            raise ValueError("聊天附件仅支持 TXT、MD、PDF、DOCX。")
        content, error = _service(request).process_file_content(uploaded_file.read(), uploaded_file.name)
        if not content:
            raise ValueError(error or "文件内容无法读取。")
        local_id = attachment_ids[index] if isinstance(attachment_ids, list) and index < len(attachment_ids) else ""
        attachments.append({"name": uploaded_file.name, "content": content[:12000], "local_id": local_id})
    return request.POST.get("question", ""), attachments


@require_http_methods(["POST"])
def send_message(request):
    try:
        question, attachments = _message_payload(request)
        result = _service(request).send_message(
            question,
            attachments,
        )
        return JsonResponse(result, status=200 if result.get("success") else 400)
    except ValueError as exc:
        return _json_error(str(exc))
    except Exception as exc:  # pragma: no cover
        logger.exception("send_message failed")
        return _json_error(f"发送消息失败: {exc}", status=500)


@require_http_methods(["POST"])
def edit_message(request):
    try:
        data = _json_body(request)
        result = _service(request).edit_message(data.get("message_id", ""), data.get("question", ""))
        return JsonResponse(result, status=200 if result.get("success") else 400)
    except Exception:
        logger.exception("edit_message failed")
        return _json_error("重新编辑消息失败。", status=500)


@require_http_methods(["POST"])
def send_message_stream(request):
    try:
        question, attachments = _message_payload(request)
    except (ValueError, json.JSONDecodeError) as exc:
        return _json_error(str(exc))

    def event_stream():
        events = _service(request).stream_message_events(
            question,
            attachments,
            retry=(request.POST.get("retry") == "true" if request.POST else False),
            edit_message_id=request.POST.get("edit_message_id", "") if request.POST else "",
            thinking=request.POST.get("thinking") == "true" if request.POST else False,
        )
        try:
            for item in events:
                payload = dict(item)
                event_name = payload.pop("event", "message")
                yield _sse_event(event_name, payload)
        except Exception:  # pragma: no cover
            logger.exception("send_message_stream failed")
            yield _sse_event(
                "error",
                {"success": False, "error": "流式连接中断，请重试。"},
            )
        finally:
            events.close()

    response = StreamingHttpResponse(
        event_stream(),
        content_type="text/event-stream; charset=utf-8",
    )
    response["Cache-Control"] = "no-cache"
    response["X-Accel-Buffering"] = "no"
    return response


@require_http_methods(["POST"])
def new_chat(request):
    try:
        result = _service(request).clear_chat()
        return JsonResponse(result, status=200 if result.get("success") else 409)
    except Exception as exc:  # pragma: no cover
        logger.exception("new_chat failed")
        return _json_error(f"创建新对话失败: {exc}", status=500)


@require_http_methods(["GET"])
def get_chat_sessions(request):
    try:
        return JsonResponse(
            {
                "success": True,
                "sessions": _service(request).get_chat_sessions(),
                "current_chat_id": _service(request).current_chat_id,
            }
        )
    except Exception as exc:  # pragma: no cover
        logger.exception("get_chat_sessions failed")
        return _json_error(f"加载历史会话失败: {exc}", status=500)


@require_http_methods(["GET"])
def get_current_chat(request):
    try:
        return JsonResponse(_service(request).get_current_chat())
    except Exception as exc:  # pragma: no cover
        logger.exception("get_current_chat failed")
        return _json_error(f"加载当前会话失败: {exc}", status=500)


@require_http_methods(["POST"])
def load_chat_session(request):
    try:
        data = _json_body(request)
        chat_id = data.get("chat_id")
        if not chat_id:
            return _json_error("缺少 chat_id。")
        result = _service(request).load_chat_session(chat_id)
        if result.get("success"):
            return JsonResponse(result)
        return JsonResponse(result, status=409 if result.get("code") == "busy" else 404)
    except Exception as exc:  # pragma: no cover
        logger.exception("load_chat_session failed")
        return _json_error(f"加载会话失败: {exc}", status=500)


@require_http_methods(["POST"])
def delete_chat_session(request):
    try:
        data = _json_body(request)
        chat_id = data.get("chat_id")
        if not chat_id:
            return _json_error("缺少 chat_id。")
        result = _service(request).delete_chat_session(chat_id)
        if result.get("success"):
            return JsonResponse(result)
        return JsonResponse(result, status=409 if result.get("code") == "busy" else 404)
    except Exception as exc:  # pragma: no cover
        logger.exception("delete_chat_session failed")
        return _json_error(f"删除会话失败: {exc}", status=500)


@require_http_methods(["POST"])
def search_messages(request):
    try:
        data = _json_body(request)
        query = data.get("query", "")
        result = _service(request).search_messages(query)
        return JsonResponse({"success": True, **result})
    except Exception as exc:  # pragma: no cover
        logger.exception("search_messages failed")
        return _json_error(f"搜索消息失败: {exc}", status=500)


@require_http_methods(["POST"])
def export_chat(request):
    try:
        data = _json_body(request)
        result = _service(request).export_chat(
            chat_id=data.get("chat_id"),
            format_type=(data.get("format") or "md").lower(),
        )
        if not result.get("success"):
            return _json_error(result.get("error", "导出失败。"))

        response = HttpResponse(result["content"], content_type=result["content_type"])
        filename = result["filename"]
        encoded_filename = quote(filename)
        response["Content-Disposition"] = (
            f'attachment; filename="{filename}"; filename*=UTF-8\'\'{encoded_filename}'
        )
        return response
    except Exception as exc:  # pragma: no cover
        logger.exception("export_chat failed")
        return _json_error(f"导出会话失败: {exc}", status=500)


@require_http_methods(["GET"])
def get_export_formats(request):
    try:
        return JsonResponse(
            {
                "success": True,
                "formats": _service(request).get_available_export_formats(),
            }
        )
    except Exception as exc:  # pragma: no cover
        logger.exception("get_export_formats failed")
        return _json_error(f"加载导出格式失败: {exc}", status=500)


@require_http_methods(["POST"])
def upload_to_knowledge_base(request):
    try:
        uploaded_file = request.FILES.get("file")
        if not uploaded_file:
            return _json_error("没有接收到文件。")

        if uploaded_file.size > MAX_UPLOAD_SIZE:
            return _json_error("文件不能超过 20MB。")

        extension = f".{uploaded_file.name.split('.')[-1].lower()}"
        if extension not in ALLOWED_EXTENSIONS:
            return _json_error("仅支持 TXT、MD、PDF、DOCX、DOC 文件。")

        result = _service(request).add_to_knowledge_base(uploaded_file.read(), uploaded_file.name)
        return JsonResponse(result, status=200 if result.get("success") else 400)
    except Exception as exc:  # pragma: no cover
        logger.exception("upload_to_knowledge_base failed")
        return _json_error(f"上传文件失败: {exc}", status=500)


@require_http_methods(["POST"])
def remove_from_knowledge_base(request):
    try:
        data = _json_body(request)
        file_id = data.get("file_id")
        if not file_id:
            return _json_error("缺少 file_id。")
        result = _service(request).remove_from_knowledge_base(file_id)
        return JsonResponse(result, status=200 if result.get("success") else 404)
    except Exception as exc:  # pragma: no cover
        logger.exception("remove_from_knowledge_base failed")
        return _json_error(f"删除知识库文件失败: {exc}", status=500)


@require_http_methods(["GET"])
def get_knowledge_base(request):
    try:
        return JsonResponse(
            {
                "success": True,
                "files": _service(request).get_knowledge_base(),
                "retrieval_status": _service(request).retrieval_status,
            }
        )
    except Exception as exc:  # pragma: no cover
        logger.exception("get_knowledge_base failed")
        return _json_error(f"加载知识库失败: {exc}", status=500)


@require_http_methods(["GET"])
def view_source_file(request):
    try:
        file_id = (request.GET.get("file_id") or "").strip() or None
        file_name = (request.GET.get("file_name") or "").strip() or None
        if not file_id and not file_name:
            return _json_error("缺少 file_id 或 file_name。")

        result = _service(request).get_source_file(file_id=file_id, file_name=file_name)
        if not result.get("success"):
            return _json_error(result.get("error", "无法打开源文件。"), status=404)

        filename = result["filename"]
        encoded_filename = quote(filename)
        response = FileResponse(open(result["path"], "rb"), content_type=result["content_type"])
        response["Content-Disposition"] = (
            f'inline; filename="{filename}"; filename*=UTF-8\'\'{encoded_filename}'
        )
        return response
    except Exception as exc:  # pragma: no cover
        logger.exception("view_source_file failed")
        return _json_error(f"查看源文件失败: {exc}", status=500)


@require_http_methods(["GET"])
def preview_file(request):
    file_id = (request.GET.get("file_id") or "").strip()
    if not file_id:
        return _json_error("缺少 file_id。")
    result = _service(request).get_file_preview(file_id)
    return JsonResponse(result, status=200 if result.get("success") else 404)


@require_http_methods(["POST"])
def preview_chat_attachment(request):
    uploaded_file = request.FILES.get("file")
    if not uploaded_file:
        return _json_error("没有收到文件。")
    if uploaded_file.size > MAX_UPLOAD_SIZE:
        return _json_error("文件不能超过 20MB。")
    if f".{uploaded_file.name.rsplit('.', 1)[-1].lower()}" not in ALLOWED_EXTENSIONS:
        return _json_error("不支持该文件格式。")
    content, error = _service(request).process_file_content(uploaded_file.read(), uploaded_file.name)
    if not content:
        return _json_error(error)
    return JsonResponse({"success": True, "text": content[:100000], "truncated": len(content) > 100000})


@require_http_methods(["POST"])
def clear_chat(request):
    try:
        result = _service(request).clear_chat()
        return JsonResponse(result, status=200 if result.get("success") else 409)
    except Exception as exc:  # pragma: no cover
        logger.exception("clear_chat failed")
        return _json_error(f"清空对话失败: {exc}", status=500)


@require_http_methods(["POST"])
def upload_file(request):
    return upload_to_knowledge_base(request)


@require_http_methods(["GET"])
def uploaded_files(request):
    return get_knowledge_base(request)

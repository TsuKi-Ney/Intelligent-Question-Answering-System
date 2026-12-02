import json
from pathlib import Path
from tempfile import TemporaryDirectory
from types import SimpleNamespace
from unittest.mock import Mock, patch

from django.contrib.auth.models import User
from django.core.files.uploadedfile import SimpleUploadedFile
from django.core.management import call_command
from django.test import Client, SimpleTestCase, TestCase, override_settings
from django.urls import reverse

from .chat_service import ChatService
from .service_registry import get_chat_service


class ChatIsolationTests(TestCase):
    def setUp(self):
        temporary_storage = TemporaryDirectory()
        self.addCleanup(temporary_storage.cleanup)
        self.storage_root = Path(temporary_storage.name)
        storage_setting = override_settings(ASKORA_STORAGE_ROOT=self.storage_root)
        storage_setting.enable()
        self.addCleanup(storage_setting.disable)

        self.first_user = User.objects.create_user('first-user', password='test-password')
        self.second_user = User.objects.create_user('second-user', password='test-password')
        self.client.force_login(self.first_user)

    def test_anonymous_user_cannot_read_or_write_chat_data(self):
        self.client.logout()
        self.assertEqual(self.client.get(reverse('get_chat_sessions')).status_code, 401)
        self.assertEqual(self.client.get(reverse('get_current_chat')).status_code, 401)
        self.assertEqual(self.client.get(reverse('get_knowledge_base')).status_code, 401)
        self.assertEqual(self.client.post(reverse('new_chat')).status_code, 401)

    def test_authenticated_write_requires_csrf_token(self):
        client = Client(enforce_csrf_checks=True)
        client.force_login(self.first_user)
        self.assertEqual(client.post(reverse('new_chat')).status_code, 403)

        token_response = client.get(reverse('csrf'))
        token = token_response.json()['csrfToken']
        self.assertEqual(client.post(reverse('new_chat'), HTTP_X_CSRFTOKEN=token).status_code, 200)

    def test_other_user_cannot_see_sessions_knowledge_or_source_file(self):
        service = get_chat_service(self.first_user.pk)
        service.current_messages = [
            {'id': 'user-message', 'role': 'user', 'content': 'Private chat text'},
            {'id': 'answer-message', 'role': 'assistant', 'content': 'Private answer'},
        ]
        chat_id = service.current_chat_id
        service._save_current_chat()
        upload = self.client.post(
            reverse('upload_to_knowledge_base'),
            {'file': SimpleUploadedFile('private.txt', b'Private knowledge text')},
        )
        self.assertEqual(upload.status_code, 200)
        file_id = upload.json()['file_id']

        self.client.force_login(self.second_user)
        self.assertEqual(self.client.get(reverse('get_chat_sessions')).json()['sessions'], [])
        self.assertEqual(self.client.get(reverse('get_knowledge_base')).json()['files'], [])
        self.assertEqual(self.client.get(reverse('preview_file'), {'file_id': file_id}).status_code, 404)
        self.assertEqual(self.client.get(reverse('view_source_file'), {'file_id': file_id}).status_code, 404)
        self.assertEqual(self.client.get(reverse('view_source_file'), {'file_name': 'private.txt'}).status_code, 404)
        self.assertEqual(
            self.client.post(reverse('remove_from_knowledge_base'), json.dumps({'file_id': file_id}), content_type='application/json').status_code,
            404,
        )
        for endpoint in ('load_chat_session', 'delete_chat_session'):
            response = self.client.post(
                reverse(endpoint),
                json.dumps({'chat_id': chat_id}),
                content_type='application/json',
            )
            self.assertEqual(response.status_code, 404)
        search = self.client.post(
            reverse('search_messages'),
            json.dumps({'query': 'Private chat text'}),
            content_type='application/json',
        )
        self.assertEqual(search.json()['count'], 0)

        self.client.force_login(self.first_user)
        self.assertEqual(len(self.client.get(reverse('get_chat_sessions')).json()['sessions']), 1)
        self.assertEqual(len(self.client.get(reverse('get_knowledge_base')).json()['files']), 1)

    def test_chat_attachment_is_used_once_without_entering_knowledge_base(self):
        service = get_chat_service(self.first_user.pk)
        attachment = SimpleUploadedFile('note.txt', b'This document is only for this question.')
        with (
            patch.object(service, 'generate_response_strict', return_value=('Answer', 'ok', [], 'general')) as generate,
            patch.object(service, 'add_to_knowledge_base') as add_to_knowledge_base,
        ):
            response = self.client.post(
                reverse('send_message'),
                {'question': 'Summarize this file', 'files': attachment, 'attachment_ids': '["local_test"]'},
            )
        self.assertEqual(response.status_code, 200)
        self.assertEqual(service.get_knowledge_base(), [])
        add_to_knowledge_base.assert_not_called()
        self.assertIn('This document is only for this question.', generate.call_args.args[1])
        user_message = service.current_messages[-2]
        self.assertEqual(user_message['attachments'][0]['local_id'], 'local_test')
        self.assertNotIn('content', user_message['attachments'][0])

    def test_legacy_assignment_copies_data_only_to_selected_user(self):
        legacy_sessions = self.storage_root / 'chat_sessions.json'
        legacy_sessions.write_text('{}', encoding='utf-8')
        legacy_knowledge = self.storage_root / 'knowledge_base'
        legacy_knowledge.mkdir()
        (legacy_knowledge / 'index.json').write_text('{}', encoding='utf-8')

        call_command('assign_legacy_data', self.first_user.username, verbosity=0)

        first_storage = self.storage_root / 'users' / str(self.first_user.pk)
        second_storage = self.storage_root / 'users' / str(self.second_user.pk)
        self.assertTrue((first_storage / 'chat_sessions.json').exists())
        self.assertTrue((first_storage / 'knowledge_base' / 'index.json').exists())
        self.assertFalse(second_storage.exists())
        self.assertTrue(legacy_sessions.exists())


class EditMessageTests(SimpleTestCase):
    def test_edit_preserves_original_conversation(self):
        service = ChatService.__new__(ChatService)
        service.is_processing = False
        service.current_chat_title = 'Original chat'
        service.current_messages = [
            {'id': 'user_1', 'role': 'user', 'content': 'Old question'},
            {'id': 'answer_1', 'role': 'assistant', 'content': 'Old answer'},
        ]
        service.chat_sessions = {}
        with (
            patch.object(service, '_persist_chat_sessions'),
            patch.object(service, 'send_message', return_value={'success': True}) as send,
        ):
            result = service.edit_message('user_1', 'New question')
        self.assertTrue(result['success'])
        send.assert_called_once_with('New question')
        self.assertEqual(service.current_messages, [])
        backup = next(iter(service.chat_sessions.values()))
        self.assertEqual(backup['messages'][0]['content'], 'Old question')


class StreamingMessageTests(TestCase):
    def test_deepseek_disables_default_thinking_for_short_answers(self):
        service = ChatService.__new__(ChatService)
        service.base_url = 'https://api.deepseek.com'
        self.assertEqual(
            service._chat_completion_options(),
            {'extra_body': {'thinking': {'type': 'disabled'}}},
        )
        self.assertEqual(
            service._chat_completion_options(True),
            {'extra_body': {'thinking': {'type': 'enabled'}}, 'reasoning_effort': 'low'},
        )
        service.reasoning_effort = 'high'
        self.assertEqual(service._chat_completion_options(True)['reasoning_effort'], 'high')
        service.base_url = 'https://other-provider.example/v1'
        self.assertEqual(service._chat_completion_options(), {})

    def setUp(self):
        temporary_storage = TemporaryDirectory()
        self.addCleanup(temporary_storage.cleanup)
        storage_setting = override_settings(ASKORA_STORAGE_ROOT=Path(temporary_storage.name))
        storage_setting.enable()
        self.addCleanup(storage_setting.disable)
        self.user = User.objects.create_user('stream-user', password='test-password')
        self.client.force_login(self.user)
        self.service = get_chat_service(self.user.pk)
        self.service.reasoning_effort = 'low'

    @staticmethod
    def chunk(text):
        return SimpleNamespace(choices=[SimpleNamespace(delta=SimpleNamespace(content=text))])

    def test_stream_endpoint_emits_model_deltas_and_keeps_attachment_local(self):
        create = Mock(return_value=iter([self.chunk('Hello'), self.chunk(' world')]))
        self.service.client = SimpleNamespace(chat=SimpleNamespace(completions=SimpleNamespace(create=create)))

        response = self.client.post(
            reverse('send_message_stream'),
            {
                'question': 'Read this note',
                'files': SimpleUploadedFile('note.txt', b'Private note for this message.'),
                'attachment_ids': '["local_note"]',
            },
        )
        events = b''.join(response.streaming_content).decode('utf-8')

        self.assertEqual(response.status_code, 200)
        self.assertIn('event: start', events)
        self.assertIn('data: {"delta": "Hello"}', events)
        self.assertIn('data: {"delta": " world"}', events)
        self.assertIn('event: done', events)
        self.assertEqual(self.service.current_messages[-1]['content'], 'Hello world')
        self.assertGreaterEqual(self.service.current_messages[-1]['response_seconds'], 0)
        self.assertEqual(
            self.service.chat_sessions[self.service.current_chat_id]['messages'][-1]['response_seconds'],
            self.service.current_messages[-1]['response_seconds'],
        )
        self.assertEqual(self.service.get_knowledge_base(), [])
        self.assertEqual(self.service.current_messages[-2]['attachments'][0]['local_id'], 'local_note')
        self.assertTrue(create.call_args.kwargs['stream'])
        self.assertEqual(create.call_args.kwargs['extra_body'], {'thinking': {'type': 'disabled'}})
        self.assertIn('Private note for this message.', create.call_args.kwargs['messages'][0]['content'])
        self.assertIn('Markdown 列表分组', create.call_args.kwargs['messages'][0]['content'])

    def test_thinking_mode_streams_reasoning_separately_from_final_answer(self):
        reasoning = SimpleNamespace(choices=[SimpleNamespace(delta=SimpleNamespace(content=None, reasoning_content='private reasoning'))])
        create = Mock(return_value=iter([reasoning, self.chunk('Final answer')]))
        self.service.client = SimpleNamespace(chat=SimpleNamespace(completions=SimpleNamespace(create=create)))

        response = self.client.post(reverse('send_message_stream'), {'question': 'Question', 'thinking': 'true'})
        events = b''.join(response.streaming_content).decode('utf-8')

        self.assertEqual(response.status_code, 200)
        self.assertIn('event: reasoning_delta', events)
        self.assertIn('data: {"delta": "private reasoning"}', events)
        self.assertIn('event: reasoning_done', events)
        self.assertIn('data: {"delta": "Final answer"}', events)
        self.assertEqual(self.service.current_messages[-1]['content'], 'Final answer')
        self.assertEqual(self.service.current_messages[-1]['reasoning_content'], 'private reasoning')
        self.assertTrue(self.service.current_messages[-1]['is_deep_thinking'])
        self.assertGreaterEqual(self.service.current_messages[-1]['thinking_seconds'], 0)
        self.assertGreaterEqual(
            self.service.current_messages[-1]['response_seconds'],
            self.service.current_messages[-1]['thinking_seconds'],
        )
        saved = self.service.chat_sessions[self.service.current_chat_id]['messages'][-1]
        self.assertEqual(saved['reasoning_content'], 'private reasoning')
        self.assertEqual(create.call_args.kwargs['max_tokens'], 8192)
        self.assertEqual(create.call_args.kwargs['extra_body'], {'thinking': {'type': 'enabled'}})
        self.assertEqual(create.call_args.kwargs['reasoning_effort'], 'low')

    def test_stop_saves_partial_answer_and_retry_replaces_interrupted_pair(self):
        def first_stream():
            yield self.chunk('Partial')
            yield self.chunk(' answer')

        create = Mock(side_effect=[first_stream(), iter([self.chunk('Complete')])])
        self.service.client = SimpleNamespace(chat=SimpleNamespace(completions=SimpleNamespace(create=create)))

        events = self.service.stream_message_events('Question')
        self.assertEqual(next(events)['event'], 'start')
        self.assertEqual(next(events)['delta'], 'Partial')
        events.close()

        self.assertFalse(self.service.is_processing)
        self.assertEqual(self.service.current_messages[-1]['content'], 'Partial')
        self.assertEqual(self.service.current_messages[-1]['retrieval_mode'], 'interrupted')

        retry_events = list(self.service.stream_message_events('Question', retry=True))
        self.assertEqual(retry_events[-1]['event'], 'done')
        self.assertEqual(self.service.current_messages[-1]['content'], 'Complete')
        self.assertEqual(len(self.service.current_messages), 2)

    def test_second_request_during_stream_does_not_mutate_chat(self):
        first_stream = self.service.stream_message_events('First question')
        try:
            self.assertEqual(next(first_stream)['event'], 'start')
            original_chat_id = self.service.current_chat_id

            snapshot = self.client.get(reverse('get_current_chat')).json()
            self.assertEqual(snapshot['chat_id'], original_chat_id)
            self.assertTrue(snapshot['is_processing'])
            self.assertEqual(len(snapshot['messages']), 1)

            second = self.client.post(reverse('send_message_stream'), {'question': 'Second question'})
            events = b''.join(second.streaming_content).decode('utf-8')
            self.assertIn('"code": "busy"', events)
            self.assertEqual(len(self.service.current_messages), 1)

            new_chat = self.client.post(reverse('new_chat'))
            self.assertEqual(new_chat.status_code, 409)
            self.assertEqual(new_chat.json()['code'], 'busy')
            self.assertEqual(self.service.current_chat_id, original_chat_id)
        finally:
            first_stream.close()

        self.assertFalse(self.service.is_processing)
        self.assertEqual(self.service.current_messages[-1]['retrieval_mode'], 'interrupted')

    def test_editing_a_message_streams_new_branch_and_keeps_original(self):
        self.service.current_messages = [
            {'id': 'old-question', 'role': 'user', 'content': 'Old question'},
            {'id': 'old-answer', 'role': 'assistant', 'content': 'Old answer'},
        ]
        self.service._save_current_chat()
        create = Mock(return_value=iter([self.chunk('New answer')]))
        self.service.client = SimpleNamespace(chat=SimpleNamespace(completions=SimpleNamespace(create=create)))

        response = self.client.post(
            reverse('send_message_stream'),
            {'question': 'New question', 'edit_message_id': 'old-question'},
        )
        events = b''.join(response.streaming_content).decode('utf-8')

        self.assertIn('event: done', events)
        self.assertEqual(self.service.current_messages[0]['content'], 'New question')
        self.assertEqual(self.service.current_messages[1]['content'], 'New answer')
        backups = [session for session in self.service.chat_sessions.values()
                   if session['id'] != self.service.current_chat_id]
        self.assertEqual(len(backups), 1)
        self.assertEqual(backups[0]['messages'][0]['content'], 'Old question')

    def test_closing_http_stream_releases_processing_state(self):
        create = Mock(return_value=iter([self.chunk('First'), self.chunk('Second')]))
        self.service.client = SimpleNamespace(chat=SimpleNamespace(completions=SimpleNamespace(create=create)))
        response = self.client.post(reverse('send_message_stream'), {'question': 'Question'})
        chunks = iter(response.streaming_content)
        self.assertIn(b'event: start', next(chunks))
        self.assertIn(b'event: delta', next(chunks))
        response.close()

        self.assertFalse(self.service.is_processing)
        self.assertEqual(self.service.current_messages[-1]['retrieval_mode'], 'interrupted')

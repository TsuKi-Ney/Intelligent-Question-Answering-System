from django.urls import path

from . import views


urlpatterns = [
    path("send-message/", views.send_message, name="send_message"),
    path("send-message-stream/", views.send_message_stream, name="send_message_stream"),
    path("edit-message/", views.edit_message, name="edit_message"),
    path("search-messages/", views.search_messages, name="search_messages"),
    path("new-chat/", views.new_chat, name="new_chat"),
    path("get-chat-sessions/", views.get_chat_sessions, name="get_chat_sessions"),
    path("current-chat/", views.get_current_chat, name="get_current_chat"),
    path("load-chat-session/", views.load_chat_session, name="load_chat_session"),
    path("delete-chat-session/", views.delete_chat_session, name="delete_chat_session"),
    path("clear-chat/", views.clear_chat, name="clear_chat"),
    path("export-chat/", views.export_chat, name="export_chat"),
    path("get-export-formats/", views.get_export_formats, name="get_export_formats"),
    path("upload-to-knowledge-base/", views.upload_to_knowledge_base, name="upload_to_knowledge_base"),
    path("remove-from-knowledge-base/", views.remove_from_knowledge_base, name="remove_from_knowledge_base"),
    path("get-knowledge-base/", views.get_knowledge_base, name="get_knowledge_base"),
    path("view-source-file/", views.view_source_file, name="view_source_file"),
    path("preview-file/", views.preview_file, name="preview_file"),
    path("preview-chat-attachment/", views.preview_chat_attachment, name="preview_chat_attachment"),
    path("view-source-file", views.view_source_file, name="view_source_file_no_slash"),
    path("upload-file/", views.upload_file, name="upload_file"),
    path("uploaded-files/", views.uploaded_files, name="uploaded_files"),
]

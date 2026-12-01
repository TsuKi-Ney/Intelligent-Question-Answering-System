from pathlib import Path
from threading import Lock

from django.conf import settings

from .chat_service import ChatService


_services = {}
_services_lock = Lock()


def storage_root() -> Path:
    return Path(getattr(settings, "ASKORA_STORAGE_ROOT", settings.BASE_DIR / "storage")).resolve()


def get_chat_service(user_id: int) -> ChatService:
    if not isinstance(user_id, int) or user_id <= 0:
        raise ValueError("需要有效的用户 ID。")

    root = storage_root()
    key = (root, user_id)
    with _services_lock:
        if key not in _services:
            _services[key] = ChatService(root / "users" / str(user_id))
        return _services[key]

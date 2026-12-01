import shutil

from django.contrib.auth.models import User
from django.core.management.base import BaseCommand, CommandError

from chat_api.service_registry import storage_root


class Command(BaseCommand):
    help = "将旧版共享聊天记录和知识库复制给指定用户，保留原文件作备份。"

    def add_arguments(self, parser):
        parser.add_argument("username", help="旧数据所属用户的准确用户名")

    def handle(self, *args, **options):
        try:
            user = User.objects.get(username=options["username"])
        except User.DoesNotExist as exc:
            raise CommandError("用户不存在。") from exc

        root = storage_root()
        source_sessions = root / "chat_sessions.json"
        source_knowledge = root / "knowledge_base"
        if not source_sessions.exists() and not source_knowledge.exists():
            raise CommandError("没有找到旧版共享数据。")

        destination = root / "users" / str(user.pk)
        if destination.exists():
            raise CommandError("目标用户目录已存在，未覆盖任何文件。")

        destination.mkdir(parents=True)
        if source_sessions.exists():
            shutil.copy2(source_sessions, destination / source_sessions.name)
        if source_knowledge.exists():
            shutil.copytree(source_knowledge, destination / source_knowledge.name)

        self.stdout.write(self.style.SUCCESS(f"旧数据已复制给 {user.username} (ID {user.pk})；原文件仍保留。"))

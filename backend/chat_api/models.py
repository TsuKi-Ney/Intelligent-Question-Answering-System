from django.db import models

# Create your models here.
from django.db import models
from django.contrib.auth.models import User
import datetime

class Conversation(models.Model):
    """会话模型 - 管理用户的历史对话"""
    user = models.ForeignKey(User, on_delete=models.CASCADE, null=True, blank=True)
    title = models.CharField(max_length=255, default="未命名会话")
    created_at = models.DateTimeField(auto_now_add=True)
    updated_at = models.DateTimeField(auto_now=True)
    
    def __str__(self):
        return f"会话{self.id}: {self.title} ({self.created_at.strftime('%Y-%m-%d %H:%M')})"

class Message(models.Model):
    """消息模型 - 存储具体的对话内容"""
    conversation = models.ForeignKey(Conversation, on_delete=models.CASCADE, related_name='messages')
    role = models.CharField(max_length=10, choices=[('user', '用户'), ('assistant', 'AI助手')])
    content = models.TextField()
    timestamp = models.DateTimeField(auto_now_add=True)
    
    def __str__(self):
        return f"{self.role}: {self.content[:50]}..."
    

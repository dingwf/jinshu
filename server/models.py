#!/usr/bin/env python3
# -*- coding: utf-8 -*-
"""
锦书 - 数据模型定义
使用 Tortoise-ORM
"""

from tortoise import fields
from tortoise.models import Model
import hashlib
import time


class User(Model):
    """用户模型"""
    id = fields.IntField(pk=True)
    username = fields.CharField(max_length=50, unique=True, description="用户名")
    password_hash = fields.CharField(max_length=32, description="密码哈希")
    created_at = fields.FloatField(default=time.time, description="创建时间")

    class Meta:
        table = "users"

    @classmethod
    def hash_password(cls, password: str) -> str:
        """生成密码哈希"""
        return hashlib.md5(password.encode()).hexdigest()

    async def verify_password(self, password: str) -> bool:
        """验证密码"""
        return self.password_hash == self.hash_password(password)


class Device(Model):
    """设备模型"""
    device_id = fields.CharField(max_length=50, pk=True, description="设备ID")
    name = fields.CharField(max_length=100, description="设备名称")
    pair_code = fields.CharField(max_length=10, null=True, description="配对码")
    pair_expire = fields.FloatField(null=True, description="配对码过期时间")
    created_at = fields.FloatField(default=time.time, description="创建时间")

    class Meta:
        table = "devices"


class Binding(Model):
    """用户设备绑定关系"""
    id = fields.IntField(pk=True)
    user_id = fields.CharField(max_length=50, description="用户ID")
    device_id = fields.CharField(max_length=50, description="设备ID")
    created_at = fields.FloatField(default=time.time, description="绑定时间")

    class Meta:
        table = "bindings"
        unique_together = (("user_id", "device_id"),)


class Session(Model):
    """登录会话"""
    session_id = fields.CharField(max_length=50, pk=True, description="会话ID")
    user_id = fields.CharField(max_length=50, description="用户ID")
    created_at = fields.FloatField(default=time.time, description="创建时间")
    expires_at = fields.FloatField(description="过期时间")

    class Meta:
        table = "sessions"

    async def is_expired(self) -> bool:
        """检查会话是否过期"""
        return time.time() > self.expires_at


class PhotoHistory(Model):
    """照片发送历史记录"""
    id = fields.IntField(pk=True)
    user_id = fields.CharField(max_length=50, description="用户ID")
    photo_path = fields.CharField(max_length=500, description="照片路径")
    thumbnail_path = fields.CharField(max_length=500, null=True, description="缩略图路径")
    device_ids = fields.JSONField(description="发送到的设备ID列表")
    sent_at = fields.FloatField(default=time.time, description="发送时间")

    class Meta:
        table = "photo_history"
        ordering = ["-sent_at"]  # 默认按发送时间倒序


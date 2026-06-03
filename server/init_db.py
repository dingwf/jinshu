#!/usr/bin/env python3
# -*- coding: utf-8 -*-
"""
锦书数据库初始化脚本
使用 Tortoise-ORM 创建数据库表结构
"""

import asyncio
from pathlib import Path
from tortoise import Tortoise
from models import User
from loguru import logger

# 数据库文件路径
BASE_DIR = Path(__file__).parent
DATA_DIR = BASE_DIR / "data"
DB_PATH = DATA_DIR / "jinshu.db"


import os

async def init_database():
    """初始化数据库和表"""

    # 尝试加载环境变量 (.env)
    try:
        from dotenv import load_dotenv
        load_dotenv(BASE_DIR / ".env")
    except ImportError:
        # 简易手动加载 fallback
        env_path = BASE_DIR / ".env"
        if env_path.exists():
            with open(env_path, 'r', encoding='utf-8') as f:
                for line in f:
                    line = line.strip()
                    if not line or line.startswith('#'):
                        continue
                    if '=' in line:
                        k, v = line.split('=', 1)
                        os.environ.setdefault(k.strip(), v.strip().strip("'").strip('"'))

    # 确保 data 目录存在
    DATA_DIR.mkdir(exist_ok=True)

    # 初始化 Tortoise-ORM
    await Tortoise.init(
        db_url=f"sqlite://{DB_PATH}",
        modules={"models": ["models"]}
    )

    # 生成数据库表
    await Tortoise.generate_schemas()

    logger.info("=" * 50)
    logger.info("📦 创建数据库表...")
    logger.info("=" * 50)

    # 插入默认管理员账号
    admin_username = os.getenv("DEFAULT_ADMIN_USER", "admin")
    admin_password = os.getenv("DEFAULT_ADMIN_PASSWORD", "admin123")

    try:
        # 检查管理员是否存在
        admin = await User.filter(username=admin_username).first()

        if not admin:
            # 创建管理员账号
            await User.create(
                username=admin_username,
                password_hash=User.hash_password(admin_password)
            )
            logger.info(f"✅ 创建默认管理员账号: {admin_username}/{admin_password}")
        else:
            logger.info(f"ℹ️  管理员账号已存在: {admin_username}")

    except Exception as e:
        logger.error(f"❌ 创建管理员账号失败: {e}")

    # 关闭连接
    await Tortoise.close_connections()

    logger.info("=" * 50)
    logger.info(f"🎉 数据库初始化完成: {DB_PATH}")
    logger.info("=" * 50)
    logger.info("默认登录信息:")
    logger.info(f"  用户名: {admin_username}")
    logger.info(f"  密码: {admin_password}")
    logger.info("=" * 50)
    logger.info("⚠️  请在首次登录后立即修改密码！")
    logger.info("=" * 50)


if __name__ == "__main__":
    asyncio.run(init_database())

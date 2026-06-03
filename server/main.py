#!/usr/bin/env python3
# -*- coding: utf-8 -*-
"""
锦书 (Jinshu) - 服务端主程序
极简照片投屏系统 - 多对多支持
"""

from fastapi import FastAPI, WebSocket, UploadFile, File, Form, WebSocketDisconnect, Request, Response
from fastapi.responses import HTMLResponse, FileResponse, JSONResponse
from fastapi.staticfiles import StaticFiles
from fastapi.middleware.cors import CORSMiddleware
from fastapi.templating import Jinja2Templates
from tortoise.contrib.fastapi import register_tortoise
from tortoise.exceptions import DoesNotExist, IntegrityError
from typing import List, Optional
from loguru import logger
from io import BytesIO
import json
import uuid
import time
import os
from pathlib import Path
import shutil
from urllib.parse import quote
from PIL import Image
from pillow_heif import register_heif_opener

from models import User, Device, Binding, Session, PhotoHistory

# 注册HEIF/HEIC支持
register_heif_opener()

# 配置
BASE_DIR = Path(__file__).parent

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

# 外部访问基准 URL (画廊和文字投送 URL)
BASE_URL = os.getenv("BASE_URL", "http://localhost:8000")

DATA_DIR = BASE_DIR / "data"
UPLOAD_DIR = BASE_DIR / "uploads"
STATIC_DIR = BASE_DIR / "static"
TEMPLATE_DIR = BASE_DIR / "templates"

# 确保目录存在
DATA_DIR.mkdir(exist_ok=True)
UPLOAD_DIR.mkdir(exist_ok=True)
STATIC_DIR.mkdir(exist_ok=True)
THUMBNAIL_DIR = UPLOAD_DIR / "thumbnails"
THUMBNAIL_DIR.mkdir(exist_ok=True)

# 数据库文件路径
DB_PATH = DATA_DIR / "jinshu.db"

# Session 配置
SESSION_EXPIRE_DAYS = 7  # Session 有效期7天

# 配置日志
logger.add(
    DATA_DIR / "jinshu.log",
    rotation="10 MB",
    retention="30 days",
    level="INFO",
    format="{time:YYYY-MM-DD HH:mm:ss} | {level} | {message}"
)

# 应用初始化
app = FastAPI(title="锦书投屏系统")

# 初始化模板
templates = Jinja2Templates(directory=str(TEMPLATE_DIR))

# 配置CORS
app.add_middleware(
    CORSMiddleware,
    allow_origins=["*"],
    allow_credentials=True,
    allow_methods=["*"],
    allow_headers=["*"],
)

# 挂载静态文件
app.mount("/static", StaticFiles(directory=str(STATIC_DIR)), name="static")

# 内存数据
online_devices = {}  # {device_id: websocket}


# 认证辅助函数
async def create_session(username: str) -> str:
    """创建登录会话"""
    session_id = str(uuid.uuid4())
    expires_at = time.time() + (SESSION_EXPIRE_DAYS * 24 * 3600)

    await Session.create(
        session_id=session_id,
        user_id=username,
        created_at=time.time(),
        expires_at=expires_at
    )

    return session_id


async def verify_session(session_id: str) -> Optional[str]:
    """验证会话并返回用户ID"""
    if not session_id:
        return None

    try:
        session = await Session.get(session_id=session_id)

        # 检查是否过期
        if await session.is_expired():
            await session.delete()
            return None

        return session.user_id
    except DoesNotExist:
        return None


async def get_current_user(request: Request) -> Optional[str]:
    """从请求中获取当前用户"""
    session_id = request.cookies.get('session_id')
    return await verify_session(session_id)


@app.on_event("startup")
async def startup_event():
    """应用启动时初始化"""
    logger.info("=" * 50)
    logger.info("🚀 锦书投屏系统启动成功")
    logger.info("=" * 50)
    logger.info(f"📂 数据库: {DB_PATH}")
    logger.info(f"📁 上传目录: {UPLOAD_DIR}")
    logger.info("=" * 50)

    # 初始化默认用户
    admin_user = os.getenv("DEFAULT_ADMIN_USER", "admin")
    admin_pass = os.getenv("DEFAULT_ADMIN_PASSWORD", "admin123")
    try:
        await User.get(username=admin_user)
        logger.info(f"✅ 默认用户 {admin_user} 已存在")
    except DoesNotExist:
        # 创建默认用户
        password_hash = User.hash_password(admin_pass)
        await User.create(
            username=admin_user,
            password_hash=password_hash
        )
        logger.info(f"✅ 已创建默认用户: {admin_user} / {admin_pass}")
        logger.warning("⚠️  建议登录后修改默认密码")


@app.get("/")
async def root(request: Request):
    """根路径 - 检查登录状态"""
    user_id = await get_current_user(request)

    if not user_id:
        # 未登录，跳转到登录页
        return FileResponse(STATIC_DIR / "login.html")

    # 已登录，显示主页
    return FileResponse(STATIC_DIR / "index.html")


@app.post("/api/login")
async def login(
    username: str = Form(...),
    password: str = Form(...),
):
    """用户登录"""
    try:
        user = await User.get(username=username)

        if await user.verify_password(password):
            session_id = await create_session(username)

            # 设置 Cookie
            response = JSONResponse(
                content={"status": "ok", "message": "登录成功"}
            )

            response.set_cookie(
                key="session_id",
                value=session_id,
                max_age=SESSION_EXPIRE_DAYS * 24 * 3600,
                httponly=True,
                samesite="lax",
                path="/"  # 明确设置路径为根，解决PC前端跳转后Cookie丢失问题
            )

            logger.info(f"✅ 用户登录成功: {username}")
            logger.info(f"   Session ID: {session_id[:16]}...")
            return response
        else:
            logger.warning(f"❌ 登录失败: {username} - 密码错误")
            return JSONResponse(content={"error": "用户名或密码错误"}, status_code=401)
    except DoesNotExist:
        logger.warning(f"❌ 登录失败: {username} - 用户不存在")
        return JSONResponse(content={"error": "用户名或密码错误"}, status_code=401)


@app.post("/api/logout")
async def logout(request: Request):
    """用户登出"""
    session_id = request.cookies.get('session_id')

    if session_id:
        try:
            session = await Session.get(session_id=session_id)
            await session.delete()
            logger.info(f"✅ 用户登出: {session.user_id}")
        except DoesNotExist:
            pass

    # 清除 Cookie
    response = JSONResponse(content={"status": "ok"})
    response.delete_cookie("session_id", path="/")  # 登出也需要指定路径

    return response


@app.get("/api/current-user")
async def get_user_info(request: Request):
    """获取当前用户信息"""
    username = await get_current_user(request)
    if not username:
        return {"error": "未登录"}

    return {"username": username}


@app.post("/api/change-password")
async def change_password(
    request: Request,
    old_password: str = Form(...),
    new_password: str = Form(...),
):
    """修改密码"""
    # 验证登录状态
    username = await get_current_user(request)
    if not username:
        return {"error": "未登录"}

    # 获取用户对象
    try:
        user_obj = await User.get(username=username)
    except DoesNotExist:
        return {"error": "用户不存在"}

    # 验证旧密码
    if not await user_obj.verify_password(old_password):
        logger.warning(f"❌ 修改密码失败: {user_obj.username} - 旧密码错误")
        return {"error": "旧密码错误"}

    # 更新密码
    user_obj.password_hash = User.hash_password(new_password)
    await user_obj.save()

    logger.info(f"✅ 密码修改成功: {user_obj.username}")
    return {"status": "ok", "message": "密码修改成功"}


@app.websocket("/ws/device/{device_id}")
async def device_websocket(websocket: WebSocket, device_id: str):
    """
    Windows设备WebSocket连接端点
    设备通过此连接保持在线并接收指令
    """
    await websocket.accept()
    online_devices[device_id] = websocket

    logger.info(f"✅ 设备上线: {device_id}")

    try:
        device = await Device.get(device_id=device_id)

        # 检查设备是否已绑定用户
        bindings = await Binding.filter(device_id=device_id).all()

        if bindings:
            # 已绑定，获取绑定的用户列表
            user_ids = [b.user_id for b in bindings]
            users_str = ", ".join(user_ids)

            # 通知设备已配对状态
            await websocket.send_json({
                "cmd": "PAIRED",
                "users": users_str
            })
            logger.info(f"✅ 设备已绑定: {device.name} → 用户: {users_str}")
        else:
            # 未绑定，生成4位配对码
            pair_code = str(uuid.uuid4().int)[:4]
            pair_expire = time.time() + 300  # 5分钟有效期

            device.pair_code = pair_code
            device.pair_expire = pair_expire
            await device.save()

            # 通知设备显示配对码
            await websocket.send_json({
                "cmd": "SHOW_PAIR_CODE",
                "code": pair_code
            })
            logger.info(f"📱 生成配对码: {pair_code} (设备ID: {device_id}, 设备名: {device.name})")

    except DoesNotExist:
        # 新设备，生成4位配对码
        pair_code = str(uuid.uuid4().int)[:4]
        pair_expire = time.time() + 300  # 5分钟有效期

        await Device.create(
            device_id=device_id,
            name=f"设备{device_id[:8]}",
            pair_code=pair_code,
            pair_expire=pair_expire,
            created_at=time.time()
        )

        # 通知设备显示配对码
        await websocket.send_json({
            "cmd": "SHOW_PAIR_CODE",
            "code": pair_code
        })
        logger.info(f"📱 生成配对码: {pair_code} (设备ID: {device_id})")

    try:
        # 保持连接并接收心跳
        while True:
            data = await websocket.receive_text()
            # 处理心跳消息
            if data == "ping":
                await websocket.send_text("pong")

    except WebSocketDisconnect:
        logger.info(f"❌ 设备离线: {device_id}")

    finally:
        # 清理在线设备记录
        if device_id in online_devices:
            del online_devices[device_id]


@app.post("/api/pair")
async def pair_device(
    request: Request,
    pair_code: str = Form(...),
    device_name: str = Form(...)
):
    """
    设备配对接口
    用户输入配对码绑定设备
    """
    # 验证登录
    user_id = await get_current_user(request)
    if not user_id:
        return {"error": "未登录"}

    try:
        # 查找配对码对应的设备
        device = await Device.get(pair_code=pair_code)

        # 检查配对码是否过期
        if time.time() > device.pair_expire:
            return {"error": "配对码已过期，请在Windows程序中重新生成"}

        # 更新设备信息
        device.name = device_name
        device.pair_code = None
        device.pair_expire = None
        await device.save()

        # 建立绑定关系
        try:
            await Binding.create(
                user_id=user_id,
                device_id=device.device_id,
                created_at=time.time()
            )
            logger.info(f"🔗 设备绑定成功: {device_name} (用户: {user_id})")

            # 通知在线的设备更新状态
            ws = online_devices.get(device.device_id)
            if ws:
                try:
                    await ws.send_json({
                        "cmd": "PAIRED",
                        "users": user_id
                    })
                except:
                    pass

            return {
                "status": "ok",
                "device_id": device.device_id,
                "device_name": device_name
            }
        except IntegrityError:
            return {"error": "设备已绑定"}

    except DoesNotExist:
        return {"error": "配对码无效，请检查输入"}


@app.get("/api/devices")
async def list_devices(request: Request):
    """
    获取用户绑定的设备列表
    返回设备ID、名称、在线状态
    """
    # 验证登录
    user_id = await get_current_user(request)
    if not user_id:
        return {"error": "未登录"}

    # 查询用户绑定的设备
    bindings = await Binding.filter(user_id=user_id).all()
    device_ids = [b.device_id for b in bindings]

    devices = await Device.filter(device_id__in=device_ids).all()

    result = []
    for device in devices:
        result.append({
            "id": device.device_id,
            "name": device.name,
            "online": device.device_id in online_devices,
            "created_at": device.created_at
        })

    return result


@app.post("/api/send")
async def send_photos(
    request: Request,
    files: List[UploadFile] = File(...),
    device_ids: str = Form(...)
):
    """
    发送照片/视频到指定设备
    支持多文件、多设备同时投送
    """
    # 验证登录
    user_id = await get_current_user(request)
    if not user_id:
        return {"error": "未登录"}

    # 解析设备ID列表
    try:
        target_device_ids = json.loads(device_ids)
    except:
        return {"error": "设备ID格式错误"}

    # 验证权限
    bindings = await Binding.filter(
        user_id=user_id,
        device_id__in=target_device_ids
    ).all()

    valid_devices = [b.device_id for b in bindings]

    if not valid_devices:
        return {"error": "没有可用设备或无权限"}

    # 创建会话目录
    session_id = str(uuid.uuid4())
    session_dir = UPLOAD_DIR / session_id
    session_dir.mkdir(exist_ok=True)

    # 保存所有文件（图片和视频）
    saved_files = []
    for idx, file in enumerate(files):
        # 限制文件类型（图片或视频）
        is_image = file.content_type.startswith("image/")
        is_video = file.content_type.startswith("video/")

        if not (is_image or is_video):
            continue

        # 生成文件名
        ext = file.filename.split(".")[-1].lower() if "." in file.filename else ("jpg" if is_image else "mp4")
        prefix = "img" if is_image else "vid"

        # 检查是否是HEIC/HEIF格式
        is_heic = ext in ['heic', 'heif'] or file.content_type in ['image/heic', 'image/heif']

        if is_image:
            # 图片处理：优化尺寸和质量
            filename = f"{prefix}_{idx:02d}.jpg"
            file_path = session_dir / filename

            try:
                # 读取图片
                img = Image.open(file.file)

                # 处理EXIF方向信息（修正iPhone等设备拍摄的照片方向）
                try:
                    from PIL import ImageOps
                    img = ImageOps.exif_transpose(img)
                    logger.info(f"   🔄 已处理EXIF方向信息")
                except Exception as e:
                    logger.debug(f"   ℹ️  无EXIF方向信息或处理失败: {e}")

                # 转换为RGB（移除alpha通道）
                if img.mode in ('RGBA', 'LA', 'P'):
                    background = Image.new('RGB', img.size, (255, 255, 255))
                    if img.mode == 'P':
                        img = img.convert('RGBA')
                    background.paste(img, mask=img.split()[-1] if img.mode in ('RGBA', 'LA') else None)
                    img = background
                elif img.mode != 'RGB':
                    img = img.convert('RGB')

                # 限制最大分辨率为2K (2560x1440)
                max_width = 2560
                max_height = 1440

                # 计算缩放比例
                width, height = img.size
                if width > max_width or height > max_height:
                    # 保持宽高比缩放
                    ratio = min(max_width / width, max_height / height)
                    new_width = int(width * ratio)
                    new_height = int(height * ratio)
                    img = img.resize((new_width, new_height), Image.Resampling.LANCZOS)
                    logger.info(f"   📐 图片缩放: {width}x{height} -> {new_width}x{new_height}")

                # 自适应质量压缩，目标文件大小1-2MB
                quality = 85
                max_file_size = 2 * 1024 * 1024  # 2MB
                target_file_size = 1 * 1024 * 1024  # 目标1MB

                # 尝试不同质量等级，找到合适的压缩率
                for q in [85, 80, 75, 70, 65]:
                    # 保存到临时缓冲区测试大小
                    buffer = BytesIO()
                    img.save(buffer, 'JPEG', quality=q, optimize=True, progressive=True)
                    file_size = buffer.tell()

                    if file_size <= max_file_size:
                        quality = q
                        # 如果接近目标大小，就使用这个质量
                        if file_size <= target_file_size * 1.2:
                            break

                # 保存为优化的JPG（渐进式，优化）
                img.save(file_path, 'JPEG', quality=quality, optimize=True, progressive=True)

                final_size = file_path.stat().st_size / 1024  # KB
                logger.info(f"   ✅ 图片优化成功: {file.filename} -> {filename} ({final_size:.1f}KB, 质量{quality}%)")

            except Exception as e:
                logger.error(f"   ❌ 图片处理失败: {file.filename} - {e}")
                continue
        else:
            # 视频文件，直接保存
            filename = f"{prefix}_{idx:02d}.{ext}"
            file_path = session_dir / filename

            # 保存文件
            with open(file_path, "wb") as f:
                shutil.copyfileobj(file.file, f)

            video_size = file_path.stat().st_size / (1024 * 1024)  # MB
            logger.info(f"   ✅ 视频保存成功: {file.filename} -> {filename} ({video_size:.1f}MB)")

        saved_files.append(filename)

    if not saved_files:
        return {"error": "没有有效的图片或视频文件"}

    # 生成画廊URL
    gallery_url = f"{BASE_URL}/gallery/{session_id}"

    # 详细日志：记录保存的文件
    logger.info("=" * 60)
    logger.info(f"📤 准备发送媒体文件")
    logger.info(f"   会话ID: {session_id}")
    logger.info(f"   画廊URL: {gallery_url}")
    logger.info(f"   文件数量: {len(saved_files)}")
    for idx, filename in enumerate(saved_files, 1):
        file_path = session_dir / filename
        file_size = file_path.stat().st_size / 1024  # KB
        logger.info(f"   [{idx}] {filename} ({file_size:.1f} KB)")
        logger.info(f"       访问URL: /uploads/{session_id}/{filename}")
    logger.info("=" * 60)

    # 推送到所有在线设备
    success_count = 0
    offline_devices = []

    for device_id in valid_devices:
        ws = online_devices.get(device_id)

        if ws:
            try:
                device = await Device.get(device_id=device_id)

                message = {
                    "cmd": "SHOW",
                    "url": gallery_url,
                    "count": len(saved_files)
                }

                await ws.send_json(message)
                success_count += 1

                logger.info(f"✅ 发送成功")
                logger.info(f"   设备: {device.name} (ID: {device_id})")
                logger.info(f"   消息: {message}")
            except Exception as e:
                logger.error(f"❌ 发送失败: {device.name} - {e}")
                offline_devices.append(device.name)
        else:
            try:
                device = await Device.get(device_id=device_id)
                logger.warning(f"⚠️  设备离线: {device.name} (ID: {device_id})")
                offline_devices.append(device.name)
            except:
                logger.error(f"❌ 未知设备: {device_id}")
                offline_devices.append("未知设备")

    # 保存历史记录（为每张照片创建缩略图并保存）
    if success_count > 0:
        for filename in saved_files:
            file_path = session_dir / filename

            # 只为图片生成缩略图
            thumbnail_path = None
            if filename.startswith("img_"):
                try:
                    thumb_filename = f"thumb_{filename}"
                    thumb_path = THUMBNAIL_DIR / thumb_filename

                    # 生成缩略图 (300x300)
                    img = Image.open(file_path)
                    img.thumbnail((300, 300), Image.Resampling.LANCZOS)
                    img.save(thumb_path, 'JPEG', quality=85, optimize=True)

                    thumbnail_path = f"/uploads/thumbnails/{thumb_filename}"
                    logger.info(f"   ��� 缩略图生成: {thumb_filename}")
                except Exception as e:
                    logger.error(f"   ❌ 缩略图生成失败: {e}")

            # 保存历史记录
            try:
                await PhotoHistory.create(
                    user_id=user_id,
                    photo_path=f"/uploads/{session_id}/{filename}",
                    thumbnail_path=thumbnail_path,
                    device_ids=valid_devices,
                    sent_at=time.time()
                )
            except Exception as e:
                logger.error(f"   ❌ 保存历史记录失败: {e}")

    return {
        "status": "ok",
        "session_id": session_id,
        "photo_count": len(saved_files),
        "sent_to": success_count,
        "total_devices": len(valid_devices),
        "offline_devices": offline_devices
    }


@app.post("/api/close")
async def close_gallery(
    request: Request,
    device_ids: str = Form(...)
):
    """
    关闭指定设备的画廊
    """
    # 验证登录
    user_id = await get_current_user(request)
    if not user_id:
        logger.warning("❌ 关闭画廊失败: 未登录")
        return {"error": "未登录"}

    logger.info("=" * 60)
    logger.info("🚫 收到关闭画廊请求")
    logger.info(f"   用户: {user_id}")
    logger.info(f"   设备ID列表: {device_ids}")

    try:
        target_device_ids = json.loads(device_ids)
        logger.info(f"   解析后设备数量: {len(target_device_ids)}")
    except Exception as e:
        logger.error(f"❌ 解析设备ID失败: {e}")
        return {"error": "设备ID格式错误"}

    # 验证权限
    bindings = await Binding.filter(
        user_id=user_id,
        device_id__in=target_device_ids
    ).all()

    valid_devices = [b.device_id for b in bindings]
    logger.info(f"   有权限的设备数量: {len(valid_devices)}")

    success_count = 0
    failed_devices = []

    for device_id in valid_devices:
        ws = online_devices.get(device_id)
        if ws:
            try:
                device = await Device.get(device_id=device_id)
                logger.info(f"   发送关闭命令到: {device.name} (ID: {device_id})")

                await ws.send_json({"cmd": "CLOSE"})
                success_count += 1

                logger.info(f"   ✅ 已发送关闭命令: {device.name}")
            except Exception as e:
                logger.error(f"   ❌ 发送失败: {device.name} - {e}")
                failed_devices.append(device.name)
        else:
            try:
                device = await Device.get(device_id=device_id)
                logger.warning(f"   ⚠️  设备离线: {device.name} (ID: {device_id})")
                failed_devices.append(device.name)
            except:
                logger.error(f"   ❌ 未知设备: {device_id}")
                failed_devices.append("未知设备")

    logger.info(f"📊 关闭结果: 成功 {success_count}/{len(valid_devices)}")
    if failed_devices:
        logger.info(f"   失败的设备: {', '.join(failed_devices)}")
    logger.info("=" * 60)

    return {
        "status": "ok",
        "closed": success_count,
        "failed": failed_devices
    }


@app.post("/api/device/delete")
async def delete_device(
    request: Request,
    device_id: str = Form(...)
):
    """
    删除设备绑定
    """
    # 验证登录
    user_id = await get_current_user(request)
    if not user_id:
        return {"error": "未登录"}

    try:
        # 检查设备是否属于当前用户
        binding = await Binding.get(user_id=user_id, device_id=device_id)

        # 删除绑定关系
        await binding.delete()

        # 获取设备信息
        try:
            device = await Device.get(device_id=device_id)
            device_name = device.name
        except DoesNotExist:
            device_name = "未知设备"

        # 如果设备在线，断开连接
        if device_id in online_devices:
            try:
                ws = online_devices[device_id]
                await ws.close()
                del online_devices[device_id]
            except:
                pass

        logger.info(f"🗑️  删除设备绑定: {device_name} (用户: {user_id})")

        return {
            "status": "ok",
            "device_name": device_name
        }

    except DoesNotExist:
        return {"error": "设备不存在或无权限"}
    except Exception as e:
        logger.error(f"❌ 删除设备失败: {e}")
        return {"error": "删除失败"}


@app.post("/api/send-text")
async def send_text_message(
    request: Request,
    text: str = Form(...),
    image: Optional[UploadFile] = File(None),
    device_ids: str = Form(...)
):
    """
    发送文字消息到指定设备（可选配图）
    """
    # 验证登录
    user_id = await get_current_user(request)
    if not user_id:
        return {"error": "未登录"}

    # 解析设备ID列表
    try:
        target_device_ids = json.loads(device_ids)
    except:
        return {"error": "设备ID格式错误"}

    # 验证权限
    bindings = await Binding.filter(
        user_id=user_id,
        device_id__in=target_device_ids
    ).all()

    valid_devices = [b.device_id for b in bindings]

    if not valid_devices:
        return {"error": "没有可用设备或无权限"}

    # 生成文字消息会话ID
    session_id = str(uuid.uuid4())

    # 处理图片（如果有）
    image_url = None
    if image and image.content_type.startswith("image/"):
        # 创建会话目录
        session_dir = UPLOAD_DIR / session_id
        session_dir.mkdir(exist_ok=True)

        # 保存并优化图片
        filename = "message_image.jpg"
        file_path = session_dir / filename

        try:
            # 读取图片
            img = Image.open(image.file)

            # 处理EXIF方向
            try:
                from PIL import ImageOps
                img = ImageOps.exif_transpose(img)
            except:
                pass

            # 转换为RGB
            if img.mode in ('RGBA', 'LA', 'P'):
                background = Image.new('RGB', img.size, (255, 255, 255))
                if img.mode == 'P':
                    img = img.convert('RGBA')
                background.paste(img, mask=img.split()[-1] if img.mode in ('RGBA', 'LA') else None)
                img = background
            elif img.mode != 'RGB':
                img = img.convert('RGB')

            # 限制最大分辨率
            max_width = 2560
            max_height = 1440
            width, height = img.size
            if width > max_width or height > max_height:
                ratio = min(max_width / width, max_height / height)
                new_width = int(width * ratio)
                new_height = int(height * ratio)
                img = img.resize((new_width, new_height), Image.Resampling.LANCZOS)

            # 保存优化后的图片
            img.save(file_path, 'JPEG', quality=85, optimize=True)

            # 生成图片URL
            image_url = f"/uploads/{session_id}/{filename}"
            logger.info(f"   ✅ 配图保存成功: {filename}")
        except Exception as e:
            logger.error(f"   ❌ 配图处理失败: {e}")

    # 生成文字消息页面URL
    encoded_text = quote(text, safe='')
    text_url = f"{BASE_URL}/text/{session_id}?text={encoded_text}"
    if image_url:
        text_url += f"&image={quote(image_url, safe='')}"

    logger.info("=" * 60)
    logger.info(f"💬 发送文字消息")
    logger.info(f"   会话ID: {session_id}")
    logger.info(f"   文字内容: {text[:50]}{'...' if len(text) > 50 else ''}")
    logger.info(f"   配图: {'是' if image_url else '否'}")
    logger.info(f"   页面URL: {text_url}")
    logger.info("=" * 60)

    # 推送到所有在线设备
    success_count = 0
    offline_devices = []

    for device_id in valid_devices:
        ws = online_devices.get(device_id)

        if ws:
            try:
                device = await Device.get(device_id=device_id)

                message = {
                    "cmd": "SHOW",
                    "url": text_url,
                    "count": 1
                }

                await ws.send_json(message)
                success_count += 1

                logger.info(f"✅ 文字消息发送成功")
                logger.info(f"   设备: {device.name} (ID: {device_id})")
            except Exception as e:
                logger.error(f"❌ 发送失败: {device.name} - {e}")
                offline_devices.append(device.name)
        else:
            try:
                device = await Device.get(device_id=device_id)
                logger.warning(f"⚠️  设备离线: {device.name} (ID: {device_id})")
                offline_devices.append(device.name)
            except:
                logger.error(f"❌ 未知设备: {device_id}")
                offline_devices.append("未知设备")

    return {
        "status": "ok",
        "session_id": session_id,
        "sent_to": success_count,
        "total_devices": len(valid_devices),
        "offline_devices": offline_devices
    }


@app.get("/gallery/{session_id}")
async def gallery_page(session_id: str):
    """
    画廊展示页面
    全屏轮播展示照片和视频
    """
    logger.info("=" * 60)
    logger.info(f"🖼️  访问画廊页面")
    logger.info(f"   会话ID: {session_id}")

    session_dir = UPLOAD_DIR / session_id

    if not session_dir.exists():
        logger.error(f"❌ 画廊目录不存在: {session_dir}")
        return HTMLResponse("<h1>画廊不存在或已过期</h1>", status_code=404)

    # 获取所有媒体文件（图片和视频）
    all_files = sorted([f.name for f in session_dir.iterdir() if f.is_file()])

    if not all_files:
        logger.error(f"❌ 画廊目录为空: {session_dir}")
        return HTMLResponse("<h1>画廊中没有内容</h1>", status_code=404)

    logger.info(f"   找到 {len(all_files)} 个文件:")
    for idx, filename in enumerate(all_files, 1):
        file_path = session_dir / filename
        file_size = file_path.stat().st_size / 1024  # KB
        logger.info(f"   [{idx}] {filename} ({file_size:.1f} KB)")

    # 区分图片和视频
    media_items = []
    for filename in all_files:
        ext = filename.split(".")[-1].lower()
        is_video = ext in ['mp4', 'webm', 'mov', 'avi', 'mkv']
        url = f"/uploads/{session_id}/{filename}"
        media_items.append({
            "url": url,
            "type": "video" if is_video else "image"
        })
        logger.info(f"   媒体项: {url} ({'视频' if is_video else '图片'})")

    logger.info(f"✅ 生成画廊页面成功")
    logger.info("=" * 60)

    # 使用模板渲染
    return templates.TemplateResponse("gallery.html", {
        "request": {},  # Jinja2Templates 需要 request 参数
        "media_items": media_items
    })


@app.get("/text/{session_id}")
async def text_message_page(
    session_id: str,
    text: str = "",
    image: str = ""
):
    """
    文字消息展示页面
    全屏显示文字消息，支持可选配图
    """
    logger.info("=" * 60)
    logger.info(f"💬 访问文字消息页面")
    logger.info(f"   会话ID: {session_id}")
    logger.info(f"   文字内容: {text[:50]}{'...' if len(text) > 50 else ''}")
    logger.info(f"   配图: {'是' if image else '否'}")
    logger.info("=" * 60)

    # 使用模板渲染
    return templates.TemplateResponse("message.html", {
        "request": {},
        "text": text,
        "image": image
    })


# 静态文件访问（上传的图片）
@app.get("/uploads/{session_id}/{filename}")
async def get_uploaded_file(session_id: str, filename: str):
    """访问上传的图片文件"""
    file_path = UPLOAD_DIR / session_id / filename

    if not file_path.exists():
        return HTMLResponse("文件不存在", status_code=404)

    return FileResponse(file_path)


@app.get("/api/history")
async def get_photo_history(request: Request, days: int = 30):
    """获取照片发送历史记录"""
    user_id = await get_current_user(request)
    if not user_id:
        return {"error": "未登录"}

    # 计算时间范围
    time_limit = time.time() - (days * 24 * 3600)

    # 查询历史记录
    history = await PhotoHistory.filter(
        user_id=user_id,
        sent_at__gte=time_limit
    ).all()

    # 按天分组
    from datetime import datetime
    grouped_history = {}

    for record in history:
        # 转换为日期字符串
        date = datetime.fromtimestamp(record.sent_at).strftime("%Y-%m-%d")

        if date not in grouped_history:
            grouped_history[date] = []

        grouped_history[date].append({
            "id": record.id,
            "photo_path": record.photo_path,
            "thumbnail_path": record.thumbnail_path,
            "device_ids": record.device_ids,
            "sent_at": record.sent_at,
            "date_str": datetime.fromtimestamp(record.sent_at).strftime("%H:%M:%S")
        })

    return {
        "status": "ok",
        "history": grouped_history,
        "total": len(history)
    }


@app.post("/api/history/resend")
async def resend_photos(
    request: Request,
    photo_ids: str = Form(...),
    device_ids: str = Form(...)
):
    """重新发送历史照片"""
    user_id = await get_current_user(request)
    if not user_id:
        return {"error": "未登录"}

    try:
        target_photo_ids = json.loads(photo_ids)
        target_device_ids = json.loads(device_ids)
    except:
        return {"error": "参数格式错误"}

    # 验证权限
    bindings = await Binding.filter(
        user_id=user_id,
        device_id__in=target_device_ids
    ).all()

    valid_devices = [b.device_id for b in bindings]
    if not valid_devices:
        return {"error": "没有可用设备或无权限"}

    # 查询历史记录
    photos = await PhotoHistory.filter(
        id__in=target_photo_ids,
        user_id=user_id
    ).all()

    if not photos:
        return {"error": "未找到照片记录"}

    # 创建新的会话目录
    session_id = str(uuid.uuid4())
    session_dir = UPLOAD_DIR / session_id
    session_dir.mkdir(exist_ok=True)

    # 复制照片到新会话目录
    saved_files = []
    for idx, photo in enumerate(photos):
        # 获取原始文件路径
        original_path = BASE_DIR / photo.photo_path.lstrip("/")

        if not original_path.exists():
            logger.warning(f"⚠️  原始照片不存在: {original_path}")
            continue

        # 生成新文件名
        ext = original_path.suffix
        new_filename = f"img_{idx:02d}{ext}"
        new_path = session_dir / new_filename

        # 复制文件
        shutil.copy2(original_path, new_path)
        saved_files.append(new_filename)

        logger.info(f"   ��� 复制照片: {new_filename}")

    if not saved_files:
        return {"error": "没有可发送的照片"}

    # 生成画廊URL
    gallery_url = f"{BASE_URL}/gallery/{session_id}"

    # 推送到设备
    success_count = 0
    offline_devices = []

    for device_id in valid_devices:
        ws = online_devices.get(device_id)

        if ws:
            try:
                device = await Device.get(device_id=device_id)
                message = {
                    "cmd": "SHOW",
                    "url": gallery_url,
                    "count": len(saved_files)
                }

                await ws.send_json(message)
                success_count += 1
                logger.info(f"✅ 重新发送成功: {device.name}")
            except Exception as e:
                logger.error(f"❌ 发送失败: {e}")
                offline_devices.append(device.name if 'device' in locals() else "未知设备")
        else:
            try:
                device = await Device.get(device_id=device_id)
                offline_devices.append(device.name)
            except:
                offline_devices.append("未知设备")

    return {
        "status": "ok",
        "session_id": session_id,
        "photo_count": len(saved_files),
        "sent_to": success_count,
        "offline_devices": offline_devices
    }


@app.post("/api/history/delete")
async def delete_photo_history(
    request: Request,
    photo_ids: str = Form(...)
):
    """删除照片历史记录"""
    user_id = await get_current_user(request)
    if not user_id:
        return {"error": "未登录"}

    try:
        target_photo_ids = json.loads(photo_ids)
    except:
        return {"error": "参数格式错误"}

    # 查询并删除历史记录
    deleted_count = 0
    for photo_id in target_photo_ids:
        try:
            photo = await PhotoHistory.get(id=photo_id, user_id=user_id)

            # 删除实际文件(如果存在)
            try:
                photo_path = BASE_DIR / photo.photo_path.lstrip("/")
                if photo_path.exists():
                    photo_path.unlink()
                    logger.info(f"   🗑️  删除照片文件: {photo_path}")

                # 删除缩略图
                if photo.thumbnail_path:
                    thumb_path = BASE_DIR / photo.thumbnail_path.lstrip("/")
                    if thumb_path.exists():
                        thumb_path.unlink()
                        logger.info(f"   🗑️  删除缩略图: {thumb_path}")
            except Exception as e:
                logger.warning(f"   ⚠️  删除文件失败: {e}")

            # 删除数据库记录
            await photo.delete()
            deleted_count += 1

        except DoesNotExist:
            logger.warning(f"   ⚠️  照片记录不存在: {photo_id}")
            continue

    logger.info(f"🗑️  删除历史记录: {deleted_count} 条 (用户: {user_id})")

    return {
        "status": "ok",
        "deleted": deleted_count
    }


@app.get("/api/status")
async def system_status():
    """系统状态接口"""
    total_devices = await Device.all().count()
    total_users = await User.all().count()

    return {
        "online_devices": len(online_devices),
        "total_devices": total_devices,
        "total_users": total_users,
        "total_sessions": len(list(UPLOAD_DIR.iterdir()))
    }


# 注册 Tortoise-ORM
register_tortoise(
    app,
    db_url=f"sqlite://{DB_PATH}",
    modules={"models": ["models"]},
    generate_schemas=True,
    add_exception_handlers=True,
)


if __name__ == "__main__":
    import uvicorn
    logger.info("=" * 50)
    logger.info("🚀 锦书投屏系统启动中...")
    logger.info("=" * 50)
    logger.info(f"📂 数据目录: {DATA_DIR}")
    logger.info(f"📁 上传目录: {UPLOAD_DIR}")
    logger.info(f"🌐 访问地址: http://localhost:8000")
    logger.info("=" * 50)

    uvicorn.run(app, host="0.0.0.0", port=8000, log_level="info")

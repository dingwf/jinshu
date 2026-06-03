#!/usr/bin/env python3
# -*- coding: utf-8 -*-
"""
锦书 (Jinshu) - Windows接收端程序
静默守护，接收照片投屏指令
"""

import asyncio
import websockets
import json
import uuid
import subprocess
import os
import sys
import time
import tkinter as tk
from tkinter import ttk
from pathlib import Path
from threading import Thread
import psutil
from datetime import datetime
import hashlib

# 系统托盘支持
try:
    import pystray
    from PIL import Image, ImageDraw
    HAS_TRAY = True
except ImportError:
    HAS_TRAY = False

# Windows 特定模块
try:
    import winreg
except ImportError:
    winreg = None

# 配置目录 - 使用用户目录确保稳定
APPDATA_DIR = Path(os.getenv('APPDATA')) / 'Jinshu'
APPDATA_DIR.mkdir(exist_ok=True)

# 配置文件路径
DEVICE_ID_FILE = APPDATA_DIR / "device_id.txt"
CONFIG_FILE = APPDATA_DIR / "config.json"
LOCK_FILE = APPDATA_DIR / "agent.lock"  # 单实例锁文件
PAIR_CODE_FILE = APPDATA_DIR / "pair_code.txt"  # 配对码文件

# 服务器配置默认值 (可通过 APPDATA/Jinshu/config.json 中的 server_url 自定义)
SERVER_URL = "wss://jins.yourdomain.com/ws/device"

# 全局变量
browser_process = None
browser_start_time = None  # 记录浏览器启动时间
device_id = None
main_window = None
ws_connection = None
status_label = None
pair_code_label = None  # 配对码标签
current_pair_code = None  # 当前配对码
log_text = None
tray_icon = None
lock_file_handle = None  # 锁文件句柄
keep_awake_thread = None  # 保持唤醒线程
keep_awake_running = False  # 保持唤醒标志


def check_single_instance():
    """检查是否已有实例运行"""
    global lock_file_handle

    try:
        # 尝试以独占模式打开锁文件
        if sys.platform == 'win32':
            import msvcrt
            try:
                # Windows: 尝试以独占写入模式打开
                lock_file_handle = open(LOCK_FILE, 'w')
                msvcrt.locking(lock_file_handle.fileno(), msvcrt.LK_NBLCK, 1)
                # 写入当前进程ID
                lock_file_handle.write(str(os.getpid()))
                lock_file_handle.flush()
                return True
            except (IOError, OSError):
                # 文件已被锁定，说明有实例在运行
                return False
        else:
            # 非Windows系统使用fcntl
            import fcntl
            try:
                lock_file_handle = open(LOCK_FILE, 'w')
                fcntl.lockf(lock_file_handle, fcntl.LOCK_EX | fcntl.LOCK_NB)
                lock_file_handle.write(str(os.getpid()))
                lock_file_handle.flush()
                return True
            except (IOError, OSError):
                return False
    except Exception as e:
        print(f"❌ 检查单实例失败: {e}")
        # 如果检查失败，允许继续运行
        return True


def release_lock():
    """释放锁文件"""
    global lock_file_handle

    try:
        if lock_file_handle:
            lock_file_handle.close()
            lock_file_handle = None

        # 删除锁文件
        if LOCK_FILE.exists():
            LOCK_FILE.unlink()
    except Exception as e:
        print(f"⚠️  释放锁文件失败: {e}")


def generate_pair_code(device_id):
    """基于设备ID生成稳定的4位配对码"""
    # 使用MD5哈希设备ID，取后4位数字
    hash_obj = hashlib.md5(device_id.encode('utf-8'))
    hash_hex = hash_obj.hexdigest()

    # 从哈希值中提取数字，确保是4位
    digits = ''.join(c for c in hash_hex if c.isdigit())

    if len(digits) >= 4:
        pair_code = digits[:4]
    else:
        # 如果数字不够，用哈希值的十六进制转十进制补足
        num = int(hash_hex[:8], 16)
        pair_code = str(num)[-4:]

    return pair_code


def get_or_generate_pair_code():
    """获取或生成配对码（已废弃，配对码由服务器生成和管理）"""
    # 配对码现在由服务器端生成和验证
    # Agent 端只负责显示服务器发送的配对码
    pass


def regenerate_pair_code():
    """重新生成配对码（已废弃）"""
    # 配对码现在由服务器端管理
    # Agent 重启后会自动获取新的配对码
    pass





def create_tray_icon():
    """创建系统托盘图标"""
    if not HAS_TRAY:
        return None

    # 加载图标文件
    def load_icon_image():
        try:
            # 尝试从当前目录加载icon.png
            icon_path = Path(__file__).parent / "icon.png"
            if icon_path.exists():
                return Image.open(icon_path)
            else:
                # 如果找不到文件，创建默认图标
                width = 64
                height = 64
                image = Image.new('RGB', (width, height), (255, 255, 255))
                dc = ImageDraw.Draw(image)
                dc.ellipse([8, 8, 56, 56], fill=(21, 93, 252), outline=(74, 144, 226))
                dc.text((22, 18), 'J', fill=(255, 255, 255))
                return image
        except Exception as e:
            print(f"加载图标失败: {e}")
            # 创建默认图标
            width = 64
            height = 64
            image = Image.new('RGB', (width, height), (255, 255, 255))
            dc = ImageDraw.Draw(image)
            dc.ellipse([8, 8, 56, 56], fill=(21, 93, 252), outline=(74, 144, 226))
            dc.text((22, 18), 'J', fill=(255, 255, 255))
            return image

    # 托盘菜单
    def show_window(icon, item):
        """显示主窗口"""
        if main_window:
            def restore():
                main_window.deiconify()  # 恢复窗口
                main_window.lift()  # 提升到最前面
                main_window.focus_force()  # 强制获取焦点
            main_window.after(0, restore)

    def quit_app(icon, item):
        """退出程序"""
        add_log("👋 用户请求退出程序")
        close_gallery()
        if main_window:
            main_window.after(0, lambda: on_exit(main_window))
        icon.stop()

    # 创建菜单
    menu = pystray.Menu(
        pystray.MenuItem("显示窗口", show_window, default=True),
        pystray.MenuItem("关闭画廊", lambda icon, item: close_gallery()),
        pystray.Menu.SEPARATOR,
        pystray.MenuItem("退出程序", quit_app)
    )

    # 创建托盘图标
    icon = pystray.Icon(
        "jinshu",
        load_icon_image(),
        "锦书投屏",
        menu
    )

    return icon


def start_tray_icon():
    """在后台线程启动托盘图标"""
    global tray_icon

    if not HAS_TRAY:
        add_log("⚠️  未安装 pystray，托盘图标不可用")
        return

    tray_icon = create_tray_icon()
    if tray_icon:
        # 在后台线程运行
        Thread(target=tray_icon.run, daemon=True).start()
        add_log("✅ 系统托盘图标已启动")


def get_machine_id():
    """获取 Windows 机器唯一标识"""
    try:
        # 方法1: 使用 wmic 获取主板 UUID
        result = subprocess.run(
            ['wmic', 'csproduct', 'get', 'UUID'],
            capture_output=True,
            text=True,
            timeout=5,
            creationflags=subprocess.CREATE_NO_WINDOW if sys.platform == 'win32' else 0
        )
        lines = result.stdout.strip().split('\n')
        if len(lines) >= 2:
            machine_id = lines[1].strip()
            # 有效的UUID不应该是全F
            if machine_id and machine_id != 'FFFFFFFF-FFFF-FFFF-FFFF-FFFFFFFFFFFF':
                print(f"✅ 使用主板UUID: {machine_id}")
                return machine_id
    except Exception as e:
        print(f"获取主板UUID失败: {e}")

    # 方法2: 使用 Windows MachineGuid (注册表)
    if winreg:
        try:
            key = winreg.OpenKey(
                winreg.HKEY_LOCAL_MACHINE,
                r'SOFTWARE\Microsoft\Cryptography',
                0,
                winreg.KEY_READ | winreg.KEY_WOW64_64KEY
            )
            machine_guid, _ = winreg.QueryValueEx(key, 'MachineGuid')
            winreg.CloseKey(key)
            if machine_guid:
                print(f"✅ 使用 MachineGuid: {machine_guid}")
                return machine_guid
        except Exception as e:
            print(f"获取 MachineGuid 失败: {e}")

    print("⚠️  无法获取硬件ID，将使用文件保存方式")
    return None


def get_device_id():
    """获取或生成设备ID（基于硬件信息）"""
    global device_id

    # 优先使���机器硬件ID
    machine_id = get_machine_id()
    if machine_id:
        device_id = machine_id
        add_log(f"📱 使用硬件设备ID: {device_id[:8]}...{device_id[-8:]}")
        return device_id

    # 如果获取失败，从文件读取或生成
    if DEVICE_ID_FILE.exists():
        try:
            with open(DEVICE_ID_FILE, 'r', encoding='utf-8') as f:
                device_id = f.read().strip()
                if device_id:
                    add_log(f"📱 使用已保存的设备ID: {device_id[:8]}...{device_id[-8:]}")
                    return device_id
        except Exception as e:
            add_log(f"⚠️  读取设备ID失败: {e}")

    # 生成新的设备ID并保存
    device_id = str(uuid.uuid4())

    try:
        with open(DEVICE_ID_FILE, 'w', encoding='utf-8') as f:
            f.write(device_id)
        add_log(f"📱 生成新设备ID: {device_id[:8]}...{device_id[-8:]}")
        add_log(f"   保存位置: {DEVICE_ID_FILE}")
    except Exception as e:
        add_log(f"⚠️  保存设备ID失败: {e}")

    return device_id


def load_config():
    """加载配置"""
    default_config = {
        "server_url": SERVER_URL,  # 默认使用全局常量 SERVER_URL (可被本地配置文件覆盖)
        "browser": "msedge",  # msedge, chrome, firefox
        "fullscreen": True,
        "auto_close_timeout": 0  # 0表示不自动关闭
    }

    if os.path.exists(CONFIG_FILE):
        try:
            with open(CONFIG_FILE, 'r', encoding='utf-8') as f:
                config = json.load(f)
                default_config.update(config)
        except Exception as e:
            print(f"⚠️  读取配置文件失败: {e}")

    return default_config


def find_browser():
    """查找可用的浏览器"""
    browsers = {
        "msedge": [
            "C:\\Program Files (x86)\\Microsoft\\Edge\\Application\\msedge.exe",
            "C:\\Program Files\\Microsoft\\Edge\\Application\\msedge.exe"
        ],
        "chrome": [
            "C:\\Program Files\\Google\\Chrome\\Application\\chrome.exe",
            "C:\\Program Files (x86)\\Google\\Chrome\\Application\\chrome.exe"
        ],
        "firefox": [
            "C:\\Program Files\\Mozilla Firefox\\firefox.exe",
            "C:\\Program Files (x86)\\Mozilla Firefox\\firefox.exe"
        ]
    }

    config = load_config()
    preferred = config.get("browser", "msedge")

    # 先尝试首选浏览器
    for path in browsers.get(preferred, []):
        if os.path.exists(path):
            return path

    # 尝试其他浏览器
    for browser_name, paths in browsers.items():
        for path in paths:
            if os.path.exists(path):
                return path

    return None


def add_log(message):
    """添加日志到窗口"""
    global log_text
    if log_text:
        try:
            timestamp = datetime.now().strftime("%H:%M:%S")
            log_text.insert(tk.END, f"[{timestamp}] {message}\n")
            log_text.see(tk.END)
        except:
            pass
    print(message)


def update_status(text, color="green"):
    """更新状态标签"""
    global status_label
    if status_label:
        try:
            status_label.config(text=text, foreground=color)
        except:
            pass


def update_pair_code(code):
    """更新配对码显示"""
    global pair_code_label, current_pair_code
    current_pair_code = code
    if pair_code_label:
        try:
            pair_code_label.config(text=code, foreground="#155DFC")
        except:
            pass


def show_pairing_window(pair_code):
    """显示配对码窗口"""
    config = load_config()
    server_url = config.get("server_url", SERVER_URL)
    # 动态把 ws(s):// 转换为 http(s):// 并去除路径后缀，构建 Web 地址
    web_url = server_url.replace("wss://", "https://").replace("ws://", "http://").replace("/ws/device", "")

    def create_window():
        root = tk.Toplevel(main_window)
        root.title("锦书 - 设备配对")
        root.geometry("500x300")
        root.configure(bg="#155DFC")

        # 居中显示
        screen_width = root.winfo_screenwidth()
        screen_height = root.winfo_screenheight()
        x = (screen_width - 500) // 2
        y = (screen_height - 300) // 2
        root.geometry(f"500x300+{x}+{y}")

        # 置顶显示
        root.attributes('-topmost', True)

        # 标题
        title_label = tk.Label(
            root,
            text="🔗 首次使用需要配对",
            font=("微软雅黑", 16, "bold"),
            bg="#155DFC",
            fg="white"
        )
        title_label.pack(pady=20)

        # 说明
        info_label = tk.Label(
            root,
            text=f"请在手机上打开网页 {web_url}\n输入以下配对码完成绑定：",
            font=("微软雅黑", 12),
            bg="#155DFC",
            fg="white",
            justify="center"
        )
        info_label.pack(pady=10)

        # 配对码
        code_frame = tk.Frame(root, bg="#fff", relief="solid", borderwidth=2)
        code_frame.pack(pady=20)

        code_label = tk.Label(
            code_frame,
            text=pair_code,
            font=("Arial", 48, "bold"),
            bg="#fff",
            fg="#155DFC",
            padx=30,
            pady=15
        )
        code_label.pack()

        # 提示
        hint_label = tk.Label(
            root,
            text="配对码有效期5分钟",
            font=("微软雅黑", 10),
            bg="#155DFC",
            fg="white"
        )
        hint_label.pack(pady=5)

        # 关闭按钮
        close_btn = tk.Button(
            root,
            text="关闭窗口 (配对后自动关闭)",
            font=("微软雅黑", 10),
            command=root.destroy,
            bg="#4a90e2",
            fg="white",
            relief="flat",
            padx=20,
            pady=5
        )
        close_btn.pack(pady=10)

    if main_window:
        main_window.after(0, create_window)


def close_screensaver():
    """检测并关闭屏幕保护程序"""
    if sys.platform != 'win32':
        return False

    closed_count = 0
    screensaver_processes = []

    # 常见屏幕保护程序进程名
    screensaver_names = [
        'phonescreensaver',      # PhoneScreenSaver 第三方屏保软件
        'photoscreensaver.scr',  # 照片屏幕保护
        'photos.scr',
        'ribbons.scr',           # Ribbons 屏幕保护
        'mystify.scr',           # Mystify 屏幕保护
        'bubbles.scr',           # 气泡屏幕保护
        'sstext3d.scr',          # 3D 文字屏幕保护
        'scrnsave.scr',          # 通用屏幕保护
        'logon.scr',             # 登录屏幕保护
        'photoviewer.scr',
    ]

    try:
        # 方法1：查找并关闭屏幕保护进程
        for proc in psutil.process_iter(['pid', 'name', 'exe']):
            try:
                proc_name = proc.info.get('name', '').lower()
                proc_exe = proc.info.get('exe', '') or ''

                # 检查是否是屏幕保护程序（.scr 文件）
                is_screensaver = (
                    proc_name.endswith('.scr') or
                    '.scr' in proc_exe.lower() or
                    any(ss in proc_name for ss in screensaver_names)
                )

                if is_screensaver:
                    screensaver_processes.append((proc.info['pid'], proc_name))
                    proc.terminate()
                    try:
                        proc.wait(timeout=2)
                        add_log(f"   ✅ 关闭屏幕保护: {proc_name} (PID: {proc.info['pid']})")
                        closed_count += 1
                    except psutil.TimeoutExpired:
                        proc.kill()
                        add_log(f"   ✅ 强制关闭屏幕保护: {proc_name} (PID: {proc.info['pid']})")
                        closed_count += 1

            except (psutil.NoSuchProcess, psutil.AccessDenied):
                pass

        # 方法2：使用 Windows API 发送关闭屏幕保护消息
        try:
            import ctypes
            user32 = ctypes.windll.user32

            # 发送鼠标移动消息来关闭屏幕保护
            SC_SCREENSAVE = 0xF140
            WM_SYSCOMMAND = 0x0112
            HWND_BROADCAST = 0xFFFF

            # 模拟鼠标移动（最可靠的方法）
            user32.mouse_event(0x0001, 1, 0, 0, 0)  # 移动鼠标1像素
            user32.mouse_event(0x0001, -1, 0, 0, 0)  # 移回

            # 发送键盘事件
            user32.keybd_event(0, 0, 0, 0)  # 按下
            user32.keybd_event(0, 0, 2, 0)  # 释放

            add_log(f"   ✅ 已发送唤醒信号")

        except Exception as e:
            add_log(f"   ⚠️  发送唤醒信号失败: {e}")

        if closed_count > 0:
            add_log(f"   📺 关闭了 {closed_count} 个屏幕保护进程")
            # 等待屏幕保护完全关闭
            import time
            time.sleep(0.5)
            return True

    except Exception as e:
        add_log(f"   ⚠️  检测屏幕保护失败: {e}")

    return closed_count > 0


def start_keep_awake():
    """启动保持唤醒线程，防止屏幕保护启动"""
    global keep_awake_thread, keep_awake_running

    if sys.platform != 'win32':
        return

    if keep_awake_running:
        return  # 已经在运行

    keep_awake_running = True

    def keep_awake_loop():
        """持续阻止屏幕保护"""
        import ctypes

        # Windows API 常量
        ES_CONTINUOUS = 0x80000000
        ES_SYSTEM_REQUIRED = 0x00000001
        ES_DISPLAY_REQUIRED = 0x00000002

        kernel32 = ctypes.windll.kernel32

        add_log("   🔒 启动屏幕保护阻止...")

        while keep_awake_running:
            try:
                # 使用 SetThreadExecutionState 阻止屏幕保护和休眠
                kernel32.SetThreadExecutionState(
                    ES_CONTINUOUS | ES_SYSTEM_REQUIRED | ES_DISPLAY_REQUIRED
                )
            except Exception as e:
                pass  # 静默失败

            # 每30秒刷新一次
            for _ in range(30):
                if not keep_awake_running:
                    break
                time.sleep(1)

        # 恢复正常状态
        try:
            kernel32.SetThreadExecutionState(ES_CONTINUOUS)
            add_log("   🔓 已恢复屏幕保护设置")
        except:
            pass

    keep_awake_thread = Thread(target=keep_awake_loop, daemon=True)
    keep_awake_thread.start()


def stop_keep_awake():
    """停止保持唤醒"""
    global keep_awake_running

    if keep_awake_running:
        keep_awake_running = False
        add_log("   🔓 停止屏幕保护阻止")


def show_gallery(url):
    """全屏显示画廊"""
    global browser_process, browser_start_time, main_window

    add_log("=" * 60)
    add_log(f"📺 收到显示画廊指令")
    add_log(f"   URL: {url}")
    add_log("=" * 60)

    # 检测并关闭屏幕保护程序
    add_log("   检查屏幕保护程序...")
    if close_screensaver():
        add_log("   ✅ 屏幕保护已关闭")
    else:
        add_log("   ℹ️  未检测到运行中的屏幕保护")

    # 启动保持唤醒，防止屏幕保护再次启动
    start_keep_awake()

    # 生成唯一浏览器标识（使用设备ID后4位）
    browser_id = f"jinshu-gallery-{device_id[-4:]}" if device_id else "jinshu-gallery-default"
    add_log(f"   浏览器标识: {browser_id}")

    # 先检查是否已有画廊浏览器在运行（使用 browser-profile 目录识别）
    existing_browser = None
    try:
        add_log("   检查现有画廊浏览器...")
        for proc in psutil.process_iter(['pid', 'name', 'cmdline']):
            try:
                cmdline = proc.info.get('cmdline', [])
                if cmdline and isinstance(cmdline, list):
                    cmdline_str = ' '.join(str(c) for c in cmdline)
                    # 通过 browser-profile 目录识别画廊浏览器
                    if 'browser-profile' in cmdline_str:
                        existing_browser = proc
                        add_log(f"   ✅ 找到现有浏览器 (PID: {proc.pid})")
                        break
            except (psutil.NoSuchProcess, psutil.AccessDenied):
                pass
    except Exception as e:
        add_log(f"   ⚠️  检查现有浏览器失败: {e}")

    # 如果找到现有浏览器，先关闭所有标签页和窗口
    if existing_browser:
        add_log("   检测到现有浏览器，准备关闭并重启...")
        try:
            # 关闭所有使用该配置文件的浏览器进程
            browser_names = ['msedge.exe', 'chrome.exe', 'firefox.exe']
            for proc in psutil.process_iter(['pid', 'name', 'cmdline']):
                try:
                    proc_info = proc.info
                    name = proc_info.get('name', '').lower()
                    if any(browser.lower() in name for browser in browser_names):
                        cmdline = proc_info.get('cmdline', [])
                        if cmdline and isinstance(cmdline, list):
                            cmdline_str = ' '.join(str(c) for c in cmdline)
                            if 'browser-profile' in cmdline_str:
                                proc.terminate()
                                add_log(f"   ✅ 关闭浏览器进程 (PID: {proc.pid})")
                except (psutil.NoSuchProcess, psutil.AccessDenied):
                    pass

            # 等待浏览器完全关闭
            time.sleep(0.5)
            add_log("   ✅ 现有浏览器已完全关闭")

        except Exception as e:
            add_log(f"   ⚠️  关闭现有浏览器失败: {e}")

    # 查找浏览器路径
    browser_path = find_browser()

    if not browser_path:
        add_log("❌ 未找到可用的浏览器")
        add_log("   请安装 Microsoft Edge、Chrome 或 Firefox")
        return

    add_log(f"✅ 找到浏览器: {browser_path}")

    # 启动���览器（全屏kiosk模式，带唯一标识）
    try:
        add_log("🚀 启动浏览器...")

        # 构建浏览器参数 - 使用更稳定的参数组合
        browser_args = [
            browser_path,
            "--start-fullscreen",  # 改用 --start-fullscreen 代替 --kiosk（更稳定）
            f"--user-data-dir={APPDATA_DIR / 'browser-profile'}",  # 独立配置目录
            "--disable-infobars",  # 禁用信息栏
            "--disable-session-crashed-bubble",  # 禁用崩溃提示
            "--disable-restore-session-state",  # 禁用会话恢复
            "--disable-features=TranslateUI",  # 禁用翻译提示
            "--no-first-run",  # 跳过首次运行
            "--no-default-browser-check",  # 跳过默认浏览器检查
            "--hide-crash-restore-bubble",  # 隐藏崩溃恢复气泡
            "--disable-background-networking",  # 禁用后台网络
            "--disable-sync",  # 禁用同步
            "--no-service-autorun",  # 禁用服务自动运行
            url
        ]

        add_log(f"   启动参数: --start-fullscreen --user-data-dir=... --disable-infobars...")

        browser_process = subprocess.Popen(
            browser_args,
            creationflags=subprocess.CREATE_NO_WINDOW if sys.platform == 'win32' else 0
        )

        # 记录启动时间
        browser_start_time = time.time()

        add_log(f"✅ 浏览器已启动 (PID: {browser_process.pid})")
        add_log(f"   启动时间: {time.strftime('%H:%M:%S', time.localtime(browser_start_time))}")
        add_log(f"   浏览器标识目录: browser-profile")
        add_log(f"   访问URL: {url}")

        # 方案1: 最小化 Agent 窗口，让浏览器自然成为前台
        if main_window:
            try:
                def minimize_after_delay():
                    time.sleep(1)  # 等待1秒
                    try:
                        main_window.iconify()  # 最小化
                        add_log(f"   ✅ Agent窗口已最小化")
                    except Exception as e:
                        add_log(f"   ⚠️  最小化失败: {e}")

                Thread(target=minimize_after_delay, daemon=True).start()
                add_log(f"   ⏳ Agent窗口将在1秒后最小化")
            except Exception as e:
                add_log(f"   ⚠️  启动最小化线程失败: {e}")
        else:
            add_log(f"   ⚠️  main_window 为 None，无法最小化")

        # 方案2: 使用 AllowSetForegroundWindow 允许浏览器抢占前台
        if sys.platform == 'win32':
            try:
                import ctypes
                user32 = ctypes.windll.user32

                # 允许浏览器进程设置前台窗口
                user32.AllowSetForegroundWindow(browser_process.pid)
                add_log(f"   ✅ 已允许浏览器进程抢占前台")
            except Exception as e:
                add_log(f"   ⚠️  设置前台权限失败: {e}")

            # 方案3: 多次尝试查找并激活浏览器窗口（后台线程，不阻塞）
            def try_bring_to_front():
                """尝试将浏览器窗口置顶"""
                try:
                    import ctypes
                    user32 = ctypes.windll.user32

                    # Windows 常量
                    SW_RESTORE = 9
                    HWND_TOPMOST = -1
                    HWND_NOTOPMOST = -2
                    SWP_NOMOVE = 0x0002
                    SWP_NOSIZE = 0x0001
                    SWP_SHOWWINDOW = 0x0040
                    VK_MENU = 0x12
                    KEYEVENTF_KEYUP = 0x0002

                    def find_and_activate_window(pid):
                        """查找并激活窗口"""
                        hwnds = []

                        def callback(hwnd, _):
                            if user32.IsWindowVisible(hwnd):
                                window_pid = ctypes.c_ulong()
                                user32.GetWindowThreadProcessId(hwnd, ctypes.byref(window_pid))
                                if window_pid.value == pid:
                                    # 获取窗口标题用于调试
                                    length = user32.GetWindowTextLengthW(hwnd)
                                    buff = ctypes.create_unicode_buffer(length + 1)
                                    user32.GetWindowTextW(hwnd, buff, length + 1)
                                    hwnds.append((hwnd, buff.value))
                            return True

                        WNDENUMPROC = ctypes.WINFUNCTYPE(ctypes.c_bool, ctypes.POINTER(ctypes.c_int), ctypes.POINTER(ctypes.c_int))
                        user32.EnumWindows(WNDENUMPROC(callback), 0)

                        if hwnds:
                            add_log(f"   📋 找到 {len(hwnds)} 个窗口属于进程 {pid}:")
                            for hwnd, title in hwnds:
                                add_log(f"      - HWND:{hwnd} 标题:\"{title}\"")

                        for hwnd, title in hwnds:
                            try:
                                # 激进的窗口置顶方案
                                user32.ShowWindow(hwnd, SW_RESTORE)
                                user32.SetWindowPos(hwnd, HWND_TOPMOST, 0, 0, 0, 0,
                                                  SWP_NOMOVE | SWP_NOSIZE | SWP_SHOWWINDOW)

                                # 模拟 Alt 键
                                keybd_event = ctypes.windll.user32.keybd_event
                                keybd_event(VK_MENU, 0, 0, 0)
                                time.sleep(0.05)
                                user32.SetForegroundWindow(hwnd)
                                user32.BringWindowToTop(hwnd)
                                keybd_event(VK_MENU, 0, KEYEVENTF_KEYUP, 0)

                                # 保持窗口在任务栏之上（不取消置顶）
                                time.sleep(0.1)

                                user32.SetFocus(hwnd)
                                return True
                            except:
                                continue
                        return False

                    # 多次尝试，每次间隔0.5秒
                    for attempt in range(10):  # 增加到10次尝试，共5秒
                        time.sleep(0.5)

                        # 先尝试主进程（如果还存在）
                        main_process_exists = False
                        try:
                            proc = psutil.Process(browser_process.pid)
                            if proc.is_running():
                                main_process_exists = True
                                if find_and_activate_window(browser_process.pid):
                                    add_log(f"   ✅ 已将浏览器窗口置顶 (主进程, 尝试 {attempt + 1}/10)")
                                    return True
                        except:
                            pass  # 主进程不存在是正常的，继续查找子进程

                        # 尝试查找使用画廊配置目录的浏览器进程（这些是子进程）
                        try:
                            browser_names = ['msedge.exe', 'chrome.exe', 'firefox.exe']
                            profile_path = str(APPDATA_DIR / 'browser-profile')

                            for proc in psutil.process_iter(['pid', 'name', 'cmdline']):
                                try:
                                    proc_info = proc.info
                                    name = proc_info.get('name', '').lower()

                                    if any(browser.lower() in name for browser in browser_names):
                                        cmdline = proc_info.get('cmdline', [])
                                        if cmdline and isinstance(cmdline, list):
                                            cmdline_str = ' '.join(str(c) for c in cmdline)

                                            # 检查是否使用画廊配置目录
                                            if 'browser-profile' in cmdline_str:
                                                pid = proc_info['pid']
                                                if attempt == 0:  # 只在第一次尝试时记录
                                                    add_log(f"   🔍 找到画廊浏览器进程 (PID: {pid})")

                                                if find_and_activate_window(pid):
                                                    add_log(f"   ✅ 已将浏览器窗口置顶 (子进程 PID:{pid}, 尝试 {attempt + 1}/10)")
                                                    return True
                                except (psutil.NoSuchProcess, psutil.AccessDenied):
                                    pass
                        except Exception as e:
                            if attempt == 0:  # 只在第一次尝试时记录
                                add_log(f"   ⚠️  扫描浏览器进程失败: {e}")

                    add_log(f"   ⚠️  未能找到浏览器窗口，已尝试10次")
                    return False

                except Exception as e:
                    add_log(f"   ⚠️  窗口置顶失败: {e}")
                    import traceback
                    add_log(f"   详细错误: {traceback.format_exc()}")
                    return False

            # 在后台线程执行，不阻塞主线程
            Thread(target=try_bring_to_front, daemon=True).start()

    except Exception as e:
        add_log(f"❌ 启动浏览器失败: {e}")
        import traceback
        add_log(f"   详细错误: {traceback.format_exc()}")


def close_gallery():
    """关闭画廊"""
    global browser_process, browser_start_time

    add_log("=" * 60)
    add_log("🚫 开始关闭画廊...")

    # 停止保持唤醒，恢复屏幕保护
    stop_keep_awake()

    closed_count = 0

    # 方案1: 关闭记录的浏览器进程
    if browser_process:
        try:
            pid = browser_process.pid
            add_log(f"   尝试关闭记录的浏览器进程 (PID: {pid})")

            # 检查进程是否还存在
            if browser_process.poll() is None:
                browser_process.terminate()
                try:
                    browser_process.wait(timeout=2)
                    add_log(f"   ✅ 浏览器已关闭 (PID: {pid})")
                    closed_count += 1
                except subprocess.TimeoutExpired:
                    browser_process.kill()
                    add_log(f"   ✅ 浏览器已强制关闭 (PID: {pid})")
                    closed_count += 1
            else:
                add_log(f"   进程已结束")
                closed_count += 1

        except Exception as e:
            add_log(f"   ⚠️  关闭失败: {e}")

        browser_process = None
        browser_start_time = None

    # 方案2: 扫描使用画廊配置目录的浏览器
    try:
        add_log("   扫描画廊浏览器进程...")
        browser_names = ['msedge.exe', 'chrome.exe', 'firefox.exe']
        profile_path = str(APPDATA_DIR / 'browser-profile')

        for proc in psutil.process_iter(['pid', 'name', 'cmdline']):
            try:
                proc_info = proc.info
                name = proc_info.get('name', '').lower()

                if any(browser.lower() in name for browser in browser_names):
                    cmdline = proc_info.get('cmdline', [])
                    if cmdline and isinstance(cmdline, list):
                        cmdline_str = ' '.join(str(c) for c in cmdline)

                        # 检查是否使用画廊配置目录
                        if 'browser-profile' in cmdline_str:
                            pid = proc_info['pid']
                            add_log(f"   ✅ 找到画廊浏览器 (PID: {pid})")

                            proc.terminate()
                            try:
                                proc.wait(timeout=2)
                                add_log(f"   ✅ 已关闭 (PID: {pid})")
                                closed_count += 1
                            except psutil.TimeoutExpired:
                                proc.kill()
                                add_log(f"   ✅ 已强制关闭 (PID: {pid})")
                                closed_count += 1

            except (psutil.NoSuchProcess, psutil.AccessDenied):
                pass

    except Exception as e:
        add_log(f"   ❌ 扫描进程失败: {e}")

    add_log("=" * 60)
    if closed_count > 0:
        add_log(f"✅ 成功关闭 {closed_count} 个画廊浏览器进程")
    else:
        add_log("ℹ️  没有找到需要关闭的画廊浏览器")
    add_log("=" * 60)


async def connect_server():
    """连接服务器并保持在线"""
    global ws_connection

    config = load_config()
    server_url = config.get("server_url", SERVER_URL)

    device_id = get_device_id()
    url = f"{server_url}/{device_id}"

    add_log("=" * 50)
    add_log("🚀 锦书接收端启动")
    add_log("=" * 50)
    add_log(f"📱 设备ID: {device_id[:8]}...{device_id[-8:]}")
    add_log(f"   完整ID: {device_id}")
    add_log(f"🌐 服务器: {server_url}")
    add_log("=" * 50)

    while True:
        try:
            add_log("🔌 正在连接服务器...")
            update_status("正在连接...", "orange")

            async with websockets.connect(url, ping_interval=20, ping_timeout=10) as ws:
                ws_connection = ws
                add_log("✅ 已连接到服务器")
                update_status("● 在线", "green")

                # 接收消息循环
                while True:
                    try:
                        message = await ws.recv()
                        data = json.loads(message)

                        add_log("=" * 60)
                        add_log("📨 收到服务器消息")
                        add_log(f"   原始消息: {message}")
                        add_log(f"   解析数据: {data}")
                        add_log("=" * 60)

                        cmd = data.get("cmd")

                        if cmd == "SHOW_PAIR_CODE":
                            # 显示配对码
                            pair_code = data.get("code")
                            add_log(f"📱 配对码: {pair_code}")
                            update_pair_code(pair_code)  # 更新状态栏显示
                            show_pairing_window(pair_code)

                        elif cmd == "PAIRED":
                            # 已配对设备
                            users = data.get("users", "未知用户")
                            add_log(f"✅ 设备已绑定用户: {users}")
                            update_pair_code(f"✓ {users}")  # 显示绑定的用户

                        elif cmd == "SHOW":
                            # 显示画廊
                            gallery_url = data.get("url")
                            file_count = data.get("count", 0)
                            add_log(f"🎬 显示画廊命令")
                            add_log(f"   URL: {gallery_url}")
                            add_log(f"   文件数量: {file_count}")
                            show_gallery(gallery_url)

                        elif cmd == "CLOSE":
                            # 关闭画廊（在主线程中执行）
                            add_log("🚫 收到关闭画廊命令")
                            if main_window:
                                main_window.after(0, close_gallery)
                            else:
                                close_gallery()

                        else:
                            add_log(f"⚠️  未知命令: {cmd}")

                    except websockets.exceptions.ConnectionClosed:
                        add_log("❌ 连接已断开")
                        update_status("● 离线", "red")
                        ws_connection = None
                        break
                    except Exception as e:
                        add_log(f"❌ 处理消息失败: {e}")
                        add_log(f"   消息内容: {message if 'message' in locals() else 'N/A'}")

        except Exception as e:
            add_log(f"❌ 连接失败: {e}")
            update_status("● 离线", "red")
            ws_connection = None
            add_log("⏳ 5秒后重试...")
            await asyncio.sleep(5)


def start_websocket():
    """在新线程中启动WebSocket连接"""
    loop = asyncio.new_event_loop()
    asyncio.set_event_loop(loop)
    loop.run_until_complete(connect_server())


def create_main_window():
    """创建主窗口"""
    global main_window, status_label, pair_code_label, log_text

    root = tk.Tk()
    main_window = root

    root.title("锦书 - 照片投屏接收端")
    root.geometry("600x500")
    root.configure(bg="#f5f5f5")

    # 居中显示
    screen_width = root.winfo_screenwidth()
    screen_height = root.winfo_screenheight()
    x = (screen_width - 600) // 2
    y = (screen_height - 500) // 2
    root.geometry(f"600x500+{x}+{y}")

    # 顶部标题区域
    header_frame = tk.Frame(root, bg="#155DFC", height=100)
    header_frame.pack(fill=tk.X)
    header_frame.pack_propagate(False)

    title_label = tk.Label(
        header_frame,
        text="锦书",
        font=("微软雅黑", 24, "bold"),
        bg="#155DFC",
        fg="white"
    )
    title_label.pack(pady=(15, 5))

    subtitle_label = tk.Label(
        header_frame,
        text="让远方的爱，即刻送达",
        font=("微软雅黑", 11),
        bg="#155DFC",
        fg="white"
    )
    subtitle_label.pack(pady=(0, 15))

    # 状态区域
    status_frame = tk.Frame(root, bg="white", height=60)
    status_frame.pack(fill=tk.X, padx=20, pady=(20, 10))
    status_frame.pack_propagate(False)

    # 左侧：连接状态
    left_frame = tk.Frame(status_frame, bg="white")
    left_frame.pack(side=tk.LEFT, padx=20, pady=15)

    tk.Label(
        left_frame,
        text="连接状态：",
        font=("微软雅黑", 12),
        bg="white"
    ).pack(side=tk.LEFT)

    status_label = tk.Label(
        left_frame,
        text="● 离线",
        font=("微软雅黑", 12, "bold"),
        bg="white",
        fg="red"
    )
    status_label.pack(side=tk.LEFT)

    # 右侧：配对码
    right_frame = tk.Frame(status_frame, bg="white")
    right_frame.pack(side=tk.RIGHT, padx=20, pady=15)

    tk.Label(
        right_frame,
        text="配对码：",
        font=("微软雅黑", 12),
        bg="white"
    ).pack(side=tk.LEFT)

    pair_code_label = tk.Label(
        right_frame,
        text="等待获取...",
        font=("Arial", 16, "bold"),
        bg="white",
        fg="#155DFC"
    )
    pair_code_label.pack(side=tk.LEFT)

    # 设备ID区域
    info_frame = tk.Frame(root, bg="white")
    info_frame.pack(fill=tk.X, padx=20, pady=(0, 10))

    device_id = get_device_id()
    tk.Label(
        info_frame,
        text=f"设备ID: {device_id[:8]}...{device_id[-8:]}",
        font=("Consolas", 10),
        bg="white",
        fg="#666"
    ).pack(pady=10)

    # 日志区域
    log_frame = tk.Frame(root, bg="white")
    log_frame.pack(fill=tk.BOTH, expand=True, padx=20, pady=(0, 20))

    tk.Label(
        log_frame,
        text="运行日志",
        font=("微软雅黑", 11, "bold"),
        bg="white"
    ).pack(anchor=tk.W, padx=10, pady=(10, 5))

    # 滚动条
    scrollbar = tk.Scrollbar(log_frame)
    scrollbar.pack(side=tk.RIGHT, fill=tk.Y)

    log_text = tk.Text(
        log_frame,
        height=15,
        font=("Consolas", 9),
        bg="#f9f9f9",
        fg="#333",
        yscrollcommand=scrollbar.set,
        relief=tk.FLAT
    )
    log_text.pack(fill=tk.BOTH, expand=True, padx=10, pady=(0, 10))
    scrollbar.config(command=log_text.yview)

    # 窗口关闭事件（隐藏到系统托盘而不是退出）
    def on_window_close():
        if HAS_TRAY:
            root.withdraw()  # 完全隐藏窗口，只保留托盘图标
            add_log("ℹ️  程序已最小化到系统托盘，双击托盘图标或右键'显示窗口'可恢复")
        else:
            root.iconify()  # 如果没有托盘支持，则最小化到任务栏
            add_log("ℹ️  程序已最小化到任务栏，点击任务栏图标可还原窗口")

    # 底部按钮
    button_frame = tk.Frame(root, bg="#f5f5f5")
    button_frame.pack(fill=tk.X, padx=20, pady=(0, 20))

    minimize_btn = tk.Button(
        button_frame,
        text="隐藏到托盘" if HAS_TRAY else "最小化",
        font=("微软雅黑", 10),
        command=on_window_close,  # 使用和关闭按钮相同的行为
        bg="#4a90e2",
        fg="white",
        relief="flat",
        padx=20,
        pady=8,
        cursor="hand2"
    )
    minimize_btn.pack(side=tk.LEFT, padx=(0, 10))

    close_gallery_btn = tk.Button(
        button_frame,
        text="🚫 关闭画廊",
        font=("微软雅黑", 10),
        command=lambda: close_gallery(),
        bg="#f97316",
        fg="white",
        relief="flat",
        padx=20,
        pady=8,
        cursor="hand2"
    )
    close_gallery_btn.pack(side=tk.LEFT, padx=(0, 10))

    exit_btn = tk.Button(
        button_frame,
        text="退出程序",
        font=("微软雅黑", 10),
        command=lambda: on_exit(root),
        bg="#ef4444",
        fg="white",
        relief="flat",
        padx=20,
        pady=8,
        cursor="hand2"
    )
    exit_btn.pack(side=tk.RIGHT)

    root.protocol("WM_DELETE_WINDOW", on_window_close)

    # 启动时隐藏窗口，仅显示系统托盘
    root.withdraw()

    return root


def on_exit(root):
    """退出程序"""
    add_log("👋 程序正在退出...")
    close_gallery()

    # 停止托盘图标
    if tray_icon:
        tray_icon.stop()

    # 释放单实例锁
    release_lock()

    root.destroy()
    sys.exit(0)


def main():
    """主函数"""
    # 检查是否已有实例运行
    if not check_single_instance():
        print("⚠️  程序已在运行中！")
        print(f"锁文件位置: {LOCK_FILE}")
        import tkinter.messagebox as messagebox
        try:
            root = tk.Tk()
            root.withdraw()
            messagebox.showwarning(
                "锦书 - 警告",
                "程序已在运行中！\n请检查系统托盘或任务管理器。"
            )
            root.destroy()
        except:
            pass
        sys.exit(1)

    try:
        # 创建主窗口
        root = create_main_window()

        # 启动系统托盘图标
        start_tray_icon()

        # 在后台线程启动WebSocket连接
        ws_thread = Thread(target=start_websocket, daemon=True)
        ws_thread.start()

        # 启动GUI主循环
        root.mainloop()

    except KeyboardInterrupt:
        print("\n👋 程序已退出")
        close_gallery()
        release_lock()

    except Exception as e:
        print(f"❌ 程序错误: {e}")
        import traceback
        traceback.print_exc()
        release_lock()

    finally:
        # 确保释放锁文件
        release_lock()


if __name__ == "__main__":
    main()

# 锦书 (Jinshu) v1.1.0 📺

> **让远方的爱，即刻送达 ❤️**
>
> 极简跨空间照片/视频投屏系统 —— 晚辈手机发照片视频，长辈电视大屏自动全屏循环播放，老人端零操作。

[![FastAPI](https://img.shields.io/badge/FastAPI-0.115%2B-009688?style=flat-square&logo=fastapi)](https://fastapi.tiangolo.com/)
[![Tortoise-ORM](https://img.shields.io/badge/Tortoise--ORM-0.25%2B-blue?style=flat-square)](https://tortoise.github.io/)
[![Python](https://img.shields.io/badge/Python-3.10%2B-3776AB?style=flat-square&logo=python&logoColor=white)](https://www.python.org/)
[![License](https://img.shields.io/badge/license-MIT-green?style=flat-square)](LICENSE)

---

## 💖 故事背景与设计初衷

在异地生活的年轻人们，常常渴望与留守家乡的父母和长辈随时分享日常生活的点点滴滴——孩子的成长瞬间、周末的旅行照片、温馨的生活视频。

然而，传统的智能设备分享方式面临着两个严重的阻碍：
1. **长辈的技术门槛**：居住在远方、不与子女同住的长辈往往不擅长操作复杂的智能设备或电脑软件，哪怕极其简单的交互（如点击接收、查找文件）也是无形的阻碍。
2. **小屏幕的局限性**：手机屏幕过小且体验零碎，视力退化的老人们观看十分吃力，难以共享大屏展示的“家庭相册仪式感”。

**锦书 (Jinshu)** 的诞生，正是为了彻底解决这一痛点。
项目采用 **“电视连接电脑（如微型主机）进行画面输出，远方晚辈使用手机远程投送”** 的贴心设计。在老人老家，只需在连接电视的电脑上让锦书接收端静默后台运行：
* 👴 **老人端零操作**：老人家完全不需要掌握任何电脑或遥控器操作。只要孩子们发送了新鲜的生活素材，系统就会**全自动唤醒屏幕、关闭屏幕保护程序、置顶并全屏播放优雅的幻灯片画廊**。
* 👩‍👧‍👦 **子女端极简发送**：晚辈在自己手机上只需打开网页直接选图或视频并点击发送，爱意和温暖跨越千里瞬间直达电视大屏。

---

## ✨ 核心特性

* 📱 **极简网页发送**：支持所有主流手机（iOS/Android/鸿蒙），无需下载 App，添加网页到桌面即可如原生 App 一般使用。
* 📺 **老人端完全被动**：全自动唤醒屏幕、静默杀灭屏幕保护程序、启动并全屏置顶浏览器画廊，老人全程无感接收。
* 📸 **智能图片压缩优化**：大图在服务端自动经过自适应 2K 分辨率算法处理，体积瞬间压缩 90% 并保持高保真，加载提速 10-20 倍。
* ⚡ **iPhone HEIC 无缝转换**：原生支持 iPhone 的 HEIC/HEIF 图像格式，在服务端自动无损转成 JPG 格式。
* 🎬 **混合媒体播放**：支持照片与视频混合轮播（照片停留 10 秒，视频静音播放完毕后自动切换下一张）。
* 🔗 **智能 4 位数配对码**：遵循电视端主流配对逻辑，5 分钟时效，绑定后即时清除并加密记录，一台设备支持全家人共同绑定。
* 🔒 **安全与单实例锁**：全程 HTTPS/WSS 加密，设备连接采用单实例锁，防止后台重复运行。
* 🐳 **现代技术架构**：云端采用 FastAPI + Tortoise-ORM 异步高并发架构，轻量快速；客户端采用轻量 GUI + 托盘双模运行。

---

## 📊 系统架构

```
┌─────────────┐         ┌──────────────┐         ┌─────────────┐
│  手机端网页  │  HTTPS  │  云服务端     │   WSS   │  Windows PC  │
│  (子女发送)  │ ───────>│  (FastAPI)   │<─────── │  (老家电视)  │
│             │         │              │         │             │
│ - 账号认证   │         │ - 终端配对管理│         │ - 托盘静默   │
│ - 选择设备   │         │ - 大图超清压缩│         │ - 唤醒防休眠 │
│ - 极简投送   │         │ - 格式自适应  │         │ - 杀灭屏保   │
│ - 进度显示   │         │ - 消息实时分发│         │ - 全屏画廊   │
└─────────────┘         └──────────────┘         └─────────────┘
                                │
                                │ SQLite
                                ▼
                        ┌──────────────┐
                        │   数据库      │
                        │ - 账号/设备/ │
                        │   绑定/会话/ │
                        │   历史记录表  │
                        └──────────────┘
```

---

## 🚀 极简快速开始

项目分为 **`server` (云服务器端)** 和 **`agent` (Windows 接收客户端)** 两部分。

### 1. 服务端一键部署
云服务器推荐使用 **Ubuntu 20.04+**。

1. **获取代码并进入目录**：
   ```bash
   git clone https://github.com/yourusername/jinshu.git
   cd jinshu/server
   ```
2. **运行部署脚本**（自动安装依赖、创建虚拟环境、配置系统服务与 Nginx）：
   ```bash
   chmod +x deploy.sh
   sudo ./deploy.sh
   ```
3. **配置 `.env` 并启动**：
   复制 `server/.env.example` 为 `server/.env`，填写您实际的 `BASE_URL` 和默认密码，然后启动服务：
   ```bash
   sudo systemctl start jinshu
   sudo systemctl enable jinshu
   ```
   > 📌 **高级域名、SSL证书配置指南**：请参考 [一站式部署指南 (DEPLOY_GUIDE.md)](file:///Users/dingweifeng/sandbox/jinshu/docs/DEPLOY_GUIDE.md)

### 2. 客户端运行与配置
老家电视连接的 Windows 10/11 电脑上：

1. **运行程序**：直接运行打包好的 `锦书接收端.exe`，或者从源码运行：
   ```bash
   cd agent
   pip install -r requirements.txt
   python agent.py
   ```
2. **首次配置服务器地址**：
   客户端首次运行后会在 `%APPDATA%\Jinshu\config.json` 自动生成配置文件。使用文本编辑器打开，修改其中的 `"server_url"` 指向您的专属 WebSocket 域名：
   ```json
   {
       "server_url": "wss://jins.yourdomain.com/ws/device"
   }
   ```
3. **开机自启**（非常重要）：
   按 `Win + R` 键，输入 `shell:startup` 回车，把 `锦书接收端.exe` 的快捷方式拖入该目录中即可。
   > 📌 **PyInstaller 打包与防杀毒软件误报指南**：请参考 [一站式部署指南 (DEPLOY_GUIDE.md)](file:///Users/dingweifeng/sandbox/jinshu/docs/DEPLOY_GUIDE.md#第三部分windows-客户端打包与分发-agent)

### 3. 一分钟手机配对
1. 手机打开浏览器，访问 `https://jins.yourdomain.com`，输入默认账号密码登录。
2. 记住老家电脑屏幕上弹出的 **4 位数字配对码**。
3. 在手机端点击“绑定新设备”，输入配对码并命名为“老家电视”，确认绑定即完成配对！
   > 📌 **家庭日常使用与控制手册**：请参考 [家庭用户手册与常见问题答疑 (USER_GUIDE.md)](file:///Users/dingweifeng/sandbox/jinshu/docs/USER_GUIDE.md)

---

## 🗂️ 目录文件指南

项目结构非常清爽，核心文档存放如下：

```
jinshu/
├── server/                 # 服务端目录（放置在云服务器）
│   ├── main.py            # FastAPI 服务端主程序
│   ├── init_db.py         # 数据库初始化
│   ├── deploy.sh          # 云服务器一键配置脚本
│   └── nginx.conf         # Nginx 代理配置模板
│
├── agent/                 # 接收端目录（放置在老家电脑）
│   ├── agent.py           # GUI 与长连接后台逻辑
│   ├── agent.spec         # PyInstaller 打包描述文件
│   └── build.bat          # Windows 一键打包脚本
│
├── docs/                  # 📖 核心文档库
│   ├── DEPLOY_GUIDE.md    # 一站式部署与打包高级指南
│   └── USER_GUIDE.md      # 家庭使用说明书与 FAQ
│
└── README.md              # 本文档（项目大门）
```

---

## 📄 开源许可证

本项目基于 **MIT License** 开源。仅供个人学习和家庭陪伴使用，科技向善，让爱没有距离。

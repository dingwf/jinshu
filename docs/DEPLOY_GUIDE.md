# 锦书 (Jinshu) - 一站式部署与客户端打包指南 🚀

本文档提供了**锦书**项目从“服务端云部署”、“Nginx 证书配置”到“Windows 接收端打包”的完整流程，帮助您快速将爱意送达远方。

---

## 🛠️ 第一部分：云服务端部署 (FastAPI)

我们提供了一套高度自动化的部署脚本，适用于 **腾讯云/阿里云等 Linux 服务器（推荐 Ubuntu 20.04+ 或 CentOS 7+）**。

### 1. 准备工作

登录您的云服务器，创建部署目录：
```bash
# 1. 登录服务器
ssh root@your-server-ip

# 2. 创建并进入项目目录
mkdir -p /opt/jinshu
cd /opt/jinshu
```

### 2. 上传代码
将本地项目中的以下文件和文件夹上传到服务器的 `/opt/jinshu` 目录中：
* `server/main.py` (服务端主程序)
* `server/models.py` (数据模型)
* `server/init_db.py` (数据库初始化脚本)
* `server/pyproject.toml` / `requirements.txt` (依赖管理)
* `server/deploy.sh` (自动化部署脚本)
* `server/nginx.conf` (Nginx 配置模板)
* `server/static/` (静态网页目录，含手机端界面)
* `server/templates/` (Jinja2 网页模板，含全屏画廊)

### 3. 一键执行部署脚本
运行内置的自动化部署脚本，该脚本会自动帮您安装 Python3 虚拟环境、依赖包、创建系统服务并配置 Nginx：
```bash
chmod +x deploy.sh
sudo ./deploy.sh
```

### 4. 动态环境配置 (.env)

为了确保安全性，我们使用 `.env` 文件来动态加载您的专属配置：
在服务器的 `/opt/jinshu/server` 目录下复制并编辑配置文件：

```bash
# 复制模板
cp .env.example .env

# 编辑配置
nano .env
```

请根据您的实际环境进行修改：
```env
# 端口与运行绑定
HOST=0.0.0.0
PORT=8000

# 外部访问 URL (非常重要：用于生成手机配对网址和投送画廊链接)
BASE_URL=https://jins.yourdomain.com

# 默认管理员账号和密码（初次启动时系统会自动写入该密码）
DEFAULT_ADMIN_USER=admin
DEFAULT_ADMIN_PASSWORD=your_secure_password
```

### 5. 初始化数据库与启动服务
```bash
# 激活虚拟环境
source venv/bin/activate

# 初始化数据库结构与默认管理员
python init_db.py

# 启动 systemd 服务并设置开机自启
sudo systemctl restart jinshu
sudo systemctl enable jinshu

# 检查服务运行状态
sudo systemctl status jinshu
```

---

## 🌐 第二部分：Nginx 反向代理与 SSL 证书配置

由于接收端与手机端依赖安全的 WebSocket (wss) 和 HTTPS 协议，我们需要通过 Nginx 配置证书。

### 1. 自动应用配置
如果在部署时 `/opt/jinshu/server` 下存在 `nginx.conf`，`deploy.sh` 脚本已自动将其复制并软链接启用。
您可以手动检查 `/etc/nginx/sites-enabled/jinshu` 确保生效。

### 2. 申请 Let's Encrypt 免费 SSL 证书
使用 `certbot` 自动化为您的域名配置 HTTPS 服务：
```bash
# 请将 jins.yourdomain.com 替换为您的实际域名
sudo certbot --nginx -d jins.yourdomain.com
```
Certbot 会自动检测并修改 Nginx 配置中的 `ssl_certificate` 和 `ssl_certificate_key` 路径。

### 3. Nginx 配置核心要素审查
确保 Nginx 配置文件中以下选项已就绪以支持大视频上传和长连接：
```nginx
server {
    listen 80;
    listen 443 ssl;
    server_name jins.yourdomain.com;

    # 文件上传大小限制 (支持大视频传输)
    client_max_body_size 200M;
    client_body_timeout 300s;

    # WebSocket (WSS) 代理配置 - 设备端长连接
    location /ws/ {
        proxy_pass http://127.0.0.1:8000;
        proxy_http_version 1.1;
        proxy_set_header Upgrade $http_upgrade;
        proxy_set_header Connection "upgrade";
        proxy_set_header Host $host;
        proxy_set_header X-Real-IP $remote_addr;
        proxy_set_header X-Forwarded-For $proxy_add_x_forwarded_for;
        proxy_set_header X-Forwarded-Proto $scheme;

        # 7天免断长连接超时设置
        proxy_read_timeout 7d;
        proxy_send_timeout 7d;
    }
}
```

重新载入 Nginx 使其生效：
```bash
sudo nginx -t
sudo systemctl reload nginx
```

---

## 📦 第三部分：Windows 客户端打包与分发 (Agent)

Windows 接收端运行在老人老家的电脑上，当收到投屏指令时，会自动启动浏览器并全屏播放画廊。

### 1. 准备打包环境 (在 Windows 开发机上)

安装 Python 3.10+ 及打包所需的依赖库：
```batch
pip install pyinstaller pystray pillow websockets psutil
```

确保 `agent/` 目录中包含图标文件：
* `icon.png`：用于系统托盘（PNG 格式，绿色圆形）
* `icon.ico`：用于生成的可执行文件图标（ICO 格式）

> **小技巧**：若只有 PNG 图标，可通过 Python 快速生成 ICO：
> ```python
> from PIL import Image
> img = Image.open('icon.png')
> img.save('icon.ico', format='ICO', sizes=[(256, 256)])
> ```

### 2. 开始打包

在 `agent/` 目录下，我们推荐使用配置好的 spec 文件一键打包：
```batch
# 方式一: 使用 spec 文件 (推荐，自动打包资源文件)
pyinstaller agent.spec

# 方式二: 命令行手动打包
pyinstaller --name="锦书接收端" --onefile --noconsole --icon=icon.ico --add-data="icon.png;." --add-data="icon.ico;." agent.py
```

### 3. 安装与运行 (老家电脑配置)

1. 将 `agent/dist/锦书接收端.exe` 复制到老人老家的 Windows 电脑中。
2. 双击运行，程序将自动最小化运行在系统托盘中，并弹出 **4位数字配对码** 弹窗。
3. **设置开机自启**（非常重要，防止老人家断电重启后无法投送）：
   * 按下 `Win + R` 键，输入 `shell:startup` 回车，打开系统启动夹。
   * 为 `锦书接收端.exe` 创建一个快捷方式，并将该快捷方式**拖入**启动夹目录中即可。
4. **个性化服务器地址**：
   * 客户端首次运行后，会在 `%APPDATA%\Jinshu\config.json` 生成配置文件。
   * 如果连接的是您的专属域名，请修改该文件中的 `"server_url"`，例如：
     ```json
     {
         "server_url": "wss://jins.yourdomain.com/ws/device",
         "browser": "msedge",
         "fullscreen": true,
         "auto_close_timeout": 0
     }
     ```
   * 再次启动客户端即可无缝连接。

---

## 🔍 第四部分：服务验证与运维

在完成服务端部署与客户端安装后，按照以下步骤进行完整流程闭环测试：

1. **基本验证**：手机访问 `https://jins.yourdomain.com`，使用设置好的管理员账号登录。
2. **设备配对**：将 Windows 客户端显示的 4 位数字配对码输入手机网页，命名为例如“爷爷家客厅电视”，确认绑定成功。
3. **投屏测试**：手机上传一张照片或小视频，点击“发送至电视”，观察老家电视端是否在 2-5 秒内自动全屏弹出并播放。
4. **日志排查**：
   * 服务端日志：`/opt/jinshu/server/data/jinshu.log`
   * 客户端日志：双击系统右下角托盘图标即可打开日志主面板查看。

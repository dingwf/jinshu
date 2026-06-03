#!/bin/bash
# 锦书 - 服务端部署脚本 (腾讯云 Ubuntu)

echo "======================================"
echo "🚀 锦书服务端部署脚本"
echo "======================================"

# 检查是否为root用户
if [ "$EUID" -ne 0 ]; then
    echo "⚠️  请使用 sudo 运行此脚本"
    exit 1
fi

# 更新系统
echo "📦 更新系统包..."
apt update && apt upgrade -y

# 安装Python3和pip
echo "🐍 安装 Python3..."
apt install -y python3 python3-pip python3-venv

# 安装Nginx
echo "🌐 安装 Nginx..."
apt install -y nginx

# 安装Certbot (SSL证书)
echo "🔒 安装 Certbot..."
apt install -y certbot python3-certbot-nginx

# 创建项目目录
echo "📁 创建项目目录..."
mkdir -p /opt/jinshu
cd /opt/jinshu

# 创建虚拟环境
echo "🔧 创建 Python 虚拟环境..."
python3 -m venv venv
source venv/bin/activate

# 安装依赖
echo "📚 安装 Python 依赖..."
cat > requirements.txt << EOF
fastapi==0.109.0
uvicorn[standard]==0.27.0
websockets==12.0
python-multipart==0.0.6
EOF

pip install -r requirements.txt

# 创建目录结构
mkdir -p data uploads static

# 配置 Systemd 服务
echo "⚙️  配置系统服务..."
cat > /etc/systemd/system/jinshu.service << EOF
[Unit]
Description=Jinshu Photo Casting Service
After=network.target

[Service]
Type=simple
User=root
WorkingDirectory=/opt/jinshu
Environment="PATH=/opt/jinshu/venv/bin"
ExecStart=/opt/jinshu/venv/bin/uvicorn main:app --host 0.0.0.0 --port 8000
Restart=always
RestartSec=10

[Install]
WantedBy=multi-user.target
EOF

# 配置 Nginx
echo "🌐 配置 Nginx..."
if [ -f "nginx.conf" ]; then
    # 使用项目中的 nginx.conf
    cp nginx.conf /etc/nginx/sites-available/jinshu
    echo "✅ 已使用项目 nginx.conf"
else
    # 如果没有 nginx.conf，使用默认配置
    cat > /etc/nginx/sites-available/jinshu << 'EOF'
server {
    listen 80;
    server_name jins.yourdomain.com;

    client_max_body_size 20M;

    # 静态文件
    location /static/ {
        alias /opt/jinshu/static/;
        expires 1h;
    }

    location /uploads/ {
        alias /opt/jinshu/uploads/;
        expires 1h;
    }

    # WebSocket 连接
    location /ws/ {
        proxy_pass http://127.0.0.1:8000;
        proxy_http_version 1.1;
        proxy_set_header Upgrade $http_upgrade;
        proxy_set_header Connection "upgrade";
        proxy_set_header Host $host;
        proxy_set_header X-Real-IP $remote_addr;
        proxy_set_header X-Forwarded-For $proxy_add_x_forwarded_for;
        proxy_read_timeout 86400;
    }

    # API 和其他请求
    location / {
        proxy_pass http://127.0.0.1:8000;
        proxy_set_header Host $host;
        proxy_set_header X-Real-IP $remote_addr;
        proxy_set_header X-Forwarded-For $proxy_add_x_forwarded_for;
        proxy_set_header X-Forwarded-Proto $scheme;
    }
}
EOF
    echo "⚠️  使用默认 HTTP 配置（建议手动配置 SSL）"
fi

# 启用站点
ln -sf /etc/nginx/sites-available/jinshu /etc/nginx/sites-enabled/
rm -f /etc/nginx/sites-enabled/default

# 测试 Nginx 配置
nginx -t

# 重启 Nginx
systemctl restart nginx
systemctl enable nginx

echo ""
echo "======================================"
echo "✅ 基础环境部署完成！"
echo "======================================"
echo ""
echo "📋 下一步操作："
echo ""
echo "1. 上传代码文件到 /opt/jinshu/"
echo "   - main.py (服务端主程序)"
echo "   - static/index.html (手机端页面)"
echo ""
echo "2. 申请 SSL 证书 (HTTPS)："
echo "   如果已有证书，请手动配置 /etc/nginx/sites-available/jinshu"
echo "   或使用项目中的 nginx.conf (已包含SSL配置)"
echo ""
echo "   如需新证书："
echo "   sudo certbot --nginx -d jins.yourdomain.com"
echo ""
echo "3. 启动服务："
echo "   sudo systemctl start jinshu"
echo "   sudo systemctl enable jinshu"
echo ""
echo "4. 查看服务状态："
echo "   sudo systemctl status jinshu"
echo ""
echo "5. 查看日志："
echo "   sudo journalctl -u jinshu -f"
echo ""
echo "======================================"

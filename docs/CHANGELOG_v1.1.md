# 锦书 v1.1 更新说明

## 🎉 新增功能

### 1. 视频支持
- ✅ 支持上传视频文件 (MP4, MOV, WebM等)
- ✅ 画廊页面自动播放视频
- ✅ 视频播放完毕后自动切换到下一个
- ✅ 混合照片和视频展示
- ✅ 手机端预览区分照片/视频标识

### 2. SQLite 数据库
- ✅ 使用 SQLite 替代 JSON 文件
- ✅ 数据库文件: `/opt/jinshu/data/jinshu.db`
- ✅ 支持迁移到 PostgreSQL/MySQL

### 3. 简单登录认证
- ✅ 发送端页面需要登录才能访问
- ✅ 默认账号: `admin`
- ✅ 默认密码: `admin123`
- ✅ 登录状态7天有效

### 4. 配对码优化
- ✅ 配对码从6位改为4位数字
- ✅ 更易记忆和输入

---

## 📋 使用说明

### 视频功能

**手机端上传**:
1. 打开网页 https://jins.yourdomain.com
2. 登录 (admin/admin123)
3. 选择设备
4. 点击"选择照片或视频"
5. 可以混合选择照片和视频 (最多9个)
6. 点击"发送到电视"

**电视端展示**:
- 照片展示5秒自动切换
- 视频自动播放，播完后1秒切换
- 支持手动控制: 空格暂停/播放，左右键切换

### 登录功能

**首次使用**:
1. 访问 `https://jins.yourdomain.com`
2. 输入用户名: `admin`
3. 输入密码: `admin123`
4. 点击"登录"

**修改密码** (需要在服务器端执行):
```bash
cd /opt/jinshu
sqlite3 data/jinshu.db

-- 查看当前用户
SELECT * FROM users;

-- 修改密码 (需要 MD5 hash)
UPDATE users
SET password_hash = MD5('新密码')
WHERE username = 'admin';
```

### 数据库

**数据库位置**: `/opt/jinshu/data/jinshu.db`

**数据库结构**:
```sql
-- 用户表
CREATE TABLE users (
    id INTEGER PRIMARY KEY AUTOINCREMENT,
    username TEXT UNIQUE NOT NULL,
    password_hash TEXT NOT NULL,
    created_at TIMESTAMP DEFAULT CURRENT_TIMESTAMP
);

-- 设备表
CREATE TABLE devices (
    device_id TEXT PRIMARY KEY,
    name TEXT NOT NULL,
    pair_code TEXT,
    pair_expire REAL,
    created_at REAL
);

-- 绑定关系表
CREATE TABLE bindings (
    id INTEGER PRIMARY KEY AUTOINCREMENT,
    user_id TEXT NOT NULL,
    device_id TEXT NOT NULL,
    created_at REAL,
    UNIQUE(user_id, device_id)
);
```

**数据库操作**:
```bash
# 查看所有设备
sqlite3 /opt/jinshu/data/jinshu.db "SELECT * FROM devices;"

# 查看绑定关系
sqlite3 /opt/jinshu/data/jinshu.db "SELECT * FROM bindings;"

# 删除设备
sqlite3 /opt/jinshu/data/jinshu.db "DELETE FROM devices WHERE device_id='xxx';"

# 备份数据库
cp /opt/jinshu/data/jinshu.db /opt/jinshu/data/jinshu.db.backup
```

---

## 🔄 迁移到 PostgreSQL

如果将来需要迁移到 PostgreSQL：

```python
# 修改 main.py 中的数据库连接
# 将 sqlite3 替换为 psycopg2

import psycopg2

conn = psycopg2.connect(
    host="localhost",
    database="jinshu",
    user="jinshu_user",
    password="your_password"
)
```

---

## ⚙️ 配置选项

### 视频文件大小限制

默认单个文件最大 20MB，可以修改:

**Nginx 配置** (`/etc/nginx/sites-available/jinshu`):
```nginx
client_max_body_size 50M;  # 改为50MB
```

**FastAPI 配置** (main.py):
```python
# 暂时没有硬编码限制，由 Nginx 控制
```

### 视频支持格式

当前支持:
- MP4 (推荐)
- WebM
- MOV
- AVI
- MKV

如需添加其他格式，修改 `main.py`:
```python
is_video = ext in ['mp4', 'webm', 'mov', 'avi', 'mkv', 'flv']  # 添加 flv
```

---

## 🐛 已知限制

1. **视频大小**: 建议单个视频 < 20MB
   - 原因: 上传时间和流量消耗
   - 建议: 手机拍摄的短视频 (1-2分钟)

2. **视频格式兼容性**:
   - 浏览器支持: MP4 (H.264) 最佳
   - 不推荐: MKV, AVI (可能无法播放)

3. **并发上传**:
   - 同时上传多个大文件可能较慢
   - 建议: 分批上传

---

## 📊 性能数据

| 操作 | 时间 |
|------|------|
| 上传1张照片 (5MB) | ~2秒 |
| 上传1个视频 (10MB) | ~5秒 |
| 照片轮播切换 | 5秒/张 |
| 视频播放 | 自动检测时长 |

---

## 🔐 安全建议

1. **修改默认密码** (重要!)
   ```bash
   # 登录后立即修改
   cd /opt/jinshu
   python3 change_password.py  # 后续会提供此脚本
   ```

2. **视频内容审核**
   - 目前没有内容审核机制
   - 建议仅家庭内部使用

3. **存储清理**
   - 视频文件占用空间较大
   - 建议缩短自动清理时间(12小时)

---

## 📝 后续计划

- [ ] 视频压缩 (自动压缩大视频)
- [ ] 视频时长限制 (如限制30秒)
- [ ] 用户管理界面 (网页端修改密码)
- [ ] 多用户支持 (家庭成员各自账号)

---

**升级后请重启服务**:
```bash
systemctl restart jinshu
```

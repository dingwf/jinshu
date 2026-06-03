# 锦书 Windows 客户端

## 📥 快速开始

### 方式1: 下载可执行文件（推荐）

1. 下载 `JinshuAgent.exe`
2. 首次运行会在 `%APPDATA%\Jinshu\` 目录创建配置文件
3. **修改配置文件**：打开 `%APPDATA%\Jinshu\config.json`，修改 `server_url` 为你的服务器地址
4. 重启程序，会显示配对码窗口
5. 在手机浏览器打开你的服务器地址，输入配对码完成绑定

### 方式2: 从源码运行

```bash
# 安装依赖
pip install -r requirements.txt

# 运行程序
python agent.py
```

首次运行会提示配置服务器地址。

### 方式3: 自己打包 exe

```bash
# 方法1: 使用 build.bat
build.bat

# 方法2: 使用 PyInstaller spec 文件
pyinstaller agent.spec
```

**注意**：打包前请先修改 `agent.py` 中的 `SERVER_URL` 或在运行时通过配置文件修改。

## ⚙️ 配置说明

配置文件位置：`%APPDATA%\Jinshu\config.json`

完整路径示例：`C:\Users\你的用户名\AppData\Roaming\Jinshu\config.json`

### 配置项说明

```json
{
  "server_url": "wss://your-domain.com/ws/device",  // 必须修改为你的服务器地址
  "browser": "msedge",                              // 浏览器选择: msedge, chrome, firefox
  "fullscreen": true,                                // 全屏模式
  "auto_close_timeout": 0                            // 自动关闭时间（秒，0=不关闭）
}
```

### 修改服务器地址的3种方法

#### 方法1: 手动编辑配置文件（推荐）

1. 运行程序一次（会自动创建配置文件）
2. 打开 `%APPDATA%\Jinshu\config.json`
3. 修改 `server_url` 为你的服务器地址，例如：
   ```json
   "server_url": "wss://example.com/ws/device"
   ```
4. 保存后重启程序

#### 方法2: 打包前修改源码

编辑 `agent.py` 第49行：
```python
SERVER_URL = "wss://your-domain.com/ws/device"  # 改为你的域名
```

然后执行打包：
```bash
build.bat
```

#### 方法3: 使用示例配置文件

1. 复制 `config.json.example` 为 `config.json`
2. 修改其中的 `server_url`
3. 将 `config.json` 放到 `%APPDATA%\Jinshu\` 目录
4. 运行程序

## 🔧 功能说明

### v1.1.0 新特性 (2025-01-19)

#### 1. 照片投屏体验优化 🆕
- **EXIF方向自动处理**: iPhone等设备拍摄的照片自动纠正方向
- **智能图片优化**: 限制最大分辨率2K，自适应质量压缩（1-2MB）
- **随机幻灯片播放**: 每轮循环自动随机打乱照片顺序，避免重复感
- **永久进度显示**: 进度条（右下角）始终可见，方便查看播放进度

#### 2. 浏览器窗口自动置顶 🆕
- **智能进程识别**: 自动找到画廊浏览器子进程
- **多重置顶策略**: Agent窗口最小化 + AllowSetForegroundWindow + 窗口激活
- **稳定性优化**: 使用 `--start-fullscreen` 替代 `--kiosk`，解决Edge崩溃问题
- **会话恢复禁用**: 自动隐藏"意外关闭"对话框

#### 3. Web界面优化 🆕
- **离线设备选择修复**: 离线设备不计入已选择数量，边框显示为灰色
- **选择计数器改进**: 内联显示已选设备数量，节省空间
- **SVG图标**: 删除按钮使用矢量图标，跨浏览器兼容性更好
- **上传区域优化**: 减小高度，界面更紧凑

#### 4. 已有功能
- **配置文件支持**: 自动创建默认配置，无需重新打包即可更换服务器
- **唯一浏览器标识**: 精准识别画廊浏览器，不会误关其他窗口
- **稳定设备ID**: 优先使用硬件ID，多重备用机制
- **单实例保护**: 防止多个Agent同时运行
- **图形界面**: 蓝色渐变主题，实时状态显示，系统托盘支持

### 核心功能

- ✅ 自动连接服务器（WSS 安全连接）
- ✅ 配对码显示（首次使用）
- ✅ 全屏画廊展示（图片 + 视频）
- ✅ 多种浏览器支持（Edge/Chrome/Firefox）
- ✅ 配置文件支持（运行时可修改）
- ✅ 画廊精准控制（唯一标识机制）
- ✅ 单实例保护
- ✅ 详细日志记录

## 📁 文件说明

```
agent/
├── agent.py                         # 主程序
├── agent.spec                       # PyInstaller配置（使用spec打包）
├── build.bat                        # 打包脚本（Windows，已优化）
├── version_info.txt                 # 版本信息（减少误报）
├── requirements.txt                 # Python依赖
├── config.json.example              # 配置文件示例
├── icon.png                         # 托盘图标
├── icon.ico                         # 程序图标
├── 关于杀毒软件误报的说明.md      # 误报详细说明
├── BUILD.md                         # 打包说明
├── CHANGELOG.md                     # 更新日志
└── README.md                        # 本文档
```

## 🔍 运行时文件位置

程序运行时会在 `%APPDATA%\Jinshu\` 目录创建以下文件：

```
%APPDATA%\Jinshu/
├── config.json       # 配置文件（包含服务器地址）
├── device_id.txt     # 设备ID（自动生成）
└── agent.lock        # 单实例锁文件
```

完整路径示例：
- Windows 10/11: `C:\Users\你的用户名\AppData\Roaming\Jinshu\`

## 🐛 故障排查

### 1. 无法连接服务器

**问题**: 显示 "连接失败" 或 "无法连接服务器"

**解决方法**:
1. 检查网络连接
2. 确认服务器地址配置正确（在 `config.json` 中）
3. 确认服务器已启动且可访问
4. 检查防火墙设置

### 2. 配对码不显示

**问题**: 未绑定设备不显示配对码

**解决方法**:
1. 确认Agent已成功连接服务器
2. 查看日志中的连接状态
3. 检查服务器端是否正常运行

### 3. 浏览器无法全屏

**问题**: 画廊窗口不是全屏显示

**解决方法**:
1. 确认浏览器支持 `--kiosk` 参数（Edge/Chrome支持）
2. 手动按 F11 进入全屏
3. 检查日志中的浏览器启动参数

### 4. 多实例运行提示

**问题**: 启动时提示"程序已在运行中"

**解决方法**:
1. 检查系统托盘是否已有图标
2. 如确认未运行，删除 `%APPDATA%\Jinshu\agent.lock`
3. 重新启动程序

### 5. 无法关闭画廊

**问题**: 点击"关闭画廊"后浏览器仍然运行

**解决方法**:
1. 查看日志中的浏览器标识
2. 手动在任务管理器中结束进程
3. 重启Agent程序

### 6. 配置文件不生效

**问题**: 修改 `config.json` 后服务器地址没有变化

**解决方法**:
1. 确认配置文件格式正确（有效的JSON）
2. 重启Agent程序
3. 查看日志中显示的服务器地址是否更新

## 📝 配置文件示例

### 基本配置（默认）

```json
{
  "server_url": "wss://your-domain.com/ws/device",
  "browser": "msedge",
  "fullscreen": true,
  "auto_close_timeout": 0
}
```

### 使用 Chrome 浏览器

```json
{
  "server_url": "wss://example.com/ws/device",
  "browser": "chrome",
  "fullscreen": true,
  "auto_close_timeout": 0
}
```

### 自动关闭画廊（30秒后）

```json
{
  "server_url": "wss://example.com/ws/device",
  "browser": "msedge",
  "fullscreen": true,
  "auto_close_timeout": 30
}
```

## 🛡️ 关于杀毒软件误报

**重要提示**：打包后的 `JinshuAgent.exe` 可能被杀毒软件误报为病毒。

### 为什么会被误报？

1. **打包工具特征**：Python 打包成 exe 后包含完整解释器，与某些恶意软件模式相似
2. **系统功能调用**：程序使用了进程管理、窗口操作、注册表读取等被重点监控的功能
3. **未签名**：没有购买数字签名证书（约 $100-300/年）

### 解决方法

#### 方法1：添加到白名单（推荐）

**Windows Defender**:
1. 设置 → 更新和安全 → Windows 安全中心
2. 病毒和威胁防护 → 管理设置
3. 排除项 → 添加排除项 → 文件
4. 选择 `JinshuAgent.exe`

**其他杀毒软件**:
- 360安全卫士：信任区 → 添加信任文件
- 腾讯电脑管家：病毒查杀 → 信任区
- 火绒安全：信任区 → 添加信任文件

#### 方法2：在线验证安全性

访问 https://www.virustotal.com 上传文件检测，大部分引擎会标记为安全。

#### 方法3：查看源代码

程序是开源的，所有功能透明可查，没有任何恶意代码。

**详细说明**：参见 [关于杀毒软件误报的说明.md](./关于杀毒软件误报的说明.md)

## 🚀 打包说明

### 使用 build.bat（推荐）

```bash
# 1. 安装依赖
pip install -r requirements.txt

# 2. 执行打包
build.bat

# 3. 输出文件
dist\JinshuAgent.exe
```

### 打包优化（v1.1 新增）

新版 `build.bat` 包含以下优化以减少误报：

1. **添加版本信息**（version_info.txt）
   - 公司名称、产品名称、版本号
   - 提高程序可信度

2. **优化打包参数**
   - 排除不需要的模块（numpy, matplotlib等）
   - 减小文件体积
   - 明确声明管理员权限

3. **详细说明文档**
   - 打包完成后显示误报处理方法
   - 使用说明和故障排查

### 使用 PyInstaller spec

```bash
# 使用自定义spec文件
pyinstaller agent.spec

# 输出文件
dist\锦书接收端.exe
```

### 打包注意事项

1. **图标文件**: 确保 `icon.png` 和 `icon.ico` 存在
2. **服务器地址**:
   - 方法1: 打包前修改 `agent.py` 第49行的 `SERVER_URL`
   - 方法2: 打包后让用户修改 `config.json`（推荐）
3. **配置文件**: 首次运行会自动创建默认配置

## 📊 系统要求

- **操作系统**: Windows 10/11
- **Python**: 3.8+ （仅源码运行需要）
- **浏览器**: Microsoft Edge / Chrome / Firefox （至少一个）
- **网络**: 稳定的互联网连接

## 🔗 相关链接

- 主项目文档: `../README.md`
- 服务端部署: `../server/DEPLOY.md`
- 打包详细说明: `BUILD.md`
- 更新日志: `CHANGELOG.md`

## 💡 使用提示

1. **首次使用**: 程序会自动创建配置文件，记得修改服务器地址
2. **配对码**: 只在首次绑定时显示，绑定后会显示 "✓ 用户名"
3. **托盘图标**: 最小化后可在系统托盘找到图标
4. **日志查看**: 主窗口中有详细的运行日志
5. **关闭画廊**: 可以用托盘菜单或主窗口按钮
6. **重新配对**: 需要在服务器端删除设备绑定

## 📄 许可证

MIT License - 详见项目根目录 LICENSE 文件

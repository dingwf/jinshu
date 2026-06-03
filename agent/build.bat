@echo off
setlocal EnableDelayedExpansion
chcp 65001 >nul
REM 锦书 - Windows客户端打包脚本（增强版）
REM 修复了无法删除旧文件的问题，优化了报错提示

echo ======================================
echo 锦书 Windows 客户端打包 v1.2
echo ======================================
echo.

REM 检查 Python
python --version >nul 2>&1
if %errorlevel% neq 0 (
    echo [错误] 未检测到 Python，请先安装 Python 3.8+
    pause
    exit /b 1
)
echo [信息] Python 环境正常
python --version
echo.

REM 安装依赖
echo [步骤1/5] 检查依赖包...
python -m pip install --upgrade pip --quiet
python -m pip install websockets psutil pystray pillow pyinstaller --quiet
if %errorlevel% neq 0 (
    echo [错误] 安装依赖失败，请检查网络
    pause
    exit /b 1
)
echo [信息] 依赖检查完成
echo.

REM ==========================================
REM 关键修改：清理旧环境前先杀进程
REM ==========================================
echo [步骤2/5] 清理旧环境...

echo [操作] 尝试关闭正在运行的程序...
taskkill /F /IM JinshuAgent.exe /T >nul 2>&1
taskkill /F /IM "锦书接收端.exe" /T >nul 2>&1
REM 等待1秒让系统释放文件句柄
timeout /t 1 /nobreak >nul

REM 尝试删除 dist 目录
if exist dist (
    rmdir /s /q dist
    REM 二次检查，如果删除失败说明被顽固占用
    if exist dist (
        echo.
        echo [严重错误] 无法删除 dist 目录！
        echo [原因] JinshuAgent.exe 可能仍被占用或被杀毒软件锁定。
        echo [建议] 请手动关闭程序或暂时退出杀毒软件后重试。
        pause
        exit /b 1
    )
)

if exist build rmdir /s /q build
echo [信息] 清理完成（保留 spec 文件）
echo.

REM 检查必要文件
echo [步骤3/5] 检查资源文件...
if not exist icon.ico (
    echo [警告] 未找到 icon.ico，将使用默认图标
    set ICON_PARAM=--icon=NONE
) else (
    echo [信息] 找到图标文件 icon.ico
    set ICON_PARAM=--icon=icon.ico
)

if not exist version_info.txt (
    set VERSION_PARAM=
) else (
    echo [信息] 找到版本信息文件
    set VERSION_PARAM=--version-file=version_info.txt
)
echo.

REM 打包程序
echo [步骤4/5] 开始打包...
echo [信息] 使用 PyInstaller 生成 EXE...

if exist agent.spec (
    echo [提示] 检测到 agent.spec，将使用现有配置打包
    echo        (注意：如果更改了打包参数，请先删除 agent.spec 文件)
    python -m PyInstaller --clean --noconfirm agent.spec
) else (
    echo [提示] 首次打包，生成配置文件
    python -m PyInstaller --onefile ^
        --noconsole ^
        --name "JinshuAgent" ^
        %ICON_PARAM% ^
        %VERSION_PARAM% ^
        --add-data "icon.png;." ^
        --hidden-import=pystray._win32 ^
        --hidden-import=PIL._tkinter_finder ^
        --exclude-module=numpy ^
        --exclude-module=matplotlib ^
        --exclude-module=scipy ^
        --exclude-module=pandas ^
        --uac-admin ^
        --clean ^
        agent.py
)

if %errorlevel% neq 0 (
    echo.
    echo [错误] 打包过程中出错！
    pause
    exit /b 1
)
echo.

REM 验证输出
echo [步骤5/5] 验证输出...
set "OUTPUT_FILE="
if exist "dist\JinshuAgent.exe" set "OUTPUT_FILE=dist\JinshuAgent.exe"

if not defined OUTPUT_FILE (
    echo [错误] 未找到生成的 exe 文件
    pause
    exit /b 1
)

echo [成功] 打包完成！
echo [路径] %OUTPUT_FILE%
for %%I in ("%OUTPUT_FILE%") do echo [大小] %%~zI 字节
echo.
echo ======================================
echo [提示] 运行前注意事项
echo ======================================
echo 1. 如果杀毒软件报毒，请添加信任（这是 PyInstaller 的常见误报）。
echo 2. 首次运行建议右键 "以管理员身份运行"。
echo.
pauses
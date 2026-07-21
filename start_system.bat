@echo off
chcp 65001 >nul
setlocal enabledelayedexpansion

title AI助教系统

echo.
echo ╔══════════════════════════════════════════════════╗
echo ║          AI助教系统 - 一键启动脚本               ║
echo ║      数字媒体学院（计算机学院）智能导学系统      ║
echo ╚══════════════════════════════════════════════════╝
echo.

:: 设置控制台颜色
color 0A

:: 获取脚本所在目录
cd /d "%~dp0"

:: 步骤1：检查Python环境
echo [1/4] 检查Python环境...
python --version >nul 2>&1
if %errorlevel% neq 0 (
    color 0C
    echo.
    echo    ❌ 错误：未检测到Python环境
    echo.
    echo    请先安装Python 3.9或更高版本
    echo    下载地址：https://www.python.org/downloads/
    echo.
    pause
    exit /b 1
)

for /f "tokens=2" %%i in ('python --version 2^>^&1') do set PYTHON_VERSION=%%i
echo    ✓ Python版本：!PYTHON_VERSION!
echo.

:: 步骤2：检查并安装依赖
echo [2/4] 检查依赖环境...
python -c "import fastapi" >nul 2>&1
if %errorlevel% neq 0 (
    echo    正在安装依赖包...
    pip install -r backend\requirements.txt -q
    if %errorlevel% neq 0 (
        color 0C
        echo.
        echo    ❌ 依赖包安装失败
        echo    请检查网络连接或尝试手动安装：
        echo    pip install -r backend\requirements.txt
        echo.
        pause
        exit /b 1
    )
    echo    ✓ 依赖包安装完成
) else (
    echo    ✓ 依赖环境已就绪
)
echo.

:: 步骤3：检查前端构建产物
echo [3/4] 检查前端资源...
if exist "frontend-vue\dist\index.html" (
    echo    ✓ Vue前端已构建
) else (
    echo    ⚠ Vue前端未构建，正在构建...
    cd frontend-vue
    call npm install -q 2>nul
    call npm run build 2>nul
    cd ..
    if exist "frontend-vue\dist\index.html" (
        echo    ✓ Vue前端构建完成
    ) else (
        echo    ⚠ 前端构建失败，请手动执行：
        echo    cd frontend-vue ^&^& npm install ^&^& npm run build
        echo    系统仍可启动，但前端页面不可用
    )
)
echo.

:: 步骤4：启动服务器
echo [4/4] 启动AI助教系统...
echo.
echo ════════════════════════════════════════════════════
echo.
echo    🌐 系统首页：http://localhost:8000
echo    📖 API文档：http://localhost:8000/docs
echo    ❤️ 健康检查：http://localhost:8000/health
echo.
echo    按 Ctrl+C 停止服务器
echo.
echo ════════════════════════════════════════════════════
echo.

:: 启动服务器
python start_server.py

echo.
echo ──────────────────────────────────────────────────
echo    AI助教系统已关闭
echo ──────────────────────────────────────────────────
echo.
pause

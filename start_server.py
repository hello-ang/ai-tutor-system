#!/usr/bin/env python3
# -*- coding: utf-8 -*-
"""
AI助教系统 - 服务器启动脚本

功能：
- 自动检测并配置Windows环境
- 检查依赖是否完整
- 启动FastAPI服务器
"""

import asyncio
import os
import sys
import subprocess

# 颜色输出
class Colors:
    HEADER = '\033[95m'
    BLUE = '\033[94m'
    CYAN = '\033[96m'
    GREEN = '\033[92m'
    YELLOW = '\033[93m'
    RED = '\033[91m'
    END = '\033[0m'
    BOLD = '\033[1m'


def print_banner():
    """打印启动横幅"""
    banner = f"""
{Colors.CYAN}╔══════════════════════════════════════════════════════════╗
║                                                          ║
║              {Colors.BOLD}AI助教系统 v1.0.0{Colors.END}{Colors.CYAN}                         ║
║         Digital Media Academy AI Tutoring System         ║
║                                                          ║
╚══════════════════════════════════════════════════════════╝{Colors.END}
"""
    print(banner)


def check_python_version():
    """检查Python版本"""
    version = sys.version_info
    if version.major < 3 or (version.major == 3 and version.minor < 9):
        print(f"{Colors.RED}❌ Python版本过低: {version.major}.{version.minor}{Colors.END}")
        print(f"{Colors.YELLOW}   请使用Python 3.9或更高版本{Colors.END}")
        sys.exit(1)
    print(f"{Colors.GREEN}✓ Python版本: {version.major}.{version.minor}.{version.micro}{Colors.END}")
    return True


def check_dependencies():
    """检查关键依赖"""
    required_packages = [
        'fastapi',
        'uvicorn',
        'pydantic',
        'sqlalchemy',
        'openai',
    ]

    missing = []
    for package in required_packages:
        try:
            __import__(package)
        except ImportError:
            missing.append(package)

    if missing:
        print(f"{Colors.YELLOW}⚠ 缺少依赖包: {', '.join(missing)}{Colors.END}")
        print(f"{Colors.CYAN}  正在安装依赖...{Colors.END}")
        req_path = os.path.join(os.path.dirname(__file__), 'backend', 'requirements.txt')
        try:
            subprocess.check_call([
                sys.executable, '-m', 'pip', 'install',
                '-r', req_path, '-q'
            ])
            print(f"{Colors.GREEN}✓ 依赖安装完成{Colors.END}")
        except subprocess.CalledProcessError:
            print(f"{Colors.RED}❌ 依赖安装失败，请手动执行:{Colors.END}")
            print(f"   pip install -r backend/requirements.txt")
            sys.exit(1)
    else:
        print(f"{Colors.GREEN}✓ 依赖环境完整{Colors.END}")


def check_database():
    """检查数据库文件"""
    db_path = os.path.join('backend', 'ai_tutor_system.db')
    if os.path.exists(db_path):
        size = os.path.getsize(db_path) / 1024  # KB
        print(f"{Colors.GREEN}✓ 数据库已存在: {size:.1f} KB{Colors.END}")
    else:
        print(f"{Colors.YELLOW}⚠ 数据库不存在，将自动创建{Colors.END}")


def main():
    """主函数"""
    print_banner()

    # 检查环境
    print(f"\n{Colors.BOLD}环境检查{Colors.END}")
    print("─" * 40)
    check_python_version()
    check_dependencies()
    check_database()

    # Windows环境配置
    if sys.platform == 'win32':
        asyncio.set_event_loop_policy(asyncio.WindowsProactorEventLoopPolicy())
        print(f"{Colors.GREEN}✓ Windows ProactorEventLoop 已启用{Colors.END}")

    # 添加backend路径
    backend_path = os.path.join(os.path.dirname(__file__), 'backend')
    if backend_path not in sys.path:
        sys.path.insert(0, backend_path)

    # 打印启动信息
    print(f"\n{Colors.BOLD}启动信息{Colors.END}")
    print("─" * 40)
    print(f"{Colors.CYAN}  后端路径: {backend_path}{Colors.END}")
    print()
    print(f"  {Colors.GREEN}🌐 系统首页: {Colors.BOLD}http://localhost:8000{Colors.END}")
    print(f"  {Colors.BLUE}📖 API文档:  {Colors.BOLD}http://localhost:8000/docs{Colors.END}")
    print(f"  {Colors.YELLOW}❤️ 健康检查: {Colors.BOLD}http://localhost:8000/health{Colors.END}")
    print()
    print(f"{Colors.CYAN}{'─' * 40}{Colors.END}")
    print(f"{Colors.YELLOW}  按 Ctrl+C 停止服务器{Colors.END}")
    print(f"{Colors.CYAN}{'─' * 40}{Colors.END}\n")

    # 启动服务器
    import uvicorn
    uvicorn.run(
        "app.main:app",
        host="0.0.0.0",
        port=8000,
        reload=True,
        access_log=True,
        log_level="info"
    )


if __name__ == "__main__":
    try:
        main()
    except KeyboardInterrupt:
        print(f"\n\n{Colors.CYAN}👋 AI助教系统已关闭{Colors.END}\n")
        sys.exit(0)

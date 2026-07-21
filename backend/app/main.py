#!/usr/bin/env python3
# -*- coding: utf-8 -*-
"""
AI助教系统 - FastAPI主应用
"""

from contextlib import asynccontextmanager
from fastapi import FastAPI, HTTPException
from fastapi.middleware.cors import CORSMiddleware
from fastapi.responses import JSONResponse, FileResponse
from fastapi.staticfiles import StaticFiles
from starlette.exceptions import HTTPException as StarletteHTTPException
import uvicorn
import os
import sys
import asyncio
import logging
import sqlalchemy as sa

# Windows 环境下必须使用 ProactorEventLoop 以支持子进程 (必选补丁)
if sys.platform == 'win32':
    asyncio.set_event_loop_policy(asyncio.WindowsProactorEventLoopPolicy())

# 添加项目根目录到路径
PROJECT_ROOT = os.path.dirname(os.path.dirname(os.path.dirname(os.path.abspath(__file__))))
BACKEND_ROOT = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
sys.path.append(BACKEND_ROOT)
sys.path.append(PROJECT_ROOT)

# 确保必要目录存在
os.makedirs(os.path.join(BACKEND_ROOT, "logs"), exist_ok=True)
os.makedirs(os.path.join(BACKEND_ROOT, "uploads"), exist_ok=True)
os.makedirs(os.path.join(BACKEND_ROOT, "temp_code"), exist_ok=True)

from app.core.config import settings
from app.core.database import database, engine, metadata
from app.api.auth import router as auth_router
from app.api.users import router as users_router
from app.api.classes import router as classes_router
from app.api.assignments import router as assignments_router
from app.api.analytics import router as analytics_router
from app.api.ai_service import router as ai_router
from app.api.courses import router as courses_router
from app.api.files import router as files_router
from app.api.notifications import router as notifications_router
from app.api.wrong_questions import router as wrong_questions_router
from app.api.websocket import router as websocket_router
from app.api.ai_practice import router as ai_practice_router
from app.api.materials import router as materials_router
from app.api.learning_analytics import router as learning_analytics_router
from app.api.coding import router as coding_router
from app.api.ai_agent import router as ai_agent_router
from app.api.teacher_tools import router as teacher_tools_router
from app.api.settings import router as settings_router

logger = logging.getLogger(__name__)

# 创建数据库表
metadata.create_all(engine)

# 安全检查：生产环境不得使用默认 SECRET_KEY
if not settings.DEBUG and settings.is_default_secret_key:
    raise RuntimeError(
        "生产环境（DEBUG=False）必须设置 SECRET_KEY 环境变量，"
        "请在 .env 文件中配置随机密钥"
    )
if settings.is_default_secret_key:
    logger.warning("⚠️ 正在使用默认 SECRET_KEY，生产环境请务必设置环境变量！")


# 生命周期管理（替代 deprecated on_event）
@asynccontextmanager
async def lifespan(app):
    await database.connect()

    # 初始化 Redis 缓存（失败自动降级为直查 DB）
    from app.utils.cache import init_redis, close_redis
    await init_redis()

    try:
        from app.core.database import system_settings_table
        # 仅允许覆盖业务配置，绝不覆盖 SECRET_KEY / DEBUG / DATABASE_URL 等系统级配置
        ALLOWED_RUNTIME_SETTINGS = {
            "AI_PROVIDER", "DEEPSEEK_API_KEY", "DEEPSEEK_BASE_URL",
            "OPENROUTER_API_KEY", "OPENROUTER_BASE_URL", "AI_MODEL",
        }
        query = system_settings_table.select()
        rows = await database.fetch_all(query)
        for row in rows:
            key = row["setting_key"]
            value = row["setting_value"]
            # 关键：空值不覆盖
            # 否则数据库里的空字符串（管理员曾在前端清空过、或历史遗留空记录）
            # 会覆盖 .env 里的有效值，导致 ChatOpenAI 报 api_key 未设置
            # 配置优先级：管理员前端设的非空值 > .env 兜底
            if key in ALLOWED_RUNTIME_SETTINGS and hasattr(settings, key) and value:
                setattr(settings, key, value)
                # 只打印来源和长度，不打印 key 本身（避免日志泄漏）
                logger.info(f"系统配置覆盖: {key} = ***（来自数据库，长度 {len(value)}）")
    except (sa.exc.SQLAlchemyError, KeyError) as e:
        logger.exception(f"加载系统配置异常: {e}")

    # 自动初始化种子数据
    try:
        from app.core.init_db import init_seed_data
        await init_seed_data()
    except (sa.exc.SQLAlchemyError, ValueError, ImportError) as seed_err:
        logger.error(f"启动时初始化种子数据异常: {seed_err}")

    logger.info("AI助教系统启动成功!")
    logger.info(f"API文档地址: http://localhost:8000/docs")
    logger.info(f"API地址前缀: /api")
    yield
    await close_redis()
    await database.disconnect()
    logger.info("AI助教系统已关闭")


# 创建FastAPI应用
app = FastAPI(
    title="AI助教系统API",
    description="数字媒体学院（计算机学院）AI 智能导学与辅助系统后端 API",
    version="2.0.0",
    docs_url="/docs",
    redoc_url="/redoc",
    lifespan=lifespan,
)

# 配置CORS中间件
# 注意：allow_origins=["*"] + allow_credentials=True 违反 CORS 规范，
# 浏览器会拒绝带 cookie 的请求；DEBUG 模式下追加本地端口而非通配符
cors_origins = list(settings.ALLOWED_ORIGINS)
if settings.DEBUG:
    cors_origins.extend([
        "http://localhost:5173", "http://127.0.0.1:5173",
        "http://localhost:8000", "http://127.0.0.1:8000",
    ])
app.add_middleware(
    CORSMiddleware,
    allow_origins=list(set(cors_origins)),
    allow_credentials=True,
    allow_methods=["*"],
    allow_headers=["*"],
)

# 健康检查
@app.get("/health")
async def health_check():
    try:
        # 检查数据库连接
        await database.fetch_one("SELECT 1")
        return {
            "status": "healthy",
            "database": "connected",
            "timestamp": settings.get_current_time()
        }
    except sa.exc.SQLAlchemyError:
        # 不暴露 DB 错误细节，防止信息泄漏
        logger.exception("健康检查数据库连接失败")
        raise HTTPException(status_code=503, detail="Service unavailable")

# 注册路由
app.include_router(auth_router, prefix="/api/auth", tags=["认证"])
app.include_router(users_router, prefix="/api/users", tags=["用户管理"])
app.include_router(classes_router, prefix="/api/classes", tags=["班级管理"])
app.include_router(courses_router, prefix="/api/courses", tags=["课程管理"])
app.include_router(assignments_router, prefix="/api/assignments", tags=["作业管理"])
app.include_router(analytics_router, prefix="/api/analytics", tags=["学情分析"])
app.include_router(ai_router, prefix="/api/ai", tags=["AI服务"])
app.include_router(files_router, prefix="/api/files", tags=["文件管理"])
app.include_router(notifications_router, prefix="/api/notifications", tags=["通知管理"])
app.include_router(wrong_questions_router, prefix="/api/wrong-questions", tags=["错题本"])
app.include_router(websocket_router, tags=["WebSocket通信"])
app.include_router(ai_practice_router, prefix="/api/ai-practice", tags=["AI练习推荐"])
app.include_router(materials_router, prefix="/api/materials", tags=["学习资料"])
app.include_router(learning_analytics_router, prefix="/api/learning-analytics", tags=["学习分析"])
app.include_router(coding_router, prefix="/api/coding", tags=["在线编程"])
app.include_router(ai_agent_router, prefix="/api/ai-agent", tags=["AI Agent"])
app.include_router(teacher_tools_router, prefix="/api/teacher-tools", tags=["教师AI工具"])
app.include_router(settings_router, prefix="/api/settings", tags=["系统配置"])

# SPA 静态文件服务：Vue Router history 模式下 /login 等路径刷新不应 404
class SpaStaticFiles(StaticFiles):
    """找不到静态文件时回退到 index.html，让 Vue Router 处理前端路由"""
    async def get_response(self, path, scope):
        try:
            return await super().get_response(path, scope)
        except StarletteHTTPException as e:
            # 404 时回退到 index.html，让 Vue Router 接管前端路由
            if e.status_code == 404:
                index_path = os.path.join(self.directory, "index.html")
                if os.path.exists(index_path):
                    return FileResponse(index_path)
            raise

# 挂载静态文件服务（Vue 构建产物，含 SPA history fallback）
frontend_path = os.path.join(PROJECT_ROOT, "frontend-vue", "dist")
if os.path.exists(frontend_path):
    app.mount("/", SpaStaticFiles(directory=frontend_path, html=True), name="static")
    print(f"静态文件服务已启用（含 SPA fallback）: {frontend_path}")
else:
    print(f"前端dist目录不存在: {frontend_path}（开发模式请使用 Vite dev server）")

# 全局异常处理
@app.exception_handler(Exception)
async def global_exception_handler(request, exc):
    # AI 服务错误优先识别，返回友好提示（欠费 / Key 失效 / 限流 / 超时 等）
    # 即使 DEBUG=False 也会返回有用的 detail，避免用户只看到"请联系管理员"
    from app.ai.errors import handle_ai_error
    ai_response = handle_ai_error(exc)
    if ai_response:
        return ai_response

    # 其他未捕获异常：记录完整堆栈便于排查
    logger.exception(f"未处理异常: {exc}")
    return JSONResponse(
        status_code=500,
        content={
            "message": "服务器内部错误",
            "detail": str(exc) if settings.DEBUG else "请联系管理员"
        }
    )

if __name__ == "__main__":
    # 开发环境启动（与 Docker 容器端口保持一致：8000）
    uvicorn.run(
        "main:app",
        host="0.0.0.0",
        port=8000,
        reload=True,  # 开发模式自动重载
        access_log=True
    ) 
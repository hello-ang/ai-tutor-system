#!/usr/bin/env python3
# -*- coding: utf-8 -*-
"""
AI助教系统配置文件
"""

import os
from datetime import datetime, timedelta
from typing import Optional
from pydantic_settings import BaseSettings
import secrets


class Settings(BaseSettings):
    """应用配置类"""
    
    # 基础配置
    APP_NAME: str = "AI助教系统"
    VERSION: str = "1.0.0"
    DEBUG: bool = True
    
    # 数据库配置
    DATABASE_URL: str = "sqlite:///./ai_tutor_system.db"

    # Redis 缓存配置（Docker 部署时改为 redis://redis:6379/0）
    REDIS_URL: str = "redis://localhost:6379/0"

    # 安全配置 - 生产环境请务必设置 SECRET_KEY 环境变量
    SECRET_KEY: str = "ai-tutor-system-default-secret-key-change-in-production"
    ALGORITHM: str = "HS256"
    ACCESS_TOKEN_EXPIRE_MINUTES: int = 60 * 24 * 7  # 7天

    @property
    def is_default_secret_key(self) -> bool:
        """检查是否仍在使用默认密钥"""
        return self.SECRET_KEY == "ai-tutor-system-default-secret-key-change-in-production"
    
    # AI服务配置
    # 支持多个 AI 提供商: deepseek(官网), openrouter
    AI_PROVIDER: str = "openrouter"  # 可选: deepseek, openrouter
    
    # DeepSeek 官网配置
    DEEPSEEK_API_KEY: str = ""
    DEEPSEEK_BASE_URL: str = "https://api.deepseek.com"
    
    # OpenRouter 配置
    # 从 https://openrouter.ai/keys 获取 API Key
    OPENROUTER_API_KEY: str = ""
    OPENROUTER_BASE_URL: str = "https://openrouter.ai/api/v1"
    
    # 默认模型 - OpenRouter 免费模型
    AI_MODEL: str = "nvidia/nemotron-3-super-120b-a12b:free"
    
    # CORS 配置
    ALLOWED_ORIGINS: list = ["http://localhost:5173", "http://localhost:3000"]

    # 文件上传配置
    UPLOAD_DIR: str = "uploads"
    MAX_FILE_SIZE: int = 50 * 1024 * 1024  # 50MB
    ALLOWED_EXTENSIONS: set = {
        'txt', 'pdf', 'doc', 'docx', 'ppt', 'pptx', 
        'jpg', 'jpeg', 'png', 'gif', 'mp4', 'avi'
    }
    
    # 邮件配置（可选）
    SMTP_HOST: Optional[str] = None
    SMTP_PORT: int = 587
    SMTP_USER: Optional[str] = None
    SMTP_PASSWORD: Optional[str] = None
    
    # 日志配置
    LOG_LEVEL: str = "INFO"
    LOG_FILE: str = "logs/app.log"

    # 在线编程沙箱开关
    # 默认 False：代码执行沙箱未做完整隔离（无 chroot/seccomp/namespace），
    # 学生代码可能读取容器内文件或发起网络请求。运维确认风险并完成沙箱加固后，
    # 可在 .env 中设 CODING_EXECUTION_ENABLED=True 启用。
    CODING_EXECUTION_ENABLED: bool = False
    
    class Config:
        # 使用绝对路径确保无论从何处启动都能找到 .env
        env_file = os.path.join(os.path.dirname(os.path.dirname(os.path.dirname(os.path.abspath(__file__)))), ".env")
        case_sensitive = True
    
    @staticmethod
    def get_current_time() -> str:
        """获取当前时间字符串"""
        return datetime.now().strftime("%Y-%m-%d %H:%M:%S")
    
    def get_database_url(self) -> str:
        """获取数据库连接URL"""
        # 将相对路径转换为绝对路径
        if self.DATABASE_URL.startswith("sqlite:///"):
            db_path = self.DATABASE_URL.replace("sqlite:///", "")
            if not os.path.isabs(db_path):
                # 相对于当前文件的路径
                current_dir = os.path.dirname(os.path.abspath(__file__))
                project_root = os.path.dirname(os.path.dirname(current_dir))
                db_path = os.path.join(project_root, db_path.lstrip("./"))
            return f"sqlite:///{db_path}"
        return self.DATABASE_URL


# 创建配置实例
settings = Settings()
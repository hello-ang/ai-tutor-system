# ===========================================
# AI助教系统 - 后端 Dockerfile（多阶段构建，内嵌前端 dist）
# Stage 1: node 构建前端 dist
# Stage 2: python 后端运行时（含前端 dist）
# ===========================================

# ===== Stage 1: 构建前端 =====
FROM node:20-alpine AS frontend-builder
WORKDIR /build

# 先复制 package 文件利用 Docker 层缓存
COPY frontend-vue/package.json frontend-vue/package-lock.json* ./
RUN npm ci --no-audit --no-fund

# 复制前端源码并构建
COPY frontend-vue/ .
# 用 build-only 跳过 vue-tsc 类型检查（加速构建）
RUN npm run build-only


# ===== Stage 2: 后端运行时 =====
FROM python:3.11-slim

# 系统依赖：gcc 编译 PyMuPDF/bcrypt/Pillow 等 C 扩展；tzdata 设置时区
RUN apt-get update && apt-get install -y --no-install-recommends \
    gcc \
    libffi-dev \
    tzdata \
    && rm -rf /var/lib/apt/lists/* \
    && ln -snf /usr/share/zoneinfo/Asia/Shanghai /etc/localtime \
    && echo "Asia/Shanghai" > /etc/timezone

WORKDIR /app

# 先装 Python 依赖（利用缓存）
COPY backend/requirements.txt .
RUN pip install --no-cache-dir -r requirements.txt

# 复制后端代码（.dockerignore 已排除 .env 等敏感文件）
COPY backend/ .

# 复制前端 dist 到 main.py 期望的位置
# main.py 计算 PROJECT_ROOT = dirname(dirname(dirname(/app/app/main.py))) = "/"
# frontend_path = /frontend-vue/dist
COPY --from=frontend-builder /build/dist /frontend-vue/dist

# 创建运行时目录
RUN mkdir -p /app/logs /app/uploads /app/temp_code /app/data

# 创建非 root 用户并切换（最小权限原则）
RUN useradd -r -u 1000 -g root -d /app -s /sbin/nologin appuser \
    && chown -R appuser:root /app /frontend-vue/dist
USER appuser

EXPOSE 8000

# 单 worker（SQLite 写锁限制）
# 如改 Postgres 可改为 --workers 4
CMD ["uvicorn", "app.main:app", "--host", "0.0.0.0", "--port", "8000", "--workers", "1"]

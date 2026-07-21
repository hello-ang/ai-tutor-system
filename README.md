# AI助教系统

> 基于 FastAPI + Vue 3 的智能教学辅助系统，集成 AI 自适应导学、错题回溯、作业批改、学情分析等功能。

## ✨ 功能特性

- **学生端**：学习仪表盘、AI 智学伴侣、作业中心、错题回溯、自适应练习、互动编程、课程资料库、学情诊断报告
- **教师端**：教学仪表盘、班级管理、作业批阅、AI 出题、AI 教案、学情图谱、学生画像、课程管理、题库教案库、通知发布
- **管理员端**：系统配置、用户管理

## 🛠 技术栈

| 层 | 技术 |
|---|---|
| 后端 | FastAPI + SQLAlchemy Core + SQLite + Redis + JWT + bcrypt |
| 前端 | Vue 3.5 + TypeScript + Vite + Element Plus + Pinia |
| 部署 | Docker + Docker Compose |
| AI | DeepSeek / OpenRouter API |

## 📁 项目结构

```
AI助教系统/
├── backend/                  # 后端
│   ├── app/
│   │   ├── main.py           # FastAPI 入口
│   │   ├── api/              # 路由层（auth/users/classes/materials 等）
│   │   ├── core/             # 配置、数据库、初始化
│   │   ├── models/schemas.py # Pydantic 模型
│   │   ├── services/         # 业务服务
│   │   └── utils/            # security.py / cache.py / ai_service.py
│   ├── requirements.txt
│   ├── .env                  # 环境变量（必配置）
│   └── Dockerfile            # 后端镜像（多阶段构建）
├── frontend-vue/             # 前端
│   ├── src/
│   │   ├── views/            # 页面组件
│   │   ├── stores/           # Pinia 状态
│   │   ├── router/           # 路由
│   │   └── utils/            # 工具（api.ts 等）
│   └── package.json
├── docker-compose.yml        # 编排文件（redis + backend）
├── .dockerignore
└── README.md
```

## 🚀 快速开始

### 方式一：Docker 部署（推荐生产）

#### 前置要求
- Docker 20.10+
- Docker Compose 2.0+
- 服务器: 2核 4G+ 内存

#### 部署步骤

1. **上传代码到服务器**

   ```bash
   git clone <仓库地址> /opt/ai-tutor
   cd /opt/ai-tutor
   ```

2. **配置环境变量**

   编辑 `backend/.env`，**必改项**：
   ```env
   # 用 python -c "import secrets; print(secrets.token_hex(32))" 生成新值
   SECRET_KEY=<生成新的随机密钥>
   DEEPSEEK_API_KEY=<你的 DeepSeek API Key>
   ```

3. **启动服务**

   ```bash
   docker compose up -d --build
   ```
   首次构建约 5-10 分钟（拉取基础镜像 + npm ci + pip install + vite build）。

4. **验证启动**

   ```bash
   docker compose ps
   docker compose logs -f backend
   ```
   看到 `✅ Redis 连接成功` 和 `Application startup complete` 即成功。

5. **访问系统**

   浏览器打开 `http://<服务器IP>:8000/`，用默认账号登录。

### 方式二：本地开发

**后端**：
```bash
cd backend
python -m venv .venv
.venv\Scripts\activate        # Windows
# source .venv/bin/activate   # Linux/Mac
pip install -r requirements.txt
uvicorn app.main:app --reload --host 0.0.0.0 --port 8000
```

**前端**（开发模式，热重载）：
```bash
cd frontend-vue
npm install
npm run dev
# 访问 http://localhost:5173
```

## 🔑 默认账号

| 角色 | 用户名 | 密码 |
|---|---|---|
| 学生 | student | Student123 |
| 学生 | student1 | Student456 |
| 教师 | teacher | Teacher123 |
| 教师 | teacher1 | Teacher456 |
| 管理员 | admin | Admin123 |

> ⚠️ **生产部署前务必修改这些密码**：登录后在"个人中心"修改，或通过 admin 在用户管理中重置。

## ⚙️ 环境变量

`backend/.env` 配置：

| 变量 | 必填 | 默认值 | 说明 |
|---|---|---|---|
| SECRET_KEY | ✅ | - | JWT 签名密钥（生产必改） |
| DEBUG | ❌ | True | 调试模式（Docker 部署自动覆盖为 False） |
| DATABASE_URL | ❌ | sqlite:///./ai_tutor_system.db | 数据库连接 |
| REDIS_URL | ❌ | redis://localhost:6379/0 | Redis 连接（Docker 部署自动覆盖） |
| AI_PROVIDER | ❌ | deepseek | AI 服务商（deepseek/openrouter） |
| DEEPSEEK_API_KEY | ❌ | - | DeepSeek API 密钥 |
| DEEPSEEK_BASE_URL | ❌ | https://api.deepseek.com | DeepSeek 接口地址 |
| AI_MODEL | ❌ | deepseek-chat | AI 模型名 |

## 🔒 安全特性

| 特性 | 说明 |
|---|---|
| JWT 认证 | HS256 签名 + jti 唯一标识 |
| 密码哈希 | bcrypt + salt |
| 时序攻击防护 | hmac.compare_digest |
| 密码强度校验 | 至少 8 位 + 大小写字母 + 数字 |
| 登录失败锁定 | 5 次失败锁 15 分钟 |
| JWT 黑名单 | 登出即时失效 |
| 错误信息脱敏 | 不返回 str(e) 给客户端 |
| 注册限制 | 禁止注册 admin 角色 |
| 路径穿越防护 | 文件操作用 resolve_safe_path |
| 安全审计日志 | logs/security.log 持久化 |
| Redis 缓存降级 | 连接失败自动直查 DB，业务不中断 |

## 📦 常用运维命令

```bash
# 查看服务状态
docker compose ps

# 查看实时日志
docker compose logs -f backend
docker compose logs -f redis

# 重启服务
docker compose restart backend
docker compose restart redis

# 停止全部
docker compose down

# 停止并清除数据（⚠️ 丢失数据库和上传文件）
docker compose down -v

# 重建镜像（代码变更后）
docker compose build --no-cache
docker compose up -d

# 进入容器调试
docker exec -it ai-tutor-backend bash

# 备份数据库
docker exec ai-tutor-backend cat /app/data/ai_tutor_system.db > backup_$(date +%Y%m%d).db

# 备份上传文件
docker cp ai-tutor-backend:/app/uploads ./uploads_backup

# 查看 Redis 缓存
docker exec ai-tutor-redis redis-cli KEYS '*'
```

## 🩺 故障排查

### 1. 启动失败：端口被占用

```
Bind for 0.0.0.0:8000 failed: port is already allocated
```

**解决**：修改 `docker-compose.yml` 中的端口映射（如改为 `"8080:8000"`），或停止占用端口的进程：
```bash
# Linux
sudo lsof -i :8000
# Windows
netstat -ano | findstr :8000
```

### 2. 构建失败：拉取镜像超时

```
failed to fetch anonymous token: unexpected EOF
```

**解决**：配置 Docker 镜像加速器。编辑 `/etc/docker/daemon.json`（Linux）或 Docker Desktop 设置 → Docker Engine：
```json
{
  "registry-mirrors": [
    "https://docker.1ms.run",
    "https://docker.1panel.live"
  ]
}
```
重启 Docker 后重试。

### 3. Redis 连接失败

后端日志显示 `⚠️ Redis 连接失败，缓存层将降级`：
- **不影响业务**：自动降级为直查 DB
- **修复**：检查 Redis 容器是否健康
  ```bash
  docker compose ps redis
  docker compose logs redis
  ```

### 4. 前端页面空白

可能原因：
- 后端容器内没有前端 dist → 检查构建日志是否有 `✓ built in`
- 浏览器缓存 → 强制刷新 `Ctrl+Shift+R`
- 后端日志应显示 `静态文件服务已启用: /frontend-vue/dist`

### 5. 上传文件失败

- 检查 `backend_uploads` volume 是否挂载
- 检查文件大小是否超过 100M 限制
- 后端日志查看具体错误

### 6. AI 接口无响应

- 检查 `DEEPSEEK_API_KEY` 是否配置
- 检查网络是否能访问 `https://api.deepseek.com`
- 后端日志查看 AI 服务调用异常

## 📈 性能扩展建议

| 用户规模 | 推荐配置 |
|---|---|
| **50 人以内**（当前） | SQLite + 单 worker + Redis 缓存 |
| **100-300 人** | 改 PostgreSQL + `--workers 4` + Nginx 反代 |
| **1000+ 人** | 加 CDN + Redis 集群 + 数据库读写分离 |

## 📄 数据持久化

Docker volume 位置：

| Volume | 容器路径 | 用途 |
|---|---|---|
| redis_data | /data | Redis AOF 持久化 |
| backend_data | /app/data | SQLite 数据库 |
| backend_uploads | /app/uploads | 上传的教学资料 |
| backend_logs | /app/logs | 应用日志 |

**备份建议**：
- 每日：备份数据库 + 上传文件
- 每周：完整 volume 快照

## 🔄 升级流程

1. **拉取新代码**：
   ```bash
   git pull origin main
   ```

2. **重建镜像**：
   ```bash
   docker compose build --no-cache
   ```

3. **重启服务**：
   ```bash
   docker compose up -d
   ```

4. **数据迁移**：数据库会自动建表（首次启动时），已有数据不会丢失。

## 📝 License

MIT License

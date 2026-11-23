# 个人学习助手（数据库系统概论课程大作业）

基于 **React 19 + TypeScript + Vite + Tailwind CSS v4** 前端、**Python 3.12 + FastAPI + SQLAlchemy 2.0** 后端与 **PostgreSQL 16** 数据库构建的个人学习助手（B/S 架构）。

## 核心功能规划

- **第一交付目标（MVP 核心必做）**：课程管理、树形知识点管理（含并发防环）、流式/同步持久化答疑（支持手动知识点打标与收藏）、历史问答多维组合检索与原对话锚点定位。
- **第二交付目标（智能体与资料增强）**：教学资料元数据 `m:n` 关联、Agent 只读数据库工具调用、Best-Effort 自动知识点打标与相关学习资料动态推导。
- **第三交付目标（推荐扩展）**：基于 `v_knowledge_point_stats` 视图的薄弱点诊断、AI 个性化出题与双轨判分。

## 快速启动

### 1. 启动 PostgreSQL 16
```bash
docker compose up -d
```

### 2. 初始化并启动后端
```bash
cd backend
uv sync
uv run alembic upgrade head
uv run uvicorn app.main:app --reload --port 8000
```

### 3. 运行测试与脚本
```bash
# 后端测试（使用独立测试库 study_assistant_test）
cd backend
uv run pytest

# 导出标准 DDL（供实验报告使用）
uv run python ../scripts/export_ddl.py

# 注入《数据库系统概论》示范数据（幂等）
uv run python ../scripts/seed_demo_data.py
```

### 4. 启动前端
```bash
cd frontend
pnpm install
pnpm dev
```
访问 `http://localhost:5173`。

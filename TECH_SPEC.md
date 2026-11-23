# 技术设计与架构规格说明书（TECH_SPEC）—— 个人学习助手

> **文档状态**：Phase 0.6 修订版（已对齐设计审查决议与三阶段交付顺序）  
> **关联文档**：[PRD.md](file:///c:/Users/gabri/Desktop/Athenaeum/26fall/1%E6%95%B0%E6%8D%AE%E5%BA%93%E7%B3%BB%E7%BB%9F%E6%A6%82%E8%AE%BA/project/PRD.md) | [database.md](file:///c:/Users/gabri/Desktop/Athenaeum/26fall/1%E6%95%B0%E6%8D%AE%E5%BA%93%E7%B3%BB%E7%BB%9F%E6%A6%82%E8%AE%BA/project/docs/database.md) | [api.md](file:///c:/Users/gabri/Desktop/Athenaeum/26fall/1%E6%95%B0%E6%8D%AE%E5%BA%93%E7%B3%BB%E7%BB%9F%E6%A6%82%E8%AE%BA/project/docs/api.md) | [TASKS.md](file:///c:/Users/gabri/Desktop/Athenaeum/26fall/1%E6%95%B0%E6%8D%AE%E5%BA%93%E7%B3%BB%E7%BB%9F%E6%A6%82%E8%AE%BA/project/TASKS.md)

---

## 1. 技术栈选型与取舍说明

本地开发环境基准：Windows 操作系统，Python `3.12.7`、`uv 0.11.11`、Node.js `v24.14.0`、`pnpm 10.33.0`、Docker 已就绪。基于“核心完整、架构简洁、贴合《数据库系统概论》课程重点”原则，确定如下技术栈：

| 层级 | 选型方案 | 关键依赖与版本策略 | 选型理由与取舍分析 |
| --- | --- | --- | --- |
| **前端** | React 19 + TypeScript + Vite | `pnpm`、React Router v7、Tailwind CSS v4、`react-markdown`、`remark-gfm`、`lucide-react` | 相比 Next.js 全栈 SSR 框架，Vite SPA 前后端职责清晰、零服务端状态耦合，开发热更新极快，直接对接 FastAPI `/api/v1` 符合经典 B/S 课程设计架构。 |
| **后端** | Python 3.12 + FastAPI | `uv`、FastAPI、SQLAlchemy 2.0、Psycopg 3、Alembic、Pydantic v2、`httpx` | FastAPI 自带 OpenAPI/Swagger 交互调试页，Pydantic v2 保证接口契约严格校验；SQLAlchemy 2.0 支持声明式模型与显式 SQL（如 `WITH RECURSIVE`、视图映射）混用。 |
| **数据库** | PostgreSQL 16（Docker Compose） | 官方镜像 `postgres:16-alpine`、内置 `pg_trgm` 扩展、UTF-8 编码 | 完整支持实体完整性、参照完整性（含列级 `ON DELETE SET NULL` 与 `UNIQUE NULLS NOT DISTINCT`）、多类型 `CHECK` 约束、视图与递归 CTE，相比 SQLite 更契合数据库课程评估标准。放弃需自定义编译镜像的中文分词扩展（如 `zhparser`），选用内置 `pg_trgm` GIN 索引 + `ILIKE` 结合关系维度过滤：`pg_trgm` 对 $\ge 3$ 字符术语/短语（如 `BCNF`、`函数依赖`、`两段锁`）走 GIN 索引；1~2 字中文短词（如 `索引`、`范式`、`死锁`）无法提取 3-gram，会退化为经课程/时间维度裁剪后的顺序扫描，个人学习体量下仍保持毫秒级响应。 |
| **智能体与大模型** | 官方 `openai` Python SDK + 自研轻量级 Tool-Calling 循环 | `openai >= 1.50`、可配置 `LLM_BASE_URL` / `LLM_API_KEY` / `LLM_MODEL`、`LLM_PROVIDER=openai\|mock` | **明确不引入 LangChain / LangGraph 与向量数据库（Chroma/Milvus）**。原因：1) 避免重型框架黑盒抽象和频繁版本破坏；2) 避免关系库 + 向量库双写同步难题；3) 让大模型直接通过 Function Calling 调用封装好的关系数据库查询工具，直接体现“智能体技术 + 关系数据管理”的课程结合点。 |
| **测试体系** | `pytest` + Testcontainers/独立测试库 + `MockLLMProvider` | `pytest`、`pytest-asyncio`、`httpx`（ASGI 测试客户端）、Vitest/TypeScript 编译检查 | 通过 `LLMProvider` 抽象隔离外部网络，所有数据库约束测试、检索逻辑测试和接口集成测试均可在离线环境下 100% 确定性复现。 |

---

## 2. 系统总体架构与模块边界

### 2.1 系统分层架构图

```mermaid
flowchart TD
    Browser["浏览器前端 (React + Vite SPA)"]
    API["FastAPI 接口层 (/api/v1 路由与 SSE 流)"]
    Services["业务服务层 (course / chat / search / practice)"]
    Agent["轻量智能体层 (Tool-Calling 循环 + Tag 提取 + 出题/判分)"]
    Tools["只读数据库工具 (lookup_course_materials / get_weak_knowledge_summary)"]
    LLM["大模型接入层 (OpenAICompatibleProvider / MockLLMProvider)"]
    PG[("PostgreSQL 16 (10 张业务表 + 1 个统计视图 + pg_trgm 索引)")]

    Browser -->|"HTTP JSON / SSE"| API
    API --> Services
    Services -->|"SQLAlchemy 2.0 事务读写与递归查询"| PG
    Services --> Agent
    Agent --> Tools
    Tools -->|"只读 SQL 查询资料元数据与统计视图"| PG
    Agent -->|"Chat Completions (含 Tools 定义)"| LLM
    LLM -.->|"HTTPS (DeepSeek / 通义千问 / OpenAI)"| ExtAPI["外部兼容 OpenAI 接口服务"]
```

### 2.2 仓库目标目录结构（待后续阶段逐步落地）

> 注：当前规划阶段仅产出文档，不提前创建业务代码目录。以下为 `T01` 起逐步建立的仓库结构规范：

```text
project/
├── 大作业描述.md
├── PRD.md
├── TECH_SPEC.md
├── TASKS.md
├── README.md                  # T01：项目说明与一键启动指南
├── AGENTS.md                  # T01：全局编码规范与禁止事项
├── docker-compose.yml         # T01：PostgreSQL 16 容器编排
├── .env.example               # T01：数据库与大模型环境变量模板
├── docs/
│   ├── database.md            # 数据库 E-R 图、DDL、规范化分析
│   └── api.md                 # REST & SSE 接口契约
├── backend/
│   ├── AGENTS.md              # T01：后端与数据库访问规范
│   ├── pyproject.toml         # uv 管理依赖与 pytest 配置
│   ├── alembic.ini
│   ├── alembic/               # 数据库迁移脚本
│   ├── app/
│   │   ├── main.py            # FastAPI 应用入口、CORS、全局异常处理
│   │   ├── config.py          # Pydantic Settings 配置读取
│   │   ├── db.py              # SQLAlchemy Engine / Session 工厂
│   │   ├── models/            # 10 张表 + 视图 ORM 映射
│   │   ├── schemas/           # Pydantic 请求/响应模型
│   │   ├── api/               # 路由模块（health, profile, courses, materials, chat, history, practice）
│   │   ├── services/          # 核心业务逻辑（含事务边界与递归 CTE 查询）
│   │   └── llm/               # LLMProvider 抽象、OpenAI 实现、Mock 实现与 Agent 工具循环
│   └── tests/                 # 约束测试、单元测试、API 集成测试
├── frontend/
│   ├── package.json           # pnpm 依赖配置
│   ├── vite.config.ts         # /api 代理至后端 8000 端口
│   └── src/
│       ├── api/               # Fetch / SSE 客户端封装
│       ├── types/             # 与 api.md 对齐的 TypeScript 类型
│       ├── components/        # 侧边栏、知识点树、Markdown 渲染器、标签选择器
│       └── pages/             # ChatPage, HistoryPage, CoursesPage, PracticePage, SettingsPage
└── scripts/
    ├── export_ddl.py          # T02：导出标准 PostgreSQL 建表 DDL 到 docs/schema.sql（供实验报告使用）
    └── seed_demo_data.py      # T02：注入《数据库系统概论》示范课程、知识点树、资料、问答与习题
```

### 2.3 模块边界约束
1. **API 路由层（`app/api/`）**：仅负责参数校验、依赖注入、调用 Service 及 HTTP/SSE 响应封装，**禁止**直接编写 SQL 或复杂业务逻辑。
2. **业务服务层（`app/services/`）**：负责事务控制（`Session` 提交/回滚）、多表读写编排与数据库异常翻译（如唯一约束冲突转 `409 Conflict`）。
3. **智能体与大模型层（`app/llm/`）**：严格无状态，仅通过定义好的只读查询回调读取数据库，**禁止**直接执行写库操作；所有落库动作统一由 `chat_service` / `practice_service` 在验证主键归属合法性后完成。
4. **前端（`frontend/src/`）**：所有状态直接来源于后端 API，禁止在浏览器端保存大模型 API Key 或自行伪造数据库统计指标。

---

## 3. 核心技术机制设计

### 3.1 SSE 持久化答疑生命周期与分阶段演进

#### 第一交付目标（MVP：基础持久化问答，不含 Agent 工具与自动打标）
为避免流式生成期间长期占用数据库连接池或触发 Session 跨异步生命周期异常，严禁将路由级 `Depends(get_db)` 注入的长生命周期 Session 传入 `StreamingResponse` 生成器，必须采用**三段式短连接流程**：

1. **短事务 1（落库提问并立即释放连接）**：打开独立 `Session` -> 校验会话存在 -> 写入 `user` 消息 -> 若会话标题仍为默认 `'新答疑会话'` 则截取提问前 24 字更新 `conversations.title` -> 更新 `last_message_at` -> 读取 `persona_prompt`、课程简介与最近 10 条消息 -> **`commit()` 并关闭 Session** -> 推送 `event: user_message`（含最新 `conversation_title`）。
2. **纯网络流式生成（不持有任何 DB Session）**：将内存中的上下文消息送入 `LLMProvider.chat_stream()`，逐块推送 `event: delta` 并在内存累积正文。
3. **短事务 2（落库完整回答并立即释放连接）**：流式完整结束后重新打开独立 `Session` -> 校验目标 `reply_to_message_id` 为同会话内的 `user` 消息 -> 写入 `assistant` 消息（带 `reply_to_message_id`、`model_name`）-> 更新 `last_message_at` -> **`commit()` 并关闭 Session** -> 推送 `event: done`。

**失败与断连数据状态**：
- **上游模型报错或超时**：短事务 1 已提交，**用户提问保留不丢失**；不写入残缺 `assistant` 消息；推送 `event: error`（`LLM_UPSTREAM_ERROR`）。
- **客户端中途断连 / 取消（`CancelledError` / `ClientDisconnect`）**：立即中止上游流并丢弃未完成回复，不写脏数据；已落库的 `user` 消息保留。

#### 第二交付目标（接入 Agent 工具调用与自动打标）

```mermaid
sequenceDiagram
    actor Student as 学生（浏览器）
    participant API as FastAPI /chat 接口
    participant DB as PostgreSQL (短连接)
    participant Agent as Agent 调度器
    participant LLM as OpenAI 兼容模型

    Student->>API: POST /conversations/{id}/messages (stream=true)
    API->>DB: 短事务1：写 user 消息、首轮自动标题、读上下文并立即释放连接
    API-->>Student: SSE event: user_message
    API->>Agent: 发起非流式 Tool-Calling 决策循环 (max_tool_rounds=3)
    Agent->>LLM: 发送系统提示 + 课程知识点清单(含ID与完整路径) + 工具定义 (stream=false)
    alt 模型判断需要检索课程资料
        LLM-->>Agent: tool_call: lookup_course_materials(keyword="BCNF")
        Agent->>DB: 独立只读短 Session 查询资料元数据并立即关闭
        DB-->>Agent: 返回匹配资料标题、位置提示与页码备注
        API-->>Student: SSE event: agent_context (实时工具检索提示，非持久化快照)
        Agent->>LLM: 回传 tool_result
    end
    LLM-->>Agent: 最后一轮最终答疑开启 stream=true 流式输出正文
    Agent-->>Student: SSE event: delta (逐块推送文本)
    API->>DB: 短事务2：校验并写入 assistant 消息(reply_to_message_id) + 更新 last_message_at
    Agent->>LLM: Best-Effort 轻量提取最匹配的 1~3 个 knowledge_point_id (按 ID/完整路径)
    API->>DB: 短事务3(可选)：校验本课白名单后写入 message_knowledge_points(tag_source='agent')，并动态推导 related_materials
    API-->>Student: SSE event: done (含完整消息、知识点标签与动态推导的相关学习资料)
```

**第二阶段关键健壮性设计**：
- **先非流式工具、后流式回答**：工具决策轮采用非流式调用可**降低流式工具参数分片解析风险，仍需验证各模型服务商（DeepSeek / 通义千问 / OpenAI 等）的兼容性**；拿到工具结果后再对最终答疑开启流式输出。
- **自动打标 Best-Effort 降级**：短事务 2 先落库 `assistant` 消息；随后尝试提取知识点 ID（必须提供 `knowledge_point_id` 与完整路径，不能仅靠名称匹配，以兼容同课不同章节同名知识点）。若提取失败、超时或 JSON 解析异常，仅记录日志并返回空标签数组，**绝不回滚已生成的回复**。
- **关联资料动态推导语义**：历史消息的 `related_materials` 统一由 `message_knowledge_points -> material_knowledge_points -> learning_materials` 动态推导，前端统一展示“相关学习资料”；SSE `agent_context` 仅作为当次生成时的实时工具检索提示，不伪称历史引用快照。
- **配对关联一致性**：数据库层通过 `CHECK` 约束、部分唯一索引 `uq_messages_reply_to` 与同会话复合外键保证每条 `assistant` 消息严格 `1:1` 回复同会话消息，Service 层事务校验目标消息必须为 `role='user'`。

### 3.2 树形知识点递归检索与并发防环机制（`WITH RECURSIVE` + `FOR UPDATE`）

课程知识点呈树状层级（例如 `第6章 关系数据理论` -> `6.2 规范化` -> `BCNF`），同一父节点下不允许重名，不同父节点下允许同名（`UNIQUE NULLS NOT DISTINCT (course_id, parent_id, name)`）。当用户在「历史问答梳理中心」或「资料库」选中父章节并开启“包含子知识点（`include_children=true`）”时，后端使用 PostgreSQL 标准递归公用表表达式：

```sql
WITH RECURSIVE kp_subtree AS (
    SELECT id
    FROM knowledge_points
    WHERE id = :target_kp_id AND course_id = :course_id
    UNION ALL
    SELECT kp.id
    FROM knowledge_points kp
    INNER JOIN kp_subtree s ON kp.parent_id = s.id
)
SELECT id FROM kp_subtree;
```

**全量拓扑变更并发锁与删除策略**：
1. **课程行锁覆盖全部拓扑变更**：对知识点的**新增（create）、移动/修改 `parent_id`（update）与删除（delete）**，均必须在事务开头执行 `SELECT id FROM courses WHERE id = :course_id FOR UPDATE;` 将同一课程的树结构变更串行化，防止并发事务同时修改父节点产生 `A <-> B` 死环，或并发新增/删除产生孤儿节点。
2. **多跳防环**：修改 `parent_id` 时在行锁事务内复用上述 `WITH RECURSIVE` 检测目标 `parent_id` 是否位于当前节点子树内（禁止自环或任意深度循环引用）。
3. **删除父节点统一语义**：默认 `cascade_children=false` 时，Service 层在行锁事务内先将直属子节点的 `parent_id` 提升为被删节点的原 `parent_id`（根节点被删时原 `parent_id` 为 `NULL`），再删除目标节点；显式 `cascade_children=true` 时在同事务内按递归子树批量删除；数据库复合外键 `ON DELETE SET NULL (parent_id)` 仅作为绕过接口直接删库时的参照完整性兜底。

### 3.3 多维历史问答组合检索机制

在 `/api/v1/history/qa-pairs` 中，检索以 `assistant` 回复为主驱动表（每条 `assistant` 回复通过严格 `1:1` 约束关联其 `user` 提问）：
- **时间维度**：基于部分索引 `idx_messages_assistant_created (created_at DESC, conversation_id) WHERE role = 'assistant'` 过滤 `[start_time, end_time]` 并排序分页；
- **课程维度**：通过 `conversations.course_id = :course_id` 过滤；
- **知识点维度**：`EXISTS` 子查询匹配 `message_knowledge_points.knowledge_point_id IN (kp_subtree)`（同时检查提问或回复任一侧关联的标签，避免漏检）；
- **关键词维度**：`user_msg.content ILIKE '%kw%' OR assistant_msg.content ILIKE '%kw%'`。其中 `pg_trgm` GIN 索引可加速 $\ge 3$ 字符的英文术语与中文词组（如 `BCNF`、`函数依赖`、`两段锁`）；1~2 字中文短词（如 `索引`、`范式`、`死锁`）无法提取 3-gram，会回退为经课程/时间等维度过滤后的扫描，在个人学习数据量下仍保持毫秒级；
- **收藏维度**：`assistant_msg.is_bookmarked = TRUE OR user_msg.is_bookmarked = TRUE`（由 `idx_messages_bookmarked_created` 辅助）。

### 3.4 薄弱点评估与个性化出题判分机制

1. **薄弱度量化**：全部通过数据库只读视图 `v_knowledge_point_stats` 实时聚合计算，保证“提问频繁但未练习”或“作答正确率低”的知识点排在诊断榜前列（具体计算 SQL 见 [database.md](file:///c:/Users/gabri/Desktop/Athenaeum/26fall/1%E6%95%B0%E6%8D%AE%E5%BA%93%E7%B3%BB%E7%BB%9F%E6%A6%82%E8%AE%BA/project/docs/database.md#L530-L593)）。
2. **结构化出题**：后端向大模型发送 JSON Schema / Structured Output 指令，传入目标知识点名称、描述及该点相关的错误问答/资料摘要，一次生成 `1~5` 道包含 `question_type`、`difficulty`、`stem`、`options`、`standard_answer`、`explanation` 的习题，经 Pydantic 严格校验后批量写入 `exercises` 表。
3. **双轨判分**：
   - `single_choice` 与 `true_false`：后端规范化比对选项字母或布尔值直接客观判分（`100.00` 或 `0.00`），快速准确且不消耗额外 Token；
   - `short_answer`：在线模式调用大模型对照 `standard_answer` 给出 `0~100` 分与评语（`score >= 60` 记 `is_correct = true`）；Mock/离线模式采用关键词覆盖率启发式评分，保证无外部网络时仍可闭环验证。

### 3.5 可测试性与离线 Mock 设计

```python
class LLMProvider(Protocol):
    async def chat_stream(self, messages: list[dict], tools: list[dict] | None = None) -> AsyncIterator[LLMChunk]: ...
    async def chat_json(self, messages: list[dict], schema: dict) -> dict: ...
    async def health_check(self) -> tuple[bool, str]: ...
```

- 当 `LLM_PROVIDER=openai` 且配置了 `LLM_API_KEY` 时启用 `OpenAICompatibleProvider`（基于 `AsyncOpenAI(base_url=..., api_key=...)`），原生支持 DeepSeek、通义千问（DashScope 兼容端点）、SiliconFlow、OpenAI 等服务；
- 当 `LLM_PROVIDER=mock`（或测试套件运行期间），启用 `MockLLMProvider`：能够模拟流式输出带 Markdown 格式的确定性答疑；在第二阶段接入 Agent 后，基于入参中的**当前课程真实知识点列表（含 `id` 与完整路径）**及用户提问动态提取匹配知识点 ID 与工具关键词（绝不硬编码 ID 或课程词），确保不依赖外部付费 Key 即可独立验收全部开发任务。

---

## 4. 数据库与接口设计概览

- **数据库**：共 10 张物理表（`users`、`courses`、`knowledge_points`、`learning_materials`、`material_knowledge_points`、`conversations`、`messages`、`message_knowledge_points`、`exercises`、`attempt_records`）与 1 个统计视图（`v_knowledge_point_stats`）。完整 E-R 图、DDL、索引与 3NF/BCNF 规范化证明见 [database.md](file:///c:/Users/gabri/Desktop/Athenaeum/26fall/1%E6%95%B0%E6%8D%AE%E5%BA%93%E7%B3%BB%E7%BB%9F%E6%A6%82%E8%AE%BA/project/docs/database.md)。
- **API 契约**：所有接口统一挂载于 `/api/v1`，覆盖系统与档案、课程、知识点树、教学资料、答疑会话（含 SSE）、历史多维检索、薄弱点诊断与练习 7 个模块。详细入参、响应结构与错误码见 [api.md](file:///c:/Users/gabri/Desktop/Athenaeum/26fall/1%E6%95%B0%E6%8D%AE%E5%BA%93%E7%B3%BB%E7%BB%9F%E6%A6%82%E8%AE%BA/project/docs/api.md)。

---

## 5. 开发与部署约束

1. **安全基线**：`.env` 禁止提交至版本库（`.gitignore` 忽略），API Key 仅保存在后端；`/api/v1/llm/status` 返回配置信息时仅暴露是否已配置布尔值与掩码提示，绝不回传完整密钥。
2. **数据一致性**：任何创建/删除知识点、修改消息标签、保存作答记录均在数据库事务中执行；禁止前端自行拼接多表写入请求替代原子接口。
3. **测试隔离**：`pytest` 运行时使用独立测试库或回滚事务，严禁污染开发库与示范种子数据。

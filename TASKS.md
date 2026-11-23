# 开发任务拆解与验收计划（TASKS）—— 个人学习助手

> **当前状态**：Phase 0.6 修订版（已按三阶段交付目标重排；严禁虚构已完成项，未跑通迁移与 `pytest` 前不标记 `[x]`）  
> **交付顺序原则**：
> - **Phase 0**：一次性建立完整 10 表 + 1 视图初始 Schema（按 Phase 0.6 约束修正）与底座；
> - **第一交付目标（MVP 核心必做）**：课程管理、知识点树、持久化问答（无 Agent 工具与自动打标）、历史多维检索；
> - **第二交付目标（智能体与资料增强）**：教学资料元数据关联、Agent 只读工具调用、Best-Effort 自动打标、相关学习资料动态推导；
> - **第三交付目标（时间允许再做）**：薄弱点统计诊断、AI 出题、练习判分。  
> **参考依据**：[PRD.md](file:///c:/Users/gabri/Desktop/Athenaeum/26fall/1%E6%95%B0%E6%8D%AE%E5%BA%93%E7%B3%BB%E7%BB%9F%E6%A6%82%E8%AE%BA/project/PRD.md) | [TECH_SPEC.md](file:///c:/Users/gabri/Desktop/Athenaeum/26fall/1%E6%95%B0%E6%8D%AE%E5%BA%93%E7%B3%BB%E7%BB%9F%E6%A6%82%E8%AE%BA/project/TECH_SPEC.md) | [database.md](file:///c:/Users/gabri/Desktop/Athenaeum/26fall/1%E6%95%B0%E6%8D%AE%E5%BA%93%E7%B3%BB%E7%BB%9F%E6%A6%82%E8%AE%BA/project/docs/database.md) | [api.md](file:///c:/Users/gabri/Desktop/Athenaeum/26fall/1%E6%95%B0%E6%8D%AE%E5%BA%93%E7%B3%BB%E7%BB%9F%E6%A6%82%E8%AE%BA/project/docs/api.md)

---

## 总览看板

| 阶段 | 任务编号 | 任务名称 | 核心交付 | 状态 |
| --- | --- | --- | --- | --- |
| Phase 0 | `T01` | 工程骨架、Docker PG 与项目指引建立 | `docker-compose.yml`、FastAPI 骨架、`README.md`、`AGENTS.md`、`/health` | `[~] 待验证` |
| Phase 0 | `T02` | 数据库全量 Schema 迁移、DDL 导出与完整性测试 | 10 表 + 1 视图初始迁移（含 Phase 0.6 约束修正）、`schema.sql`、约束专项 `pytest` | `[~] 待修正并验证` |
| 第一交付目标 | `T03` | 学习者档案、课程与知识点树后端接口 | `/profile`、`/courses`、`/knowledge-points`（全量拓扑 `FOR UPDATE` 行锁 + 防环）+ 单元测试 | `[~] 待修正并验证` |
| 第一交付目标 | `T04` | 基础 LLM 接入、持久化答疑（SSE/同步）与手动打标收藏 | `LLMProvider`/`MockLLMProvider`、`/llm/*`、`/conversations`、三段式短连接 SSE + 单元测试 | `[~] 待修正并验证` |
| 第一交付目标 | `T05` | 历史问答多维组合检索与分面统计后端接口 | `/history/qa-pairs`、`/history/facets`（不含 `daily_counts`）+ 多维检索测试 | `[~] 待验证` |
| 第一交付目标 | `T06` | 前端视觉定稿与 MVP 四大页面联调 | 结合成熟产品参考定稿视觉后，搭建 React+Vite 前端：`/courses`、`/chat`、`/history`、`/settings` | `[ ] 待开始` |
| 第二交付目标 | `T07` | 教学资料元数据 `m:n` 关联与动态推导后端接口 | `/materials` CRUD + 子树筛选 + 消息 `related_materials` 动态推导验证 | `[ ] 待开始` |
| 第二交付目标 | `T08` | Agent 只读工具调用与 Best-Effort 自动打标 | 非流式 Tool-Calling 决策轮 + 流式回答 + 按 ID/完整路径自动打标（失败不回滚） | `[ ] 待开始` |
| 第二交付目标 | `T09` | 前端资料库页面与答疑页工具提示/相关资料联动 | `/courses/:id` 资料表格、`/chat` 实时工具提示与“相关学习资料”展示 | `[ ] 待开始` |
| 第三交付目标 | `T10` | 薄弱点诊断视图、AI 出题与双轨判分后端接口 | `/mastery`、`/exercises/generate`（无冗余 `course_id`）、`/attempts` + 单元测试 | `[ ] 待开始` |
| 第三交付目标 | `T11` | 前端「薄弱点诊断与训练」页面及全链路回归验收 | `/practice` 完整闭环、全量前后端回归测试与实验报告交付核对 | `[ ] 待开始` |

---

## Phase 0：基础设施与数据库落盘

- [ ] **T01：工程目录初始化、PostgreSQL 编排、FastAPI 骨架与仓库指引文件**
  - **独立验收标准**：
    - PostgreSQL 16/18 连通可用（`study_assistant` 开发库与 `study_assistant_test` 测试库就绪）。
    - `uv run pytest tests/test_health.py` 通过，`GET /api/v1/health` 返回 `{"status":"ok","database":"connected",...}`。

- [ ] **T02：数据库全量 Schema（10 表 + 1 视图 + 索引）迁移、DDL 导出与完整性约束专项测试**
  - **前置依赖**：`T01`
  - **Phase 0.6 必须对齐项**：
    1. `knowledge_points` 采用 `UNIQUE NULLS NOT DISTINCT (course_id, parent_id, name)` + 复合外键 `(parent_id, course_id) REFERENCES knowledge_points(id, course_id) ON DELETE SET NULL (parent_id)`；
    2. `messages` 采用 `ck_msg_reply_role` 强制 `user` 不带 `reply_to_message_id`、`assistant` 必须带 `reply_to_message_id`，配合部分唯一索引 `uq_messages_reply_to` 与同会话复合外键 `ON DELETE CASCADE`；
    3. `exercises` 无冗余 `course_id`；`v_knowledge_point_stats` 按每题最近一次作答聚合；
    4. 重新运行 `scripts/export_ddl.py` 更新 `docs/schema.sql`。
  - **独立验收标准**：
    - 在测试库与开发库执行 `uv run alembic upgrade head`（并在测试库验证 `downgrade base` -> `upgrade head`）无报错。
    - `uv run pytest tests/test_database_constraints.py` 全部通过（覆盖同父禁重名/跨父允许同名、跨课父节点拦截、`assistant` 无 `reply_to_message_id` 拦截、`user` 带 `reply_to_message_id` 拦截、跨会话回复拦截、`1:1` 重复回复拦截、单选题选项 `CHECK` 拦截）。

---

## 第一交付目标（MVP 核心必做闭环）

- [ ] **T03：学习者档案、课程 CRUD 与树形知识点管理后端接口**
  - **前置依赖**：`T02`
  - **实现要点**：
    - `/profile`、`/courses`、`/knowledge-points` 全部接口；
    - 知识点的**新增、移动（修改 `parent_id`）、删除**全部在事务开头执行 `SELECT id FROM courses WHERE id = :course_id FOR UPDATE` 加课程行锁；
    - 冲突提示文案对齐“同一父节点下已存在同名知识点”；删除父节点默认提升直属子节点至原 `parent_id`，`cascade_children=true` 递归删子树。
  - **独立验收标准**：`uv run pytest tests/test_courses_and_kps.py` 全部通过（含跨章节同名成功、同父重名 409、多跳防环 400、提升与级联删除验证）。

- [ ] **T04：基础 LLM 接入、三段式短连接 SSE/同步持久化问答与手动打标收藏**
  - **前置依赖**：`T03`
  - **实现要点**：
    - 本阶段**不引入 Agent Tool-Calling 与自动打标**；
    - 严格执行“短事务 1（写 user + 自动标题并关闭 Session）-> 无 DB 连接流式生成 -> 短事务 2（校验目标 `role='user'` 并写 assistant）”流程；
    - 上游异常或客户端断连保留 `user` 消息、不写残缺 `assistant`；支持手动打标（`tag_source='manual'`）与收藏切换。
  - **独立验收标准**：`uv run pytest tests/test_chat_and_history.py` 中问答相关用例全部通过。

- [ ] **T05：历史问答多维组合检索与分面统计后端接口**
  - **前置依赖**：`T04`
  - **实现要点**：
    - `GET /api/v1/history/qa-pairs` 支持课程、知识点（`WITH RECURSIVE` 含子级）、时间范围、关键词（`ILIKE` + `pg_trgm`）、仅看收藏任意组合筛选与分页；
    - `GET /api/v1/history/facets` 返回知识点直接/子树问答计数（不含 `daily_counts`）。
  - **独立验收标准**：`uv run pytest tests/test_chat_and_history.py` 全部通过，验证多标签不重复计数与跨维度组合精度。

- [ ] **T06：前端视觉方向定稿与 MVP 四大页面全链路联调**
  - **前置依赖**：`T05` + 完成成熟产品真实参考调研并由人工确认最终视觉方向
  - **实现要点**：
    - 搭建 React 19 + TypeScript + Vite + Tailwind CSS v4 工程与 `/api` 代理；
    - 完成 `/courses`（含知识点树增删改移动，节点引用使用 ID/完整路径）、`/chat`（流式问答、手动打标、收藏、原对话锚点高亮）、`/history`（多维筛选 + 分面树 + 定位原对话）、`/settings`（档案与模型状态/测试连接）。
  - **独立验收标准**：
    - `pnpm tsc --noEmit && pnpm build` 零错误；
    - 浏览器端完整跑通第一交付目标闭环（建课 -> 建树 -> 流式答疑与手动打标收藏 -> 多维检索并定位原对话）。

> **【里程碑 1 检查点】完成 `T01~T06` 后，课程大作业全部硬性必做功能已 100% 可演示、可测试。**

---

## 第二交付目标（智能体工具调用、自动打标与资料关联）

- [ ] **T07：教学资料元数据 `m:n` 关联与子树筛选后端接口**
  - **前置依赖**：`T05`
  - **实现要点**：`/courses/{id}/materials` CRUD、`material_knowledge_points`（含 `section_note`）同课校验、按知识点子树/类型/关键词筛选；验证 `GET /conversations/{id}` 中 `related_materials` 按 `message_knowledge_points` 动态推导准确。
  - **独立验收标准**：`uv run pytest tests/test_materials.py` 全部通过。

- [ ] **T08：Agent 只读数据库工具调用与 Best-Effort 自动打标**
  - **前置依赖**：`T07`
  - **实现要点**：
    - 封装只读工具 `lookup_course_materials`（每次调用独立短只读 Session）；
    - 采用“非流式 Tool-Calling 决策轮 + 流式最终回答”降低流式参数解析风险（需实测兼容模型服务商行为）；
    - 传入带 `knowledge_point_id` 与完整路径的课程知识点清单，回复落库后 Best-Effort 自动打标（失败/超时不回滚回复）；`MockLLMProvider` 基于入参课程知识点与提问动态匹配。
  - **独立验收标准**：`uv run pytest tests/test_agent_tools.py` 离线通过，实测兼容端点工具调用与降级容错。

- [ ] **T09：前端教学资料库与答疑页实时工具提示/相关学习资料联动**
  - **前置依赖**：`T06`、`T08`
  - **实现要点**：`/courses/:courseId` 右栏资料表与多知识点绑定；`/chat` 展示当次 `agent_context` 实时检索提示，以及回复底部动态推导的“相关学习资料”区域。
  - **独立验收标准**：`pnpm tsc --noEmit && pnpm build` 通过，端到端验证资料登记 -> 答疑检索 -> 修改标签后相关学习资料实时更新。

---

## 第三交付目标（时间允许再做：薄弱点统计、AI 出题与判分）

- [ ] **T10：薄弱点诊断视图、AI 出题与双轨判分后端接口**
  - **前置依赖**：`T08`
  - **实现要点**：`/courses/{id}/mastery`（查询 `v_knowledge_point_stats`）、`/courses/{id}/exercises/generate` 与 `GET /exercises`（经 `JOIN knowledge_points` 按课程过滤）、`/exercises/{id}/attempts` 客观/主观双轨判分。
  - **独立验收标准**：`uv run pytest tests/test_practice.py` 通过。

- [ ] **T11：前端「薄弱点诊断与训练」页面及全链路回归验收**
  - **前置依赖**：`T09`、`T10`
  - **实现要点**：完成 `/practice` 薄弱度榜单、出题配置与交互式作答解析；运行全量 `pytest`、前端构建与 `seed_demo_data.py` / `export_ddl.py` 核对实验报告材料。
  - **独立验收标准**：前后端全量测试 100% 通过，完整演示链路无阻断。

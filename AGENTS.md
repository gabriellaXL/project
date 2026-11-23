# AGENTS.md — 项目全局编码规范

1. **架构边界**
   - 前后端严格分离：前端仅通过 `/api/v1` 访问后端，禁止在浏览器保存大模型 API Key。
   - 不引入 LangChain / LangGraph、向量数据库或外部全文搜索引擎。
2. **数据库与一致性规范（Phase 0.6 决议）**
   - `exercises` 表不存冗余 `course_id`，按 `knowledge_point_id -> courses` 关联。
   - `knowledge_points` 使用复合外键 `(parent_id, course_id) REFERENCES knowledge_points(id, course_id) ON DELETE SET NULL (parent_id)` 防止跨课建树；树拓扑变更前必须 `SELECT id FROM courses WHERE id = :course_id FOR UPDATE` 加课程行锁，再用 `WITH RECURSIVE` 防环。
   - `messages` 回复关系为严格 `1:1`（部分唯一索引 `uq_messages_reply_to` + `ck_msg_reply_role` + 同会话复合外键），目标消息 `role='user'` 由 Service 层事务校验。
   - `related_materials` 由 `message_knowledge_points` 动态推导，前端统一展示“相关学习资料”。
3. **测试隔离**
   - 所有 `pytest` 必须连接 `TEST_DATABASE_URL`，严禁污染开发库。

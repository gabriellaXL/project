# backend/AGENTS.md — 后端与数据库访问规范

1. **分层职责**
   - `app/api/`：仅负责入参校验、调用 Service 与 HTTP/SSE 封装，禁止直接写 SQL。
   - `app/services/`：负责数据库事务提交/回滚、唯一约束冲突转 `409 CONFLICT`、业务校验转 `400 BAD_REQUEST` / `404 NOT_FOUND`。
   - `app/llm/`：严格无状态；禁止直接写库。
2. **SSE 流式连接与 DB Session 生命周期**
   - **禁止**把路由级 `Depends(get_db)` 的长生命周期 Session 传入 `StreamingResponse` 生成器。
   - SSE 生成器内部必须使用短生命周期独立 Session：短事务 1（落库 user 消息 + 首轮自动截取标题）-> 关闭 Session -> 纯流式调用 LLM -> 短事务 2（落库 assistant 消息）-> 关闭 Session。
   - 模型失败或客户端断连时保留已提交的 `user` 消息，不写入半截 `assistant` 脏数据。
3. **统一错误响应格式**
   - 全部错误返回 `{"error": {"code": "...", "message": "...", "details": ...}}`。

# 前后端 API 接口设计文档 —— 个人学习助手

> **文档状态**：Phase 0.6 修订版（已对齐三阶段交付顺序与设计审查决议）  
> **接口前缀**：`/api/v1`  
> **关联文档**：[database.md](file:///c:/Users/gabri/Desktop/Athenaeum/26fall/1%E6%95%B0%E6%8D%AE%E5%BA%93%E7%B3%BB%E7%BB%9F%E6%A6%82%E8%AE%BA/project/docs/database.md) | [TECH_SPEC.md](file:///c:/Users/gabri/Desktop/Athenaeum/26fall/1%E6%95%B0%E6%8D%AE%E5%BA%93%E7%B3%BB%E7%BB%9F%E6%A6%82%E8%AE%BA/project/TECH_SPEC.md)

---

## 1. 接口通用规范

### 1.1 协议与编码约定
- **数据格式**：请求与常规响应均使用 `application/json; charset=utf-8`；流式答疑接口在 `stream=true` 时返回 `text/event-stream; charset=utf-8`。
- **时间格式**：统一采用带时区的 ISO 8601 字符串（如 `2026-11-18T14:20:00+08:00`）。
- **单用户模式说明**：所有接口默认作用域为系统预置的本地学习者 `user_id = 1`，无需携带 `Authorization` Header。

### 1.2 统一分页格式
列表查询接口支持 Query 参数 `page`（从 `1` 开始，默认 `1`）和 `page_size`（默认 `20`，最大 `100`），响应统一包络如下：

```json
{
  "items": [],
  "total": 42,
  "page": 1,
  "page_size": 20
}
```

### 1.3 统一错误格式与状态码映射

```json
{
  "error": {
    "code": "CONFLICT",
    "message": "同一学期下已存在同名课程《数据库系统概论》",
    "details": null
  }
}
```

| HTTP 状态码 | 内部 `error.code` | 典型触发场景 |
| --- | --- | --- |
| `400` | `BAD_REQUEST` | 业务规则不合法（如将知识点的父节点设为自己或其子孙节点形成环路） |
| `404` | `NOT_FOUND` | 目标课程、知识点、资料、会话、消息或习题不存在 |
| `409` | `CONFLICT` | 触发数据库 `UNIQUE` 唯一约束（如重复课程名、同一父节点下重复知识点名） |
| `422` | `VALIDATION_ERROR` | Pydantic 入参校验失败（如必填字段为空、难度超出 `1~3`） |
| `502` | `LLM_UPSTREAM_ERROR` | 外部兼容 OpenAI 接口超时、鉴权失败或返回无法解析的异常载荷 |

---

## 2. 模块 1：系统健康、学习者档案与模型状态

### 2.1 `GET /api/v1/health`
检查后端服务与 PostgreSQL 数据库连通性。

**响应示例（200）**：
```json
{
  "status": "ok",
  "database": "connected",
  "llm_provider": "openai"
}
```

### 2.2 `GET /api/v1/profile` 与 `PUT /api/v1/profile`
读取或更新默认学习者（`id = 1`）的个人档案与答疑偏好提示词。

**`PUT /api/v1/profile` 请求体**：
```json
{
  "display_name": "张同学",
  "major": "计算机科学与技术",
  "persona_prompt": "请尽量结合关系代数和经典教材案例解释，避免只给空泛结论。"
}
```

**响应示例（200）**：
```json
{
  "id": 1,
  "username": "local_learner",
  "display_name": "张同学",
  "major": "计算机科学与技术",
  "persona_prompt": "请尽量结合关系代数和经典教材案例解释，避免只给空泛结论。",
  "updated_at": "2026-11-18T21:30:00+08:00"
}
```

### 2.3 `GET /api/v1/llm/status` 与 `POST /api/v1/llm/test`
- `GET /api/v1/llm/status`：返回脱敏后的后端模型配置状态（绝不返回完整 API Key）。
- `POST /api/v1/llm/test`：触发一次极简模型连通测试。

**`GET /api/v1/llm/status` 响应示例（200）**：
```json
{
  "provider": "openai",
  "model": "deepseek-chat",
  "base_url": "https://api.deepseek.com/v1",
  "api_key_configured": true,
  "api_key_masked": "sk-****8a9f"
}
```

**`POST /api/v1/llm/test` 响应示例（200）**：
```json
{
  "ok": true,
  "provider": "openai",
  "model": "deepseek-chat",
  "latency_ms": 642,
  "message": "连接成功"
}
```

---

## 3. 模块 2：课程管理（Courses）

| 方法 | 路径 | 说明 |
| --- | --- | --- |
| `GET` | `/api/v1/courses` | 获取课程列表（附带知识点数、资料数、会话数聚合计数） |
| `POST` | `/api/v1/courses` | 创建课程 |
| `GET` | `/api/v1/courses/{course_id}` | 获取单门课程详情 |
| `PUT` | `/api/v1/courses/{course_id}` | 更新课程信息 |
| `DELETE` | `/api/v1/courses/{course_id}` | 删除课程（数据库级联删除其知识点、资料、会话、题库） |

**`POST /api/v1/courses` 请求体**：
```json
{
  "name": "数据库系统概论",
  "code": "CS302",
  "semester": "2026秋",
  "instructor": "王教授",
  "description": "学习关系模型、SQL、关系规范化、事务与并发控制。"
}
```

**`GET /api/v1/courses` 响应示例（200）**：
```json
{
  "items": [
    {
      "id": 1,
      "name": "数据库系统概论",
      "code": "CS302",
      "semester": "2026秋",
      "instructor": "王教授",
      "description": "学习关系模型、SQL、关系规范化、事务与并发控制。",
      "knowledge_point_count": 18,
      "material_count": 6,
      "conversation_count": 4,
      "created_at": "2026-11-18T10:00:00+08:00",
      "updated_at": "2026-11-18T10:00:00+08:00"
    }
  ],
  "total": 1,
  "page": 1,
  "page_size": 20
}
```

---

## 4. 模块 3：章节知识点管理（Knowledge Points）

| 方法 | 路径 | 说明 |
| --- | --- | --- |
| `GET` | `/api/v1/courses/{course_id}/knowledge-points` | 获取课程知识点；支持 `?format=tree`（默认，嵌套 `children`）或 `?format=flat` |
| `POST` | `/api/v1/courses/{course_id}/knowledge-points` | 新增知识点节点（加课程行锁 `FOR UPDATE`；同父节点下禁重名，允许跨章节同名） |
| `PUT` | `/api/v1/knowledge-points/{kp_id}` | 修改知识点（加课程行锁 `FOR UPDATE`，后端校验跨课归属与 `WITH RECURSIVE` 防环） |
| `DELETE` | `/api/v1/knowledge-points/{kp_id}` | 删除知识点（加课程行锁 `FOR UPDATE`）；`?cascade_children=false`（默认）将直属子节点 `parent_id` 提升为被删节点的原 `parent_id`（根节点则为 `NULL`）；`?cascade_children=true` 递归删除整棵子树 |

> **命名与引用规范**：因数据库采用 `UNIQUE NULLS NOT DISTINCT (course_id, parent_id, name)` 允许不同章节存在同名知识点，前端展示、选择及后续 Agent 自动打标均必须通过 `knowledge_point_id` 或完整路径标识节点，禁止仅靠 `name` 匹配。

**`POST /api/v1/courses/{course_id}/knowledge-points` 请求体**：
```json
{
  "parent_id": 6,
  "name": "BCNF范式",
  "chapter_code": "Ch6.2.3",
  "description": "每一个决定因素都包含码的关系模式。",
  "importance_level": 5,
  "sort_order": 3
}
```

**`GET /api/v1/courses/{course_id}/knowledge-points?format=tree` 响应示例（200）**：
```json
{
  "course_id": 1,
  "items": [
    {
      "id": 6,
      "course_id": 1,
      "parent_id": null,
      "name": "第6章 关系数据理论",
      "chapter_code": "Ch6",
      "description": "函数依赖与规范化理论",
      "importance_level": 5,
      "sort_order": 6,
      "children": [
        {
          "id": 11,
          "course_id": 1,
          "parent_id": 6,
          "name": "BCNF范式",
          "chapter_code": "Ch6.2.3",
          "description": "每一个决定因素都包含码的关系模式。",
          "importance_level": 5,
          "sort_order": 3,
          "children": []
        }
      ]
    }
  ]
}
```

---

## 5. 模块 4：教学资料元数据管理（Learning Materials）

| 方法 | 路径 | 说明 |
| --- | --- | --- |
| `GET` | `/api/v1/courses/{course_id}/materials` | 分页查询资料，支持 `knowledge_point_id`、`include_children=true`、`material_type`、`keyword` |
| `POST` | `/api/v1/courses/{course_id}/materials` | 录入资料元数据并关联知识点（`m:n`） |
| `PUT` | `/api/v1/materials/{material_id}` | 更新资料元数据及关联的知识点链接列表 |
| `DELETE` | `/api/v1/materials/{material_id}` | 删除资料元数据 |

**`POST /api/v1/courses/{course_id}/materials` 请求体**：
```json
{
  "title": "第6章 关系数据理论课件",
  "material_type": "ppt",
  "location_hint": "课程网盘/Ch06_关系规范化.pdf",
  "summary": "详细讲解函数依赖公理系统、1NF到BCNF的判别与模式分解算法。",
  "knowledge_point_links": [
    { "knowledge_point_id": 6, "section_note": "PPT P1-P45" },
    { "knowledge_point_id": 11, "section_note": "PPT P28-P36" }
  ]
}
```

**响应示例（201 / 200）**：
```json
{
  "id": 3,
  "course_id": 1,
  "title": "第6章 关系数据理论课件",
  "material_type": "ppt",
  "location_hint": "课程网盘/Ch06_关系规范化.pdf",
  "summary": "详细讲解函数依赖公理系统、1NF到BCNF的判别与模式分解算法。",
  "knowledge_points": [
    {
      "knowledge_point_id": 6,
      "name": "第6章 关系数据理论",
      "chapter_code": "Ch6",
      "section_note": "PPT P1-P45"
    },
    {
      "knowledge_point_id": 11,
      "name": "BCNF范式",
      "chapter_code": "Ch6.2.3",
      "section_note": "PPT P28-P36"
    }
  ],
  "created_at": "2026-11-18T11:00:00+08:00",
  "updated_at": "2026-11-18T11:00:00+08:00"
}
```

---

## 6. 模块 5：答疑会话与智能体对话（Conversations & Messages）

| 方法 | 路径 | 说明 |
| --- | --- | --- |
| `GET` | `/api/v1/conversations` | 会话列表，支持 `?course_id=`，按 `last_message_at DESC` 排序 |
| `POST` | `/api/v1/conversations` | 新建课程答疑会话 |
| `GET` | `/api/v1/conversations/{conversation_id}` | 获取会话详情与消息列表（每条 `assistant` 消息附带知识点标签及关联资料提示） |
| `PATCH` | `/api/v1/conversations/{conversation_id}` | 修改会话标题 |
| `DELETE` | `/api/v1/conversations/{conversation_id}` | 删除会话（级联删除消息） |
| `POST` | `/api/v1/conversations/{conversation_id}/messages` | 发送学习提问并触发智能体答疑（支持 `stream: true\|false`） |
| `PUT` | `/api/v1/messages/{message_id}/knowledge-points` | 手动覆盖某条消息关联的知识点列表（`tag_source='manual'`） |
| `PATCH` | `/api/v1/messages/{message_id}/bookmark` | 切换收藏状态 |

### 6.1 发送答疑消息：`POST /api/v1/conversations/{conversation_id}/messages`

**请求体**：
```json
{
  "content": "为什么满足 3NF 的关系模式还会出现插入和删除异常？请结合 BCNF 举例说明。",
  "stream": true
}
```

#### 模式 A：流式响应（`stream: true`，`Content-Type: text/event-stream`）
服务端按顺序发出以下命名 SSE 事件（每条为 `event: <name>\ndata: <json>\n\n`）：

1. **`event: user_message`**（短事务 1 落库后立即推送；若首轮触发自动截取标题，附带最新 `conversation_title`）：
   ```json
   {
     "id": 101,
     "conversation_id": 4,
     "conversation_title": "为什么满足 3NF 的关系模式还会出现插入和删除异常…",
     "role": "user",
     "content": "为什么满足 3NF 的关系模式还会出现插入和删除异常？请结合 BCNF 举例说明。",
     "created_at": "2026-11-18T14:20:00+08:00"
   }
   ```
2. **`event: agent_context`**（**第二交付目标能力**：仅当智能体在当次生成时调用只读工具命中资料时推送，作为实时检索提示，不持久化为历史引用快照）：
   ```json
   {
     "matched_materials": [
       {
         "material_id": 3,
         "title": "第6章 关系数据理论课件",
         "material_type": "ppt",
         "location_hint": "课程网盘/Ch06_关系规范化.pdf",
         "section_note": "PPT P28-P36"
       }
     ]
   }
   ```
3. **`event: delta`**（增量正文块，可多次发出；期间不持有任何数据库连接）：
   ```json
   { "text": "3NF 消除了非主属性对码的部分和传递依赖，但" }
   ```
4. **`event: done`**（短事务 2 落库完整回复后推送；第一阶段 `knowledge_points` 与 `related_materials` 初始为空数组，第二阶段自动打标采用 Best-Effort 降级，`related_materials` 统一由 `message_knowledge_points` 动态推导，前端展示文案为“相关学习资料”）：
   ```json
   {
     "assistant_message": {
       "id": 102,
       "conversation_id": 4,
       "role": "assistant",
       "reply_to_message_id": 101,
       "content": "3NF 消除了非主属性对码的部分和传递依赖，但仍可能存在**主属性对候选码**的局部或传递依赖……",
       "is_bookmarked": false,
       "model_name": "deepseek-chat",
       "knowledge_points": [
         { "knowledge_point_id": 10, "name": "3NF范式", "chapter_code": "Ch6.2.2", "tag_source": "agent" },
         { "knowledge_point_id": 11, "name": "BCNF范式", "chapter_code": "Ch6.2.3", "tag_source": "agent" }
       ],
       "related_materials": [
         {
           "material_id": 3,
           "title": "第6章 关系数据理论课件",
           "material_type": "ppt",
           "location_hint": "课程网盘/Ch06_关系规范化.pdf",
           "section_note": "PPT P28-P36"
         }
       ],
       "created_at": "2026-11-18T14:20:04+08:00"
     }
   }
   ```
5. **`event: error`**（当下游模型异常时推送）：
   ```json
   { "code": "LLM_UPSTREAM_ERROR", "message": "模型服务请求超时，请检查设置页连通性后重试。" }
   ```

#### 模式 B：同步响应（`stream: false`，`Content-Type: application/json`）
HTTP `200`，直接返回包含 `conversation_title`、`user_message`、`assistant_message`（第二阶段可选附带 `matched_materials`）的完整 JSON 对象，便于脚本与自动化接口测试调用。

### 6.2 手动修改知识点标签与收藏
- **`PUT /api/v1/messages/{message_id}/knowledge-points`**  
  请求体：`{ "knowledge_point_ids": [6, 11] }`（后端校验全部 ID 归属于该消息所在课程，事务内替换关联记录并将 `tag_source` 置为 `'manual'`）。
- **`PATCH /api/v1/messages/{message_id}/bookmark`**  
  请求体：`{ "is_bookmarked": true }`。

---

## 7. 模块 6：历史问答多维梳理检索（History Retrieval）

### 7.1 `GET /api/v1/history/qa-pairs`
按多维度组合检索历史问答对。

**Query 参数**：
- `course_id`（可选，整型）
- `knowledge_point_id`（可选，整型；需配合 `course_id` 或由后端自动查出所属课程）
- `include_children`（布尔，默认 `true`：是否使用 `WITH RECURSIVE` 递归包含全部子孙知识点）
- `keyword`（可选，字符串：在提问或回答内容中模糊匹配）
- `start_time` / `end_time`（可选，ISO 8601 时间）
- `bookmarked_only`（布尔，默认 `false`）
- `page`（默认 `1`），`page_size`（默认 `20`）

**响应示例（200）**：
```json
{
  "items": [
    {
      "conversation_id": 4,
      "conversation_title": "关于 3NF 与 BCNF 异常的探讨",
      "course_id": 1,
      "course_name": "数据库系统概论",
      "question_message": {
        "id": 101,
        "content": "为什么满足 3NF 的关系模式还会出现插入和删除异常？请结合 BCNF 举例说明。",
        "created_at": "2026-11-18T14:20:00+08:00"
      },
      "answer_message": {
        "id": 102,
        "content": "3NF 消除了非主属性对码的部分和传递依赖，但仍可能存在主属性对候选码的……",
        "is_bookmarked": true,
        "created_at": "2026-11-18T14:20:04+08:00"
      },
      "knowledge_points": [
        { "knowledge_point_id": 10, "name": "3NF范式", "chapter_code": "Ch6.2.2", "tag_source": "agent" },
        { "knowledge_point_id": 11, "name": "BCNF范式", "chapter_code": "Ch6.2.3", "tag_source": "agent" }
      ]
    }
  ],
  "total": 1,
  "page": 1,
  "page_size": 20
}
```

### 7.2 `GET /api/v1/history/facets`
获取历史问答梳理侧边栏所需的知识点分面统计（各知识点的直接与子树命中问答计数；不包含前端无消费方的按日统计）。

**Query 参数**：`course_id`（可选）。

**响应示例（200）**：
```json
{
  "knowledge_point_counts": [
    { "knowledge_point_id": 6, "parent_id": null, "chapter_code": "Ch6", "name": "第6章 关系数据理论", "direct_qa_count": 1, "subtree_qa_count": 5 },
    { "knowledge_point_id": 11, "parent_id": 6, "chapter_code": "Ch6.2.3", "name": "BCNF范式", "direct_qa_count": 3, "subtree_qa_count": 3 }
  ]
}
```

---

## 8. 模块 7：薄弱点诊断与个性化训练（Mastery & Practice）

### 8.1 `GET /api/v1/courses/{course_id}/mastery`
查询数据库视图 `v_knowledge_point_stats`，按 `weakness_score DESC` 返回课程下各知识点薄弱度诊断榜单。

**响应示例（200）**：
```json
{
  "course_id": 1,
  "items": [
    {
      "knowledge_point_id": 11,
      "parent_id": 6,
      "chapter_code": "Ch6.2.3",
      "knowledge_point_name": "BCNF范式",
      "importance_level": 5,
      "qa_count": 4,
      "material_count": 2,
      "exercise_count": 3,
      "attempt_count": 4,
      "correct_count": 1,
      "accuracy_rate": 25.0,
      "weakness_score": 76.5
    }
  ]
}
```

### 8.2 `POST /api/v1/courses/{course_id}/exercises/generate`
围绕指定知识点调用大模型自动生成练习题并持久化。

**请求体**：
```json
{
  "knowledge_point_ids": [11],
  "question_types": ["single_choice", "true_false"],
  "difficulty": 2,
  "count": 2,
  "source_conversation_id": 4
}
```

**响应示例（201）**：
```json
{
  "items": [
    {
      "id": 15,
      "course_id": 1,
      "knowledge_point_id": 11,
      "knowledge_point_name": "BCNF范式",
      "source_conversation_id": 4,
      "question_type": "single_choice",
      "difficulty": 2,
      "stem": "下列关于 BCNF 与 3NF 关系的说法中，正确的是哪一项？",
      "options": [
        { "key": "A", "text": "满足 3NF 的关系模式必然满足 BCNF" },
        { "key": "B", "text": "满足 BCNF 的关系模式必然满足 3NF" },
        { "key": "C", "text": "若所有属性都是主属性，则一定不满足 BCNF" },
        { "key": "D", "text": "消除非主属性传递依赖即可达到 BCNF" }
      ],
      "created_at": "2026-11-18T15:00:00+08:00"
    }
  ]
}
```
> 注：为避免答题时前端提前泄露答案，列表/生成接口默认不直接返回 `standard_answer` 与 `explanation`（或仅通过提交判分后及复盘详情返回）。

### 8.3 `GET /api/v1/courses/{course_id}/exercises`
查询课程题库（后台通过 `exercises JOIN knowledge_points` 按 `course_id` 过滤，不依赖冗余 `exercises.course_id` 列），支持参数 `knowledge_point_id`、`question_type`、`unpracticed_only`、`wrong_only`、`page`、`page_size`。

### 8.4 `POST /api/v1/exercises/{exercise_id}/attempts`
提交作答并获取实时判分结果。

**请求体**：
```json
{
  "user_answer": "B",
  "time_spent_sec": 28
}
```

**响应示例（201）**：
```json
{
  "attempt_id": 22,
  "exercise_id": 15,
  "user_answer": "B",
  "is_correct": true,
  "score": 100.0,
  "standard_answer": "B",
  "explanation": "BCNF 要求每一个非平凡函数依赖的决定因素都包含码，强于 3NF。",
  "ai_feedback": "回答正确！",
  "attempted_at": "2026-11-18T15:02:10+08:00"
}
```

### 8.5 `GET /api/v1/exercises/{exercise_id}/attempts`
查询单道题目历史作答流水（按 `attempted_at DESC` 排序），包含 `standard_answer` 与 `explanation` 供错题复盘。

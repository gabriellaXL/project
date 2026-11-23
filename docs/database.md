# 数据库详细设计说明书 —— 个人学习助手

> **文档状态**：Phase 0.6 修订版（已对齐设计审查决议与严谨范式分析）  
> **目标 DBMS**：PostgreSQL 16（字符集 UTF-8，启用官方内置 `pg_trgm` 扩展）  
> **理论依据**：王珊、萨师煊《数据库系统概论》（概念模型 E-R 图 -> 逻辑关系模式 -> 物理设计与规范化评判）

---

## 1. 概念结构设计（教材标准 E-R 模型）

### 1.1 实体型清单（共 8 个核心实体）

| 序号 | 实体中文名 | 英文实体名 | 对应物理表 | 主码（Key） | 核心描述属性 |
| --- | --- | --- | --- | --- | --- |
| 1 | 学习者 | User | `users` | `id` | `username`, `display_name`, `major`, `persona_prompt` |
| 2 | 课程 | Course | `courses` | `id` | `name`, `code`, `semester`, `instructor`, `description` |
| 3 | 知识点 | KnowledgePoint | `knowledge_points` | `id` | `name`, `chapter_code`, `description`, `importance_level`, `sort_order` |
| 4 | 教学资料 | LearningMaterial | `learning_materials` | `id` | `title`, `material_type`, `location_hint`, `summary` |
| 5 | 答疑会话 | Conversation | `conversations` | `id` | `title`, `last_message_at` |
| 6 | 对话消息 | Message | `messages` | `id` | `role`, `content`, `is_bookmarked`, `model_name`, `created_at` |
| 7 | 练习题 | Exercise | `exercises` | `id` | `question_type`, `difficulty`, `stem`, `options_json`, `standard_answer`, `explanation` |
| 8 | 作答记录 | AttemptRecord | `attempt_records` | `id` | `user_answer`, `is_correct`, `score`, `ai_feedback`, `time_spent_sec`, `attempted_at` |

### 1.2 实体间联系及基数分析

本设计覆盖了关系数据库教学中的一元自联系、二元 `1:n` 联系及带联系属性的二元 `m:n` 联系：

1. **一元自联系**：
   - `知识点` —〈包含下级〉→ `知识点`（`1:n`）：实现课程、章、节、具体考点的多层树状目录结构。
   - `对话消息` —〈回复〉→ `对话消息`（`1:1`）：将 `assistant` 回复与其对应的 `user` 提问精确配对，便于历史问答对展示与检索。
2. **二元 `1:n` 联系**：
   - `学习者` —〈修读〉→ `课程`（`1:n`）
   - `课程` —〈包含大纲〉→ `知识点`（`1:n`）
   - `课程` —〈归属资料〉→ `教学资料`（`1:n`）
   - `学习者` —〈发起〉→ `答疑会话`（`1:n`），`课程` —〈围绕开展〉→ `答疑会话`（`1:n`）
   - `答疑会话` —〈容纳〉→ `对话消息`（`1:n`）
   - `知识点` —〈考察〉→ `练习题`（`1:n`，练习题经知识点归属课程，不冗余存 `course_id`），`答疑会话` —〈衍生出题〉→ `练习题`（`1:n`，可选外键，记录题目是否源自某次答疑）
   - `学习者` —〈作答〉→ `作答记录`（`1:n`），`练习题` —〈被练习〉→ `作答记录`（`1:n`）
3. **带联系属性的二元 `m:n` 联系**：
   - `教学资料` —〈涵盖知识点〉— `知识点`（`m:n`）：带有联系属性 **`section_note`**（记录该资料在对应知识点处的具体章节页码，如 `PPT P18-P26`）。
   - `对话消息` —〈涉及知识点〉— `知识点`（`m:n`）：带有联系属性 **`tag_source`**（区分该标签由智能体自动识别 `agent` 还是学生人工修订 `manual`）。

### 1.3 教材 Chen 氏风格全局概念 E-R 图

> 图例约定（贴近《数据库系统概论》教材表示法）：矩形表示**实体型**，菱形表示**联系**，圆角节点表示**代表性属性或联系属性**，连线标注基数 `1`、`n`、`m`。

```mermaid
flowchart TD
    E_User["学习者 (User)"]
    E_Course["课程 (Course)"]
    E_KP["知识点 (KnowledgePoint)"]
    E_Mat["教学资料 (LearningMaterial)"]
    E_Conv["答疑会话 (Conversation)"]
    E_Msg["对话消息 (Message)"]
    E_Ex["练习题 (Exercise)"]
    E_Att["作答记录 (AttemptRecord)"]

    R_Study{"修读"}
    R_HasKP{"包含大纲"}
    R_KPChild{"包含下级"}
    R_HasMat{"归属资料"}
    R_MatKP{"涵盖知识点"}
    R_Start{"发起"}
    R_InCourse{"围绕开展"}
    R_Contains{"容纳"}
    R_Reply{"回复"}
    R_MsgKP{"涉及知识点"}
    R_Exam{"考察"}
    R_Derive{"衍生出题"}
    R_Do{"作答"}
    R_Tested{"被练习"}

    A_SectionNote(["联系属性: section_note"])
    A_TagSource(["联系属性: tag_source"])
    A_UserKey(["主码: id / 专业 / 偏好提示词"])
    A_CourseKey(["主码: id / 课程名 / 学期"])
    A_KPKey(["主码: id / 名称 / 重要度"])
    A_MatKey(["主码: id / 类型 / 位置提示"])
    A_MsgKey(["主码: id / 角色 / 正文 / 收藏"])
    A_ExKey(["主码: id / 题型 / 题干 / 答案"])
    A_AttKey(["主码: id / 得分 / 正误 / 耗时"])

    E_User --- A_UserKey
    E_Course --- A_CourseKey
    E_KP --- A_KPKey
    E_Mat --- A_MatKey
    E_Msg --- A_MsgKey
    E_Ex --- A_ExKey
    E_Att --- A_AttKey

    E_User -->|"1"| R_Study -->|"n"| E_Course
    E_Course -->|"1"| R_HasKP -->|"n"| E_KP
    E_KP -->|"1 (父)"| R_KPChild -->|"n (子)"| E_KP
    E_Course -->|"1"| R_HasMat -->|"n"| E_Mat

    E_Mat ---|"m"| R_MatKP ---|"n"| E_KP
    R_MatKP --- A_SectionNote

    E_User -->|"1"| R_Start -->|"n"| E_Conv
    E_Course -->|"1"| R_InCourse -->|"n"| E_Conv
    E_Conv -->|"1"| R_Contains -->|"n"| E_Msg
    E_Msg -->|"1 (提问)"| R_Reply -->|"1 (回复)"| E_Msg

    E_Msg ---|"m"| R_MsgKP ---|"n"| E_KP
    R_MsgKP --- A_TagSource

    E_KP -->|"1"| R_Exam -->|"n"| E_Ex
    E_Conv -->|"1"| R_Derive -->|"n"| E_Ex
    E_User -->|"1"| R_Do -->|"n"| E_Att
    E_Ex -->|"1"| R_Tested -->|"n"| E_Att
```

### 1.4 物理表关系图（ER Diagram）

```mermaid
erDiagram
    users ||--o{ courses : "owns (1:n)"
    users ||--o{ conversations : "starts (1:n)"
    users ||--o{ attempt_records : "submits (1:n)"
    courses ||--o{ knowledge_points : "defines (1:n)"
    courses ||--o{ learning_materials : "collects (1:n)"
    courses ||--o{ conversations : "scopes (1:n)"
    knowledge_points o|--o{ knowledge_points : "parent_id (1:n)"
    learning_materials ||--o{ material_knowledge_points : "m:n"
    knowledge_points ||--o{ material_knowledge_points : "m:n"
    conversations ||--o{ messages : "holds (1:n)"
    conversations o|--o{ exercises : "derives (1:n)"
    messages o|--o| messages : "reply_to_message_id (1:1)"
    messages ||--o{ message_knowledge_points : "m:n"
    knowledge_points ||--o{ message_knowledge_points : "m:n"
    knowledge_points ||--o{ exercises : "assesses (1:n)"
    exercises ||--o{ attempt_records : "recorded_in (1:n)"

    users {
        bigint id PK
        varchar username UK
        varchar display_name
        varchar major
        text persona_prompt
    }
    courses {
        bigint id PK
        bigint user_id FK
        varchar name
        varchar code
        varchar semester
    }
    knowledge_points {
        bigint id PK
        bigint course_id FK
        bigint parent_id FK
        varchar name
        varchar chapter_code
        smallint importance_level
    }
    learning_materials {
        bigint id PK
        bigint course_id FK
        varchar title
        varchar material_type
        varchar location_hint
    }
    material_knowledge_points {
        bigint material_id PK,FK
        bigint knowledge_point_id PK,FK
        varchar section_note
    }
    conversations {
        bigint id PK
        bigint user_id FK
        bigint course_id FK
        varchar title
        timestamptz last_message_at
    }
    messages {
        bigint id PK
        bigint conversation_id FK
        bigint reply_to_message_id FK
        varchar role
        text content
        boolean is_bookmarked
    }
    message_knowledge_points {
        bigint message_id PK,FK
        bigint knowledge_point_id PK,FK
        varchar tag_source
    }
    exercises {
        bigint id PK
        bigint knowledge_point_id FK
        bigint source_conversation_id FK
        varchar question_type
        smallint difficulty
        jsonb options_json
    }
    attempt_records {
        bigint id PK
        bigint user_id FK
        bigint exercise_id FK
        boolean is_correct
        numeric score
    }
```

---

## 2. 逻辑结构设计（关系模式转换）

按《数据库系统概论》E-R 模型向关系模型转换规则：
- 8 个实体型直接转换为 8 个关系模式；
- 全部 `1:n` 联系合并入 `n` 端实体模式中（添加外码）；
- 2 个 `m:n` 联系（〈涵盖知识点〉、〈涉及知识点〉）分别转换为独立关系模式，其主码为两端实体主码的组合，并包含各自联系属性。

最终得到 **10 个关系模式**（下划线标示主码 PK，`#` 标示外码 FK）：

1. **学习者** `users` (`<u>id</u>`, `username`, `display_name`, `major`, `persona_prompt`, `created_at`, `updated_at`)
2. **课程** `courses` (`<u>id</u>`, `user_id#`, `name`, `code`, `semester`, `instructor`, `description`, `created_at`, `updated_at`)
3. **知识点** `knowledge_points` (`<u>id</u>`, `course_id#`, `parent_id#`, `name`, `chapter_code`, `description`, `importance_level`, `sort_order`, `created_at`, `updated_at`)
4. **教学资料** `learning_materials` (`<u>id</u>`, `course_id#`, `title`, `material_type`, `location_hint`, `summary`, `created_at`, `updated_at`)
5. **资料-知识点关联** `material_knowledge_points` (`<u>material_id#</u>`, `<u>knowledge_point_id#</u>`, `section_note`, `created_at`)
6. **答疑会话** `conversations` (`<u>id</u>`, `user_id#`, `course_id#`, `title`, `last_message_at`, `created_at`, `updated_at`)
7. **对话消息** `messages` (`<u>id</u>`, `conversation_id#`, `role`, `content`, `reply_to_message_id#`, `is_bookmarked`, `model_name`, `created_at`)
8. **消息-知识点关联** `message_knowledge_points` (`<u>message_id#</u>`, `<u>knowledge_point_id#</u>`, `tag_source`, `created_at`)
9. **练习题** `exercises` (`<u>id</u>`, `knowledge_point_id#`, `source_conversation_id#`, `question_type`, `difficulty`, `stem`, `options_json`, `standard_answer`, `explanation`, `created_at`)
10. **作答记录** `attempt_records` (`<u>id</u>`, `user_id#`, `exercise_id#`, `user_answer`, `is_correct`, `score`, `ai_feedback`, `time_spent_sec`, `attempted_at`)

---

## 3. 物理结构设计与数据字典

### 3.1 参照完整性删除策略说明

| 外键关系 | 删除策略 | 业务原因 |
| --- | --- | --- |
| `courses.user_id` -> `users.id` | `ON DELETE CASCADE` | 学习者注销或清理测试用户时清理其名下课程 |
| `knowledge_points.course_id` -> `courses.id` | `ON DELETE CASCADE` | 删除课程时级联清理该课程全部知识点、资料、会话与题库 |
| `knowledge_points (parent_id, course_id)` -> `knowledge_points (id, course_id)` | `ON DELETE SET NULL (parent_id)` | 复合外键防跨课建树；Service 层在课程行锁事务内默认将直属子节点提升至被删节点的原 `parent_id`（`cascade_children=true` 时删子树），列级 `SET NULL (parent_id)` 作为直接删库时的参照完整性兜底 |
| `material_knowledge_points.*` | `ON DELETE CASCADE` | 资料或知识点任一端删除时自动清除无效关联边 |
| `messages.conversation_id` -> `conversations.id` | `ON DELETE CASCADE` | 删除答疑会话时一并删除其中全部消息 |
| `messages (reply_to_message_id, conversation_id)` -> `messages (id, conversation_id)` | `ON DELETE CASCADE` | 复合外键防跨会话回复；因每条 `assistant` 回复必须绑定一条 `user` 提问（`ck_msg_reply_role`），删除 `user` 提问时级联清理其配对回复，避免产生孤立回答或违反 `CHECK` 约束 |
| `message_knowledge_points.*` | `ON DELETE CASCADE` | 消息或知识点任一端删除时自动清除标签关联 |
| `exercises.knowledge_point_id` -> `knowledge_points.id` | `ON DELETE CASCADE` | 删除知识点时清理依附于该知识点的自动生成习题 |
| `exercises.source_conversation_id` -> `conversations.id` | `ON DELETE SET NULL` | 即使学生删除了原答疑会话，已沉淀到题库的练习题和作答成绩仍保留 |
| `attempt_records.exercise_id` -> `exercises.id` | `ON DELETE CASCADE` | 删除题目时一并删除其历史作答流水 |

### 3.2 各表字段详细定义

#### 表 1：`users`（学习者表）
| 字段名 | 数据类型 | 非空 | 默认值 | 约束与说明 |
| --- | --- | --- | --- | --- |
| `id` | `BIGSERIAL` | Y | 自增 | 主键；单用户模式下默认预置 `id=1` 记录 |
| `username` | `VARCHAR(64)` | Y | - | `UNIQUE`，默认 `'local_learner'` |
| `display_name` | `VARCHAR(64)` | Y | `'学习者'` | 页面显示姓名 |
| `major` | `VARCHAR(128)` | Y | `'计算机科学与技术'` | 专业背景，供提示词注入 |
| `persona_prompt` | `TEXT` | Y | `''` | 个性化答疑风格偏好提示词 |
| `created_at` | `TIMESTAMPTZ` | Y | `NOW()` | 创建时间 |
| `updated_at` | `TIMESTAMPTZ` | Y | `NOW()` | 更新时间 |

#### 表 2：`courses`（课程表）
| 字段名 | 数据类型 | 非空 | 默认值 | 约束与说明 |
| --- | --- | --- | --- | --- |
| `id` | `BIGSERIAL` | Y | 自增 | 主键 |
| `user_id` | `BIGINT` | Y | - | 外键 -> `users(id) ON DELETE CASCADE` |
| `name` | `VARCHAR(128)` | Y | - | 课程名，如 `数据库系统概论` |
| `code` | `VARCHAR(64)` | N | `NULL` | 课程编号，如 `CS302` |
| `semester` | `VARCHAR(64)` | Y | `'默认学期'` | 开课学期；组合 `UNIQUE (user_id, name, semester)` |
| `instructor` | `VARCHAR(64)` | N | `NULL` | 任课教师 |
| `description` | `TEXT` | Y | `''` | 课程简介与学习目标 |
| `created_at` | `TIMESTAMPTZ` | Y | `NOW()` | 创建时间 |
| `updated_at` | `TIMESTAMPTZ` | Y | `NOW()` | 更新时间 |

#### 表 3：`knowledge_points`（知识点表）
| 字段名 | 数据类型 | 非空 | 默认值 | 约束与说明 |
| --- | --- | --- | --- | --- |
| `id` | `BIGSERIAL` | Y | 自增 | 主键 |
| `course_id` | `BIGINT` | Y | - | 外键 -> `courses(id) ON DELETE CASCADE` |
| `parent_id` | `BIGINT` | N | `NULL` | 复合外键 `(parent_id, course_id)` -> `knowledge_points(id, course_id) ON DELETE SET NULL (parent_id)`；`CHECK (parent_id IS NULL OR parent_id <> id)` |
| `name` | `VARCHAR(128)` | Y | - | 知识点名称；组合 `UNIQUE NULLS NOT DISTINCT (course_id, parent_id, name)`（允许跨章节同名，同父节点下禁重名；Agent 与前端必须按 ID 或完整路径引用） |
| `chapter_code` | `VARCHAR(32)` | Y | `''` | 章节编号，如 `Ch6.2` |
| `description` | `TEXT` | Y | `''` | 知识点核心定义与考察重点 |
| `importance_level` | `SMALLINT` | Y | `3` | `CHECK (importance_level BETWEEN 1 AND 5)` |
| `sort_order` | `INTEGER` | Y | `0` | 同级展示排序权重 |
| `created_at` | `TIMESTAMPTZ` | Y | `NOW()` | 创建时间 |
| `updated_at` | `TIMESTAMPTZ` | Y | `NOW()` | 更新时间 |

#### 表 4：`learning_materials`（教学资料元数据表）
| 字段名 | 数据类型 | 非空 | 默认值 | 约束与说明 |
| --- | --- | --- | --- | --- |
| `id` | `BIGSERIAL` | Y | 自增 | 主键 |
| `course_id` | `BIGINT` | Y | - | 外键 -> `courses(id) ON DELETE CASCADE` |
| `title` | `VARCHAR(256)` | Y | - | 资料标题，如 `第6章 关系数据理论课件` |
| `material_type` | `VARCHAR(32)` | Y | - | `CHECK (material_type IN ('ppt', 'handout', 'exercise_set', 'textbook', 'link', 'note'))` |
| `location_hint` | `VARCHAR(512)` | Y | `''` | 本地路径/教材页码/题号/URL 等轻量定位描述 |
| `summary` | `TEXT` | Y | `''` | 核心内容摘要（供智能体工具检索返回） |
| `created_at` | `TIMESTAMPTZ` | Y | `NOW()` | 创建时间 |
| `updated_at` | `TIMESTAMPTZ` | Y | `NOW()` | 更新时间 |

#### 表 5：`material_knowledge_points`（资料-知识点关联表）
| 字段名 | 数据类型 | 非空 | 默认值 | 约束与说明 |
| --- | --- | --- | --- | --- |
| `material_id` | `BIGINT` | Y | - | 复合主键之一，外键 -> `learning_materials(id) ON DELETE CASCADE` |
| `knowledge_point_id` | `BIGINT` | Y | - | 复合主键之一，外键 -> `knowledge_points(id) ON DELETE CASCADE` |
| `section_note` | `VARCHAR(128)` | Y | `''` | 联系属性：具体对应页码/节号备注，如 `PPT P18-P30` |
| `created_at` | `TIMESTAMPTZ` | Y | `NOW()` | 关联建立时间 |

#### 表 6：`conversations`（答疑会话表）
| 字段名 | 数据类型 | 非空 | 默认值 | 约束与说明 |
| --- | --- | --- | --- | --- |
| `id` | `BIGSERIAL` | Y | 自增 | 主键 |
| `user_id` | `BIGINT` | Y | - | 外键 -> `users(id) ON DELETE CASCADE` |
| `course_id` | `BIGINT` | Y | - | 外键 -> `courses(id) ON DELETE CASCADE` |
| `title` | `VARCHAR(256)` | Y | `'新答疑会话'` | 会话标题（首轮提问可自动截取摘要） |
| `last_message_at` | `TIMESTAMPTZ` | Y | `NOW()` | 最近活跃时间（派生冗余字段，事务同步维护） |
| `created_at` | `TIMESTAMPTZ` | Y | `NOW()` | 创建时间 |
| `updated_at` | `TIMESTAMPTZ` | Y | `NOW()` | 更新时间 |

#### 表 7：`messages`（对话消息表）
| 字段名 | 数据类型 | 非空 | 默认值 | 约束与说明 |
| --- | --- | --- | --- | --- |
| `id` | `BIGSERIAL` | Y | 自增 | 主键 |
| `conversation_id` | `BIGINT` | Y | - | 外键 -> `conversations(id) ON DELETE CASCADE` |
| `role` | `VARCHAR(16)` | Y | - | `CHECK (role IN ('user', 'assistant'))` |
| `content` | `TEXT` | Y | - | `CHECK (length(btrim(content)) > 0)`，禁止纯空白消息 |
| `reply_to_message_id` | `BIGINT` | N | `NULL` | 复合外键 `(reply_to_message_id, conversation_id)` -> `messages(id, conversation_id) ON DELETE CASCADE`；部分唯一索引 `uq_messages_reply_to` 保证 `1:1`；`CHECK ((role = 'user' AND reply_to_message_id IS NULL) OR (role = 'assistant' AND reply_to_message_id IS NOT NULL))`；目标行 `role='user'` 由 Service 层事务校验 |
| `is_bookmarked` | `BOOLEAN` | Y | `FALSE` | 是否收藏标记 |
| `model_name` | `VARCHAR(100)` | N | `NULL` | 实际生成该回复的模型标识 |
| `created_at` | `TIMESTAMPTZ` | Y | `NOW()` | 发送/生成时间 |

#### 表 8：`message_knowledge_points`（消息-知识点关联表）
| 字段名 | 数据类型 | 非空 | 默认值 | 约束与说明 |
| --- | --- | --- | --- | --- |
| `message_id` | `BIGINT` | Y | - | 复合主键之一，外键 -> `messages(id) ON DELETE CASCADE` |
| `knowledge_point_id` | `BIGINT` | Y | - | 复合主键之一，外键 -> `knowledge_points(id) ON DELETE CASCADE` |
| `tag_source` | `VARCHAR(16)` | Y | `'agent'` | 联系属性：`CHECK (tag_source IN ('agent', 'manual'))` |
| `created_at` | `TIMESTAMPTZ` | Y | `NOW()` | 标注时间 |

#### 表 9：`exercises`（练习题表）
| 字段名 | 数据类型 | 非空 | 默认值 | 约束与说明 |
| --- | --- | --- | --- | --- |
| `id` | `BIGSERIAL` | Y | 自增 | 主键 |
| `knowledge_point_id` | `BIGINT` | Y | - | 外键 -> `knowledge_points(id) ON DELETE CASCADE`（经知识点归属课程，不冗余存 `course_id`） |
| `source_conversation_id` | `BIGINT` | N | `NULL` | 外键 -> `conversations(id) ON DELETE SET NULL` |
| `question_type` | `VARCHAR(20)` | Y | - | `CHECK (question_type IN ('single_choice', 'true_false', 'short_answer'))` |
| `difficulty` | `SMALLINT` | Y | `2` | `CHECK (difficulty BETWEEN 1 AND 3)`（1=基础，2=进阶，3=挑战） |
| `stem` | `TEXT` | Y | - | 题干，非空非空白 |
| `options_json` | `JSONB` | N | `NULL` | 单选题选项数组，如 `[{"key":"A","text":"..."}, ...]`；受 `CHECK` 约束保护 |
| `standard_answer` | `TEXT` | Y | - | 标准答案（如 `'B'` / `'true'` / 简答参考要点） |
| `explanation` | `TEXT` | Y | `''` | 详细解析 |
| `created_at` | `TIMESTAMPTZ` | Y | `NOW()` | 出题时间 |

#### 表 10：`attempt_records`（作答记录表）
| 字段名 | 数据类型 | 非空 | 默认值 | 约束与说明 |
| --- | --- | --- | --- | --- |
| `id` | `BIGSERIAL` | Y | 自增 | 主键 |
| `user_id` | `BIGINT` | Y | - | 外键 -> `users(id) ON DELETE CASCADE` |
| `exercise_id` | `BIGINT` | Y | - | 外键 -> `exercises(id) ON DELETE CASCADE` |
| `user_answer` | `TEXT` | Y | - | 学生作答内容，非空非空白 |
| `is_correct` | `BOOLEAN` | Y | - | 是否判定正确（简答题 `score >= 60` 为 `TRUE`） |
| `score` | `NUMERIC(5,2)` | Y | - | `CHECK (score >= 0 AND score <= 100)` |
| `ai_feedback` | `TEXT` | N | `NULL` | 判分评语或错因分析 |
| `time_spent_sec` | `INTEGER` | N | `NULL` | `CHECK (time_spent_sec IS NULL OR time_spent_sec >= 0)` |
| `attempted_at` | `TIMESTAMPTZ` | Y | `NOW()` | 作答提交时间 |

---

## 4. 完整 PostgreSQL 16 原生 DDL、视图与索引定义

> 说明：以下建表语句严格按外键依赖拓扑顺序排列，可直接用于 Alembic 迁移验证或导出至实验报告附录。

```sql
-- 启用三元组索引扩展（加速 >=3 字符术语与短语的模糊检索；1~2 字中文短词在经课程/时间过滤后走小结果集扫描）
CREATE EXTENSION IF NOT EXISTS pg_trgm;

-- 1. 学习者表
CREATE TABLE users (
    id BIGSERIAL PRIMARY KEY,
    username VARCHAR(64) NOT NULL UNIQUE,
    display_name VARCHAR(64) NOT NULL DEFAULT '学习者',
    major VARCHAR(128) NOT NULL DEFAULT '计算机科学与技术',
    persona_prompt TEXT NOT NULL DEFAULT '',
    created_at TIMESTAMPTZ NOT NULL DEFAULT NOW(),
    updated_at TIMESTAMPTZ NOT NULL DEFAULT NOW()
);

-- 2. 课程表
CREATE TABLE courses (
    id BIGSERIAL PRIMARY KEY,
    user_id BIGINT NOT NULL REFERENCES users(id) ON DELETE CASCADE,
    name VARCHAR(128) NOT NULL,
    code VARCHAR(64),
    semester VARCHAR(64) NOT NULL DEFAULT '默认学期',
    instructor VARCHAR(64),
    description TEXT NOT NULL DEFAULT '',
    created_at TIMESTAMPTZ NOT NULL DEFAULT NOW(),
    updated_at TIMESTAMPTZ NOT NULL DEFAULT NOW(),
    CONSTRAINT uq_courses_user_name_semester UNIQUE (user_id, name, semester),
    CONSTRAINT ck_courses_name_not_blank CHECK (length(btrim(name)) > 0)
);

-- 3. 知识点表（支持树形自引用，复合外键防跨课，同父节点下禁重名）
CREATE TABLE knowledge_points (
    id BIGSERIAL PRIMARY KEY,
    course_id BIGINT NOT NULL REFERENCES courses(id) ON DELETE CASCADE,
    parent_id BIGINT,
    name VARCHAR(128) NOT NULL,
    chapter_code VARCHAR(32) NOT NULL DEFAULT '',
    description TEXT NOT NULL DEFAULT '',
    importance_level SMALLINT NOT NULL DEFAULT 3,
    sort_order INTEGER NOT NULL DEFAULT 0,
    created_at TIMESTAMPTZ NOT NULL DEFAULT NOW(),
    updated_at TIMESTAMPTZ NOT NULL DEFAULT NOW(),
    CONSTRAINT uq_kp_course_parent_name UNIQUE NULLS NOT DISTINCT (course_id, parent_id, name),
    CONSTRAINT uq_kp_id_course UNIQUE (id, course_id),
    CONSTRAINT fk_kp_parent_same_course
        FOREIGN KEY (parent_id, course_id)
        REFERENCES knowledge_points (id, course_id)
        ON DELETE SET NULL (parent_id),
    CONSTRAINT ck_kp_name_not_blank CHECK (length(btrim(name)) > 0),
    CONSTRAINT ck_kp_importance CHECK (importance_level BETWEEN 1 AND 5),
    CONSTRAINT ck_kp_no_self_parent CHECK (parent_id IS NULL OR parent_id <> id)
);

-- 4. 教学资料元数据表
CREATE TABLE learning_materials (
    id BIGSERIAL PRIMARY KEY,
    course_id BIGINT NOT NULL REFERENCES courses(id) ON DELETE CASCADE,
    title VARCHAR(256) NOT NULL,
    material_type VARCHAR(32) NOT NULL,
    location_hint VARCHAR(512) NOT NULL DEFAULT '',
    summary TEXT NOT NULL DEFAULT '',
    created_at TIMESTAMPTZ NOT NULL DEFAULT NOW(),
    updated_at TIMESTAMPTZ NOT NULL DEFAULT NOW(),
    CONSTRAINT ck_material_title_not_blank CHECK (length(btrim(title)) > 0),
    CONSTRAINT ck_material_type CHECK (
        material_type IN ('ppt', 'handout', 'exercise_set', 'textbook', 'link', 'note')
    )
);

-- 5. 资料-知识点多对多关联表
CREATE TABLE material_knowledge_points (
    material_id BIGINT NOT NULL REFERENCES learning_materials(id) ON DELETE CASCADE,
    knowledge_point_id BIGINT NOT NULL REFERENCES knowledge_points(id) ON DELETE CASCADE,
    section_note VARCHAR(128) NOT NULL DEFAULT '',
    created_at TIMESTAMPTZ NOT NULL DEFAULT NOW(),
    PRIMARY KEY (material_id, knowledge_point_id)
);

-- 6. 答疑会话表
CREATE TABLE conversations (
    id BIGSERIAL PRIMARY KEY,
    user_id BIGINT NOT NULL REFERENCES users(id) ON DELETE CASCADE,
    course_id BIGINT NOT NULL REFERENCES courses(id) ON DELETE CASCADE,
    title VARCHAR(256) NOT NULL DEFAULT '新答疑会话',
    last_message_at TIMESTAMPTZ NOT NULL DEFAULT NOW(),
    created_at TIMESTAMPTZ NOT NULL DEFAULT NOW(),
    updated_at TIMESTAMPTZ NOT NULL DEFAULT NOW(),
    CONSTRAINT ck_conv_title_not_blank CHECK (length(btrim(title)) > 0)
);

-- 7. 对话消息表（严格 1:1 同会话回复配对，assistant 必须关联 reply_to_message_id）
CREATE TABLE messages (
    id BIGSERIAL PRIMARY KEY,
    conversation_id BIGINT NOT NULL REFERENCES conversations(id) ON DELETE CASCADE,
    role VARCHAR(16) NOT NULL,
    content TEXT NOT NULL,
    reply_to_message_id BIGINT,
    is_bookmarked BOOLEAN NOT NULL DEFAULT FALSE,
    model_name VARCHAR(100),
    created_at TIMESTAMPTZ NOT NULL DEFAULT NOW(),
    CONSTRAINT uq_messages_id_conv UNIQUE (id, conversation_id),
    CONSTRAINT fk_messages_reply_same_conv
        FOREIGN KEY (reply_to_message_id, conversation_id)
        REFERENCES messages (id, conversation_id)
        ON DELETE CASCADE,
    CONSTRAINT ck_msg_role CHECK (role IN ('user', 'assistant')),
    CONSTRAINT ck_msg_content_not_blank CHECK (length(btrim(content)) > 0),
    CONSTRAINT ck_msg_no_self_reply CHECK (reply_to_message_id IS NULL OR reply_to_message_id <> id),
    CONSTRAINT ck_msg_reply_role CHECK (
        (role = 'user' AND reply_to_message_id IS NULL)
        OR (role = 'assistant' AND reply_to_message_id IS NOT NULL)
    )
);

-- 8. 消息-知识点多对多关联表
CREATE TABLE message_knowledge_points (
    message_id BIGINT NOT NULL REFERENCES messages(id) ON DELETE CASCADE,
    knowledge_point_id BIGINT NOT NULL REFERENCES knowledge_points(id) ON DELETE CASCADE,
    tag_source VARCHAR(16) NOT NULL DEFAULT 'agent',
    created_at TIMESTAMPTZ NOT NULL DEFAULT NOW(),
    PRIMARY KEY (message_id, knowledge_point_id),
    CONSTRAINT ck_mkp_tag_source CHECK (tag_source IN ('agent', 'manual'))
);

-- 9. 练习题表（消除冗余 course_id，经 knowledge_point_id 关联课程）
CREATE TABLE exercises (
    id BIGSERIAL PRIMARY KEY,
    knowledge_point_id BIGINT NOT NULL REFERENCES knowledge_points(id) ON DELETE CASCADE,
    source_conversation_id BIGINT REFERENCES conversations(id) ON DELETE SET NULL,
    question_type VARCHAR(20) NOT NULL,
    difficulty SMALLINT NOT NULL DEFAULT 2,
    stem TEXT NOT NULL,
    options_json JSONB,
    standard_answer TEXT NOT NULL,
    explanation TEXT NOT NULL DEFAULT '',
    created_at TIMESTAMPTZ NOT NULL DEFAULT NOW(),
    CONSTRAINT ck_ex_type CHECK (question_type IN ('single_choice', 'true_false', 'short_answer')),
    CONSTRAINT ck_ex_difficulty CHECK (difficulty BETWEEN 1 AND 3),
    CONSTRAINT ck_ex_stem_not_blank CHECK (length(btrim(stem)) > 0),
    CONSTRAINT ck_ex_answer_not_blank CHECK (length(btrim(standard_answer)) > 0),
    CONSTRAINT ck_ex_single_choice_options CHECK (
        question_type <> 'single_choice'
        OR (
            options_json IS NOT NULL
            AND jsonb_typeof(options_json) = 'array'
            AND jsonb_array_length(options_json) >= 2
        )
    )
);

-- 10. 作答记录表
CREATE TABLE attempt_records (
    id BIGSERIAL PRIMARY KEY,
    user_id BIGINT NOT NULL REFERENCES users(id) ON DELETE CASCADE,
    exercise_id BIGINT NOT NULL REFERENCES exercises(id) ON DELETE CASCADE,
    user_answer TEXT NOT NULL,
    is_correct BOOLEAN NOT NULL,
    score NUMERIC(5,2) NOT NULL,
    ai_feedback TEXT,
    time_spent_sec INTEGER,
    attempted_at TIMESTAMPTZ NOT NULL DEFAULT NOW(),
    CONSTRAINT ck_att_answer_not_blank CHECK (length(btrim(user_answer)) > 0),
    CONSTRAINT ck_att_score_range CHECK (score >= 0 AND score <= 100),
    CONSTRAINT ck_att_time_non_negative CHECK (time_spent_sec IS NULL OR time_spent_sec >= 0)
);

-- ============================================================
-- 统计视图：知识点掌握度与薄弱度实时诊断视图
-- 说明：采用子查询先按 knowledge_point_id 各自聚合，避免多表 LEFT JOIN 产生笛卡尔乘积计数放大
-- ============================================================
CREATE OR REPLACE VIEW v_knowledge_point_stats AS
WITH qa_agg AS (
    SELECT
        mkp.knowledge_point_id,
        COUNT(DISTINCT COALESCE(m.reply_to_message_id, m.id)) AS qa_count
    FROM message_knowledge_points mkp
    INNER JOIN messages m ON m.id = mkp.message_id
    GROUP BY mkp.knowledge_point_id
),
mat_agg AS (
    SELECT
        knowledge_point_id,
        COUNT(DISTINCT material_id) AS material_count
    FROM material_knowledge_points
    GROUP BY knowledge_point_id
),
ex_agg AS (
    SELECT
        knowledge_point_id,
        COUNT(*) AS exercise_count
    FROM exercises
    GROUP BY knowledge_point_id
),
latest_attempts AS (
    SELECT DISTINCT ON (ar.exercise_id)
        ar.exercise_id,
        ar.is_correct
    FROM attempt_records ar
    ORDER BY ar.exercise_id, ar.attempted_at DESC, ar.id DESC
),
att_agg AS (
    SELECT
        e.knowledge_point_id,
        COUNT(la.exercise_id) AS attempt_count,
        COUNT(*) FILTER (WHERE la.is_correct) AS correct_count
    FROM exercises e
    INNER JOIN latest_attempts la ON la.exercise_id = e.id
    GROUP BY e.knowledge_point_id
)
SELECT
    kp.id AS knowledge_point_id,
    kp.course_id,
    kp.parent_id,
    kp.chapter_code,
    kp.name AS knowledge_point_name,
    kp.importance_level,
    COALESCE(qa.qa_count, 0)::INTEGER AS qa_count,
    COALESCE(mat.material_count, 0)::INTEGER AS material_count,
    COALESCE(ex.exercise_count, 0)::INTEGER AS exercise_count,
    COALESCE(att.attempt_count, 0)::INTEGER AS attempt_count,
    COALESCE(att.correct_count, 0)::INTEGER AS correct_count,
    CASE
        WHEN COALESCE(att.attempt_count, 0) = 0 THEN NULL
        ELSE ROUND((att.correct_count::NUMERIC / att.attempt_count) * 100, 2)
    END AS accuracy_rate,
    ROUND(
        LEAST(
            100.0,
            COALESCE(
                (1.0 - (att.correct_count::NUMERIC / NULLIF(att.attempt_count, 0))) * 70.0,
                CASE WHEN COALESCE(qa.qa_count, 0) > 0 THEN 35.0 ELSE 0.0 END
            )
            + LEAST(COALESCE(qa.qa_count, 0) * 6.0, 30.0)
        ),
        2
    ) AS weakness_score
FROM knowledge_points kp
LEFT JOIN qa_agg qa ON qa.knowledge_point_id = kp.id
LEFT JOIN mat_agg mat ON mat.knowledge_point_id = kp.id
LEFT JOIN ex_agg ex ON ex.knowledge_point_id = kp.id
LEFT JOIN att_agg att ON att.knowledge_point_id = kp.id;

-- ============================================================
-- 索引清单（按明确查询支撑克制建立，不做过度优化）
-- ============================================================
-- 1. 外键与树层级索引
CREATE INDEX idx_courses_user_id ON courses (user_id);
CREATE INDEX idx_kp_course_parent ON knowledge_points (course_id, parent_id, sort_order);
CREATE INDEX idx_materials_course_type ON learning_materials (course_id, material_type);
CREATE INDEX idx_mkp_kp_id ON material_knowledge_points (knowledge_point_id);
CREATE INDEX idx_conversations_course_last ON conversations (course_id, last_message_at DESC);
CREATE INDEX idx_exercises_kp_id ON exercises (knowledge_point_id);
CREATE INDEX idx_attempts_exercise_time ON attempt_records (exercise_id, attempted_at DESC);

-- 2. 消息会话内顺序、1:1 回复唯一约束与历史检索索引
CREATE INDEX idx_messages_conv_created ON messages (conversation_id, created_at ASC);
CREATE UNIQUE INDEX uq_messages_reply_to ON messages (reply_to_message_id) WHERE reply_to_message_id IS NOT NULL;
CREATE INDEX idx_messages_assistant_created ON messages (created_at DESC, conversation_id) WHERE role = 'assistant';
CREATE INDEX idx_messages_bookmarked_created ON messages (created_at DESC) WHERE is_bookmarked = TRUE;
CREATE INDEX idx_msg_kp_kp_id ON message_knowledge_points (knowledge_point_id);

-- 3. 关键词模糊检索三元组 GIN 索引（对 >=3 字符术语/短语走索引；1~2 字中文短词在维表过滤后扫描）
CREATE INDEX idx_messages_content_trgm ON messages USING GIN (content gin_trgm_ops);
CREATE INDEX idx_materials_title_trgm ON learning_materials USING GIN (title gin_trgm_ops);
CREATE INDEX idx_materials_summary_trgm ON learning_materials USING GIN (summary gin_trgm_ops);
```

---

## 5. 规范化程度分析与工程折中评判

### 5.1 AI 辅助初始草案记录与异常分析（对应任务 1 要求）

> **大模型辅助建模初始草案记录（供实验报告分析参考）**：  
> 在最初向大模型提出“设计一个记录学生答疑对话、知识点标签与资料关联的关系表”时，一种朴素的初始方案倾向于采用单张宽表 `qa_records(id, course_name, semester, question, answer, knowledge_tags, related_material_titles, created_at)`，其中 `knowledge_tags` 用逗号分隔字符串（如 `'3NF,BCNF'`）存储多个知识点。

**对上述朴素草案的规范化诊断**：
1. **违背第一范式（1NF）**：`knowledge_tags` 与 `related_material_titles` 为多值非原子属性，导致无法通过外键保证标签名称合法，也无法直接按知识点树级联聚合统计。
2. **存在大量数据冗余与更新异常**：同一门课的 `course_name` 与 `semester` 在每条问答中重复存储；若课程改名，必须全表扫描更新所有历史行，稍有遗漏即产生数据不一致。
3. **存在插入异常与删除异常**：在学生尚未发起任何答疑前，无法在 `qa_records` 中独立登记一门新课程或章节知识点；若删光某知识点的全部历史对话，该知识点的定义与描述也随之丢失。

**演进改进结果**：将课程、知识点、教学资料、会话、消息拆分为独立实体表，并将 `对话消息 <-> 知识点` 与 `教学资料 <-> 知识点` 均抽象为独立关联表，彻底消除了上述 1NF 违背与增删改异常。

### 5.2 核心关系模式函数依赖与 BCNF / 3NF 严谨论证

以下对核心表写出非平凡函数依赖集 $F$，严格区分**范式理论判定**与**业务/工程权衡**：

1. **`courses` 表**  
   - 主码：$id$；候选码：$\{id\}$、$\{user\_id, name, semester\}$。  
   - 函数依赖：$id \rightarrow (user\_id, name, semester, code, instructor, description, created\_at, updated\_at)$，且 $(user\_id, name, semester) \rightarrow id$。  
   - **范式结论**：所有非平凡函数依赖的决定因素均为超码，满足 **BCNF**。

2. **`knowledge_points` 表**  
   - 主码：$id$；候选码：$\{id\}$、$\{course\_id, parent\_id, name\}$（通过 PostgreSQL 16 `UNIQUE NULLS NOT DISTINCT` 使根节点 `parent_id IS NULL` 亦唯一）。  
   - 函数依赖：$id \rightarrow (course\_id, parent\_id, name, chapter\_code, description, importance\_level, sort\_order, created\_at, updated\_at)$；$(course\_id, parent\_id, name) \rightarrow id$。父节点属性不冗余存放在子行中，且通过复合外键 `(parent_id, course_id)` 防止跨课引用。  
   - **范式结论**：满足 **BCNF**。

3. **`message_knowledge_points` 与 `material_knowledge_points` 表**  
   - 主码为各自的两端实体组合全码。单靠任一端外键均无法决定联系属性（`tag_source` / `section_note`）。  
   - **范式结论**：无部分与传递依赖，满足 **BCNF**。

4. **`messages` 表**  
   - 主码：$id$；候选码：$\{id\}$（另对非空的 `reply_to_message_id` 有部分唯一约束保证 `1:1`）。所有属性完全函数依赖于主键 $id$。  
   - **静态外键表达边界说明**：数据库层通过 `ck_msg_reply_role`、`uq_messages_reply_to` 与复合外键 `(reply_to_message_id, conversation_id)` 强制了“单向、`assistant` 必回复、严格 `1:1`、同会话、非自环”；但标准静态外键无法在不引入触发器或常量生成列的前提下直接断言“被引用行的 `role` 必须等于 `'user'`”，该跨行角色不变式由后端 Service 层事务显式校验。  
   - **范式结论**：满足 **BCNF**。

5. **`exercises` 表**  
   - Phase 0.6 审查发现：原草案同时存放 `course_id` 与 `knowledge_point_id`，因每道题必须归属具体知识点且 `knowledge_point_id -> course_id`，构成真实传递依赖（违背 3NF）。  
   - **修订结果**：已删除冗余 `course_id`，所有标量属性均完全直接依赖于主键 $id$（除 5.3 节披露的半结构化 `options_json` 权衡外，关系骨架满足 **BCNF**）。

6. **`conversations` 与 `attempt_records` 表（严格范式判定说明）**  
   - 在当前 `users (1:n) courses`（课程私属单个学习者）的模式假设下，函数依赖 `course_id -> user_id` 成立。因此：
     - 在 `conversations` 中存在 `id -> course_id -> user_id`，**从严格关系范式定义看，`conversations.user_id` 构成传递函数依赖，不满足 3NF**（同理 `last_message_at` 为派生冗余）。
     - 在 `attempt_records` 中存在 `id -> exercise_id -> knowledge_point_id -> course_id -> user_id`，**从严格关系范式定义看，`attempt_records.user_id` 同样构成传递函数依赖，不满足 3NF**。
   - **重要区分**：不能以“动作主体业务语义独立”来否定当前模式下实际存在的函数依赖；本设计如实承认该 3NF 偏离，并在 5.3 节将其作为有意识的工程权衡记录。

### 5.3 应用开发便利性与有意识的工程权衡（3 处显式披露）

在消除无益传递冗余（如删除 `exercises.course_id`）的基础上，本设计保留了 **三处有意识的范式偏离 / 半结构化权衡**：

| 权衡位置 | 做法 | 严格理论代价 | 保留理由与一致性保障 |
| --- | --- | --- | --- |
| 1. `conversations.user_id` 与 `attempt_records.user_id` | 在会话表与作答记录表直接保存 `user_id` 外键 | 在当前私有课程模型下（`course_id -> user_id`），属于传递函数依赖，严格偏离 3NF | 显式标识“会话发起者”与“作答提交者”的动作主体，避免按用户查询会话/作答时多层 `JOIN`；且一旦未来演进为多学生共享同一课程（`course_id` 不再决定 `user_id`），两列将自然成为非冗余核心属性。单用户模式下由 Service 层恒定写入默认 `user_id = 1` 保证一致。 |
| 2. `conversations.last_message_at` | 在会话表冗余存储最新一条消息的时间 | 可由 `MAX(messages.created_at)` 派生，属轻度派生冗余 | 左侧会话列表高频按最近活跃时间倒序加载。配合 `idx_conversations_course_last` 避免每次全量聚合 `messages`；由 `chat_service` 在写入消息的同一短事务内强制同步更新。 |
| 3. `exercises.options_json` | 使用 PostgreSQL `JSONB` 存储选择题选项数组（仅在 `exercises` 表使用） | 将选项集合内嵌为 JSONB 列偏离传统纯平展 1NF | 若拆出第 11 张表 `exercise_options`，每次读写单选题均需额外多表 `JOIN` 与排序，而选项从未需要被跨题独立检索或统计。采用 `JSONB` 配合表级 `CHECK` 约束校验数组结构且长度 $\ge 2$，兼顾数据质量与开发简洁度。 |

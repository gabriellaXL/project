from fastapi import FastAPI
from fastapi.middleware.cors import CORSMiddleware

from app.api import conversations, courses, health, history, knowledge_points, llm, profile
from app.config import settings
from app.errors import register_exception_handlers

app = FastAPI(
    title="个人学习助手 API",
    version="0.1.0",
    description="《数据库系统概论》课程大作业 —— 个人学习助手后端接口",
)

app.add_middleware(
    CORSMiddleware,
    allow_origins=settings.cors_origin_list,
    allow_credentials=True,
    allow_methods=["*"],
    allow_headers=["*"],
)

register_exception_handlers(app)

API_PREFIX = "/api/v1"
app.include_router(health.router, prefix=API_PREFIX)
app.include_router(profile.router, prefix=API_PREFIX)
app.include_router(llm.router, prefix=API_PREFIX)
app.include_router(courses.router, prefix=API_PREFIX)
app.include_router(knowledge_points.router, prefix=API_PREFIX)
app.include_router(conversations.router, prefix=API_PREFIX)
app.include_router(history.router, prefix=API_PREFIX)

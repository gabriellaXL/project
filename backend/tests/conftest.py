import os
from collections.abc import Generator
from pathlib import Path

import pytest
from alembic import command
from alembic.config import Config
from fastapi.testclient import TestClient
from sqlalchemy import create_engine, text
from sqlalchemy.orm import Session, sessionmaker

from app.api.conversations import get_session_factory
from app.config import settings
from app.db import get_db
from app.llm.factory import get_llm_provider
from app.llm.mock_provider import MockLLMProvider
from app.main import app

BACKEND_ROOT = Path(__file__).resolve().parents[1]


@pytest.fixture(scope="session")
def test_engine():
    url = settings.test_database_url
    os.environ["ALEMBIC_DATABASE_URL"] = url
    alembic_cfg = Config(str(BACKEND_ROOT / "alembic.ini"))
    alembic_cfg.set_main_option("script_location", str(BACKEND_ROOT / "alembic"))
    command.upgrade(alembic_cfg, "head")

    eng = create_engine(url, pool_pre_ping=True, future=True)
    yield eng
    eng.dispose()


@pytest.fixture(scope="function")
def test_session_factory(test_engine):
    factory = sessionmaker(bind=test_engine, autoflush=False, autocommit=False, expire_on_commit=False, class_=Session)
    with factory() as db:
        db.execute(
            text(
                """
                TRUNCATE TABLE
                    attempt_records,
                    exercises,
                    message_knowledge_points,
                    messages,
                    conversations,
                    material_knowledge_points,
                    learning_materials,
                    knowledge_points,
                    courses
                RESTART IDENTITY CASCADE
                """
            )
        )
        db.execute(
            text(
                """
                INSERT INTO users (id, username, display_name, major, persona_prompt)
                VALUES (1, 'local_learner', '学习者', '计算机科学与技术', '测试偏好提示词')
                ON CONFLICT (username) DO UPDATE
                SET display_name = EXCLUDED.display_name,
                    major = EXCLUDED.major,
                    persona_prompt = EXCLUDED.persona_prompt
                """
            )
        )
        db.commit()
    return factory


@pytest.fixture(scope="function")
def db_session(test_session_factory) -> Generator[Session, None, None]:
    with test_session_factory() as db:
        yield db


@pytest.fixture(scope="function")
def client(test_session_factory) -> Generator[TestClient, None, None]:
    def _override_get_db() -> Generator[Session, None, None]:
        with test_session_factory() as db:
            yield db

    app.dependency_overrides[get_db] = _override_get_db
    app.dependency_overrides[get_session_factory] = lambda: test_session_factory
    app.dependency_overrides[get_llm_provider] = lambda: MockLLMProvider()
    with TestClient(app) as tc:
        yield tc
    app.dependency_overrides.clear()

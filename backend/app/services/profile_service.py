from sqlalchemy.orm import Session

from app.errors import not_found
from app.models.entities import User
from app.schemas.profile import ProfileUpdate

DEFAULT_USER_ID = 1


def get_or_create_default_user(db: Session) -> User:
    user = db.get(User, DEFAULT_USER_ID)
    if user is None:
        user = User(
            id=DEFAULT_USER_ID,
            username="local_learner",
            display_name="学习者",
            major="计算机科学与技术",
            persona_prompt="请结合课程概念和经典示例清晰解答，必要时给出对比表格或 SQL 示例。",
        )
        db.add(user)
        db.commit()
        db.refresh(user)
    return user


def update_default_user(db: Session, payload: ProfileUpdate) -> User:
    user = db.get(User, DEFAULT_USER_ID)
    if user is None:
        raise not_found("默认学习者档案不存在")
    user.display_name = payload.display_name.strip()
    user.major = payload.major.strip()
    user.persona_prompt = payload.persona_prompt.strip()
    db.commit()
    db.refresh(user)
    return user

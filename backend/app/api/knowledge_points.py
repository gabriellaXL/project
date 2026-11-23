from typing import Literal
from fastapi import APIRouter, Depends, Query, Response, status
from sqlalchemy.orm import Session

from app.db import get_db
from app.schemas.knowledge_point import (
    KnowledgePointCreate,
    KnowledgePointOut,
    KnowledgePointTreeResponse,
    KnowledgePointUpdate,
)
from app.services import course_service

router = APIRouter(tags=["knowledge-points"])


@router.get("/courses/{course_id}/knowledge-points")
def list_knowledge_points(
    course_id: int,
    format: Literal["tree", "flat"] = Query(default="tree"),
    db: Session = Depends(get_db),
) -> KnowledgePointTreeResponse | dict[str, object]:
    if format == "flat":
        items = course_service.list_knowledge_points_flat(db, course_id)
        return {"course_id": course_id, "items": items}
    tree = course_service.list_knowledge_points_tree(db, course_id)
    return KnowledgePointTreeResponse(course_id=course_id, items=tree)


@router.post(
    "/courses/{course_id}/knowledge-points",
    response_model=KnowledgePointOut,
    status_code=status.HTTP_201_CREATED,
)
def create_knowledge_point(
    course_id: int,
    payload: KnowledgePointCreate,
    db: Session = Depends(get_db),
) -> KnowledgePointOut:
    return course_service.create_knowledge_point(db, course_id, payload)


@router.put("/knowledge-points/{kp_id}", response_model=KnowledgePointOut)
def update_knowledge_point(
    kp_id: int,
    payload: KnowledgePointUpdate,
    db: Session = Depends(get_db),
) -> KnowledgePointOut:
    return course_service.update_knowledge_point(db, kp_id, payload)


@router.delete("/knowledge-points/{kp_id}", status_code=status.HTTP_204_NO_CONTENT)
def delete_knowledge_point(
    kp_id: int,
    cascade_children: bool = Query(default=False),
    db: Session = Depends(get_db),
) -> Response:
    course_service.delete_knowledge_point(db, kp_id, cascade_children=cascade_children)
    return Response(status_code=status.HTTP_204_NO_CONTENT)

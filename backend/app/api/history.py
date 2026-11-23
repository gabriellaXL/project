from datetime import datetime
from fastapi import APIRouter, Depends, Query
from sqlalchemy.orm import Session

from app.db import get_db
from app.schemas.common import PaginatedResponse
from app.schemas.history import HistoryFacetsOut, HistoryQAPairOut
from app.services import history_service

router = APIRouter(prefix="/history", tags=["history"])


@router.get("/qa-pairs", response_model=PaginatedResponse[HistoryQAPairOut])
def search_qa_pairs(
    course_id: int | None = Query(default=None),
    knowledge_point_id: int | None = Query(default=None),
    include_children: bool = Query(default=True),
    keyword: str | None = Query(default=None),
    start_time: datetime | None = Query(default=None),
    end_time: datetime | None = Query(default=None),
    bookmarked_only: bool = Query(default=False),
    page: int = Query(default=1, ge=1),
    page_size: int = Query(default=20, ge=1, le=100),
    db: Session = Depends(get_db),
) -> PaginatedResponse[HistoryQAPairOut]:
    items, total = history_service.search_qa_pairs(
        db=db,
        course_id=course_id,
        knowledge_point_id=knowledge_point_id,
        include_children=include_children,
        keyword=keyword,
        start_time=start_time,
        end_time=end_time,
        bookmarked_only=bookmarked_only,
        page=page,
        page_size=page_size,
    )
    return PaginatedResponse(items=items, total=total, page=page, page_size=page_size)


@router.get("/facets", response_model=HistoryFacetsOut)
def get_history_facets(
    course_id: int | None = Query(default=None),
    db: Session = Depends(get_db),
) -> HistoryFacetsOut:
    return history_service.get_history_facets(db=db, course_id=course_id)

from uuid import UUID

from fastapi import APIRouter, Depends, HTTPException, Query, status
from sqlalchemy.ext.asyncio import AsyncSession

from app.core.dependencies import get_current_active_user
from app.db.session import get_db
from app.models.saved_scholarship_deadline import SavedScholarshipDeadline
from app.models.user import User
from app.repositories.saved_scholarship_deadline import SavedScholarshipDeadlineRepository
from app.schemas.common import MessageResponse, PaginatedResponse
from app.schemas.notifications import SavedScholarshipDeadlineResponse
from app.schemas.scholarship import ScholarshipResponse
from app.services.scholarship import ScholarshipService
from app.services.scholarship_verification import is_deadline_passed

router = APIRouter(prefix="/scholarships", tags=["Scholarships"])


@router.get("", response_model=PaginatedResponse[ScholarshipResponse])
async def list_scholarships(
    country: str | None = Query(default=None),
    q: str | None = Query(default=None, description="Search by title or provider"),
    include_expired: bool = Query(default=False, description="Include closed rounds that are hidden by default"),
    skip: int = Query(default=0, ge=0),
    limit: int = Query(default=20, ge=1, le=100),
    db: AsyncSession = Depends(get_db),
) -> PaginatedResponse[ScholarshipResponse]:
    service = ScholarshipService(db)
    return await service.search_scholarships(
        country=country,
        query=q,
        include_expired=include_expired,
        skip=skip,
        limit=limit,
    )


@router.get("/saved-deadlines/mine", response_model=list[SavedScholarshipDeadlineResponse])
async def list_my_saved_scholarship_deadlines(
    current_user: User = Depends(get_current_active_user),
    db: AsyncSession = Depends(get_db),
) -> list[SavedScholarshipDeadlineResponse]:
    repo = SavedScholarshipDeadlineRepository(db)
    rows = await repo.list_for_user(current_user.id)
    return [
        SavedScholarshipDeadlineResponse(
            id=str(r.id),
            scholarship_id=str(r.scholarship_id),
            title=r.title,
            due_date=r.due_date.isoformat(),
            is_completed=r.is_completed,
        )
        for r in rows
    ]


@router.get("/{scholarship_id}", response_model=ScholarshipResponse)
async def get_scholarship(
    scholarship_id: UUID,
    db: AsyncSession = Depends(get_db),
) -> ScholarshipResponse:
    service = ScholarshipService(db)
    return await service.get_scholarship(scholarship_id)


@router.post(
    "/{scholarship_id}/save-deadline",
    response_model=SavedScholarshipDeadlineResponse,
    status_code=status.HTTP_201_CREATED,
)
async def save_scholarship_deadline(
    scholarship_id: UUID,
    current_user: User = Depends(get_current_active_user),
    db: AsyncSession = Depends(get_db),
) -> SavedScholarshipDeadlineResponse:
    service = ScholarshipService(db)
    scholarship = await service.get_scholarship_model(scholarship_id)
    if scholarship.deadline is None:
        raise HTTPException(status_code=400, detail="Scholarship has no deadline to save.")
    if is_deadline_passed(scholarship.deadline):
        raise HTTPException(status_code=400, detail="This scholarship's deadline has passed.")

    repo = SavedScholarshipDeadlineRepository(db)
    existing = await repo.get_by_user_and_scholarship(current_user.id, scholarship_id)
    if existing:
        return SavedScholarshipDeadlineResponse(
            id=str(existing.id),
            scholarship_id=str(existing.scholarship_id),
            title=existing.title,
            due_date=existing.due_date.isoformat(),
            is_completed=existing.is_completed,
        )

    created = await repo.create(
        SavedScholarshipDeadline(
            user_id=current_user.id,
            scholarship_id=scholarship_id,
            title=scholarship.title,
            due_date=scholarship.deadline,
        )
    )
    return SavedScholarshipDeadlineResponse(
        id=str(created.id),
        scholarship_id=str(created.scholarship_id),
        title=created.title,
        due_date=created.due_date.isoformat(),
        is_completed=created.is_completed,
    )


@router.delete("/{scholarship_id}/save-deadline", response_model=MessageResponse)
async def remove_saved_scholarship_deadline(
    scholarship_id: UUID,
    current_user: User = Depends(get_current_active_user),
    db: AsyncSession = Depends(get_db),
) -> MessageResponse:
    repo = SavedScholarshipDeadlineRepository(db)
    existing = await repo.get_by_user_and_scholarship(current_user.id, scholarship_id)
    if existing is None:
        raise HTTPException(status_code=404, detail="Saved scholarship deadline not found.")
    await repo.delete(existing)
    return MessageResponse(message="Saved scholarship deadline removed.")

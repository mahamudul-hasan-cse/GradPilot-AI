from uuid import UUID

from fastapi import APIRouter, Depends, Query
from sqlalchemy.ext.asyncio import AsyncSession

from app.core.dependencies import get_current_admin_user
from app.db.session import get_db
from app.models.user import User
from app.schemas.admin import (
    AdminOverviewResponse,
    AdminScholarshipDetailResponse,
    AdminScholarshipListItem,
    AdminScholarshipUpdate,
    AdminUserDetailResponse,
    AdminUserListItem,
    AdminUserUpdate,
)
from app.schemas.common import PaginatedResponse
from app.services.admin import AdminService

router = APIRouter(
    prefix="/admin",
    tags=["Admin"],
    dependencies=[Depends(get_current_admin_user)],
)


def _service(db: AsyncSession = Depends(get_db)) -> AdminService:
    return AdminService(db)


@router.get("/overview", response_model=AdminOverviewResponse)
async def admin_overview(service: AdminService = Depends(_service)) -> AdminOverviewResponse:
    return await service.overview()


@router.get("/users", response_model=PaginatedResponse[AdminUserListItem])
async def admin_list_users(
    q: str | None = Query(default=None, description="Search by email or name"),
    skip: int = Query(default=0, ge=0),
    limit: int = Query(default=20, ge=1, le=100),
    service: AdminService = Depends(_service),
) -> PaginatedResponse[AdminUserListItem]:
    return await service.list_users(q=q, skip=skip, limit=limit)


@router.get("/users/{user_id}", response_model=AdminUserDetailResponse)
async def admin_get_user(
    user_id: UUID,
    service: AdminService = Depends(_service),
) -> AdminUserDetailResponse:
    return await service.get_user(user_id)


@router.patch("/users/{user_id}", response_model=AdminUserDetailResponse)
async def admin_update_user(
    user_id: UUID,
    data: AdminUserUpdate,
    actor: User = Depends(get_current_admin_user),
    service: AdminService = Depends(_service),
) -> AdminUserDetailResponse:
    return await service.update_user(actor, user_id, data)


@router.get("/scholarships", response_model=PaginatedResponse[AdminScholarshipListItem])
async def admin_list_scholarships(
    q: str | None = Query(default=None, description="Search title or provider"),
    deadline_status: str | None = Query(default=None),
    skip: int = Query(default=0, ge=0),
    limit: int = Query(default=20, ge=1, le=100),
    service: AdminService = Depends(_service),
) -> PaginatedResponse[AdminScholarshipListItem]:
    return await service.list_scholarships(
        q=q,
        deadline_status=deadline_status,
        skip=skip,
        limit=limit,
    )


@router.get("/scholarships/{scholarship_id}", response_model=AdminScholarshipDetailResponse)
async def admin_get_scholarship(
    scholarship_id: UUID,
    service: AdminService = Depends(_service),
) -> AdminScholarshipDetailResponse:
    return await service.get_scholarship(scholarship_id)


@router.patch("/scholarships/{scholarship_id}", response_model=AdminScholarshipDetailResponse)
async def admin_patch_scholarship(
    scholarship_id: UUID,
    data: AdminScholarshipUpdate,
    service: AdminService = Depends(_service),
) -> AdminScholarshipDetailResponse:
    return await service.update_scholarship(scholarship_id, data)
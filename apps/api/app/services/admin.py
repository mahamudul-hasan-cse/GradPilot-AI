from datetime import UTC, datetime
from uuid import UUID

from fastapi import HTTPException, status
from sqlalchemy import func, or_, select
from sqlalchemy.ext.asyncio import AsyncSession

from app.models.application import Application
from app.models.scholarship import Scholarship
from app.models.student_profile import StudentProfile
from app.models.user import User
from app.repositories.scholarship import ScholarshipRepository
from app.repositories.user import UserRepository
from app.schemas.admin import (
    AdminOverviewResponse,
    AdminProfileSummary,
    AdminScholarshipDetailResponse,
    AdminScholarshipListItem,
    AdminScholarshipUpdate,
    AdminUserDetailResponse,
    AdminUserListItem,
    AdminUserUpdate,
)
from app.schemas.common import PaginatedResponse
from app.services.scholarship_verification import (
    DeadlineStatus,
    ScholarshipRecord,
    scholarship_status,
    scholarship_status_label,
)


def _scholarship_list_item(row: Scholarship) -> AdminScholarshipListItem:
    return AdminScholarshipListItem(
        id=row.id,
        title=row.title,
        provider=row.provider,
        country=row.country,
        deadline=row.deadline,
        opens_on=row.opens_on,
        deadline_status=row.deadline_status,
        is_active=row.is_active,
        created_at=row.created_at,
        status=scholarship_status(row),
        status_label=scholarship_status_label(row),
    )


def _validate_scholarship_patch(existing: Scholarship, patch: AdminScholarshipUpdate) -> None:
    """Apply patch in memory and validate against catalogue rules."""
    merged = {
        "title": existing.title,
        "provider": existing.provider,
        "deadline": existing.deadline,
        "opens_on": existing.opens_on,
        "opens_text": existing.opens_text,
        "dates_vary_by": existing.dates_vary_by,
        "status_until": existing.status_until,
        "dates_note": existing.dates_note,
        "deadline_status": existing.deadline_status,
        "is_active": existing.is_active,
    }
    for key, value in patch.model_dump(exclude_unset=True).items():
        merged[key] = value

    deadline_status: DeadlineStatus | None = merged.get("deadline_status")
    deadline = merged.get("deadline")
    opens_on = merged.get("opens_on")
    dates_vary_by = merged.get("dates_vary_by")

    if deadline_status == "unannounced" and (deadline or opens_on):
        raise HTTPException(
            status_code=status.HTTP_422_UNPROCESSABLE_ENTITY,
            detail="unannounced entries must not include a guessed date",
        )
    if dates_vary_by and deadline:
        raise HTTPException(
            status_code=status.HTTP_422_UNPROCESSABLE_ENTITY,
            detail="entries whose dates vary must not store one example date as the deadline",
        )
    if opens_on and deadline and opens_on > deadline:
        raise HTTPException(
            status_code=status.HTTP_422_UNPROCESSABLE_ENTITY,
            detail="opens_on must not be after the deadline",
        )

    if patch.deadline_status is not None or any(
        patch.model_dump(exclude_unset=True).get(k) is not None
        for k in ("deadline", "opens_on", "dates_vary_by", "title", "provider")
    ):
        checked_at = existing.last_checked_at or datetime.now(UTC)
        effective_status = deadline_status or existing.deadline_status or "unannounced"
        try:
            ScholarshipRecord(
                external_id=existing.external_id or f"admin-{existing.id}",
                title=merged["title"],
                provider=merged["provider"],
                country=existing.country,
                amount=existing.amount,
                currency=existing.currency or "USD",
                description=existing.description,
                eligibility=existing.eligibility,
                deadline=deadline,
                opens_on=opens_on,
                opens_text=merged.get("opens_text"),
                dates_vary_by=dates_vary_by,
                status_until=merged.get("status_until"),
                dates_note=merged.get("dates_note"),
                application_url=existing.application_url,
                source_url=existing.source_url or "https://example.com/catalogue",
                last_checked_at=checked_at,
                deadline_status=effective_status,
                degree_level=existing.degree_level,
                funding_type=existing.funding_type,
                minimum_gpa=existing.minimum_gpa,
                minimum_ielts=existing.minimum_ielts,
                research_required=existing.research_required,
                work_experience_required_years=existing.work_experience_required_years,
                eligible_nationalities=existing.eligible_nationalities,
                eligible_majors=existing.eligible_majors,
                is_active=merged.get("is_active", existing.is_active),
            )
        except ValueError as exc:
            raise HTTPException(
                status_code=status.HTTP_422_UNPROCESSABLE_ENTITY,
                detail=str(exc),
            ) from exc


class AdminService:
    def __init__(self, db: AsyncSession):
        self.db = db
        self.users = UserRepository(db)
        self.scholarships = ScholarshipRepository(db)

    async def overview(self) -> AdminOverviewResponse:
        users_total = await self.db.scalar(select(func.count()).select_from(User)) or 0
        users_active = (
            await self.db.scalar(
                select(func.count()).select_from(User).where(User.is_active.is_(True)),
            )
            or 0
        )
        applications_total = await self.db.scalar(select(func.count()).select_from(Application)) or 0
        scholarships_total = await self.db.scalar(select(func.count()).select_from(Scholarship)) or 0

        rows = (await self.db.execute(select(Scholarship).where(Scholarship.is_active.is_(True)))).scalars().all()
        scholarships_open = sum(1 for row in rows if scholarship_status(row) == "open")

        return AdminOverviewResponse(
            users_total=users_total,
            users_active=users_active,
            applications_total=applications_total,
            scholarships_total=scholarships_total,
            scholarships_open=scholarships_open,
        )

    async def list_users(
        self,
        *,
        q: str | None,
        skip: int,
        limit: int,
    ) -> PaginatedResponse[AdminUserListItem]:
        stmt = select(User)
        count_stmt = select(func.count()).select_from(User)
        if q:
            pattern = f"%{q.strip()}%"
            clause = or_(User.email.ilike(pattern), User.full_name.ilike(pattern))
            stmt = stmt.where(clause)
            count_stmt = count_stmt.where(clause)

        total = await self.db.scalar(count_stmt) or 0
        result = await self.db.execute(
            stmt.order_by(User.created_at.desc()).offset(skip).limit(limit),
        )
        items = [AdminUserListItem.model_validate(row) for row in result.scalars().all()]
        return PaginatedResponse(items=items, total=total, skip=skip, limit=limit)

    async def get_user(self, user_id: UUID) -> AdminUserDetailResponse:
        user = await self.users.get_by_id(user_id)
        if user is None:
            raise HTTPException(status_code=status.HTTP_404_NOT_FOUND, detail="User not found")

        profile_row = await self.db.scalar(
            select(StudentProfile).where(StudentProfile.user_id == user_id),
        )
        profile = None
        if profile_row:
            profile = AdminProfileSummary(
                nationality=profile_row.nationality,
                current_country=profile_row.current_country,
                education_level=profile_row.education_level,
                field_of_study=profile_row.field_of_study,
                target_countries=profile_row.target_countries,
                target_degree=profile_row.target_degree,
                updated_at=profile_row.updated_at,
            )

        application_count = (
            await self.db.scalar(
                select(func.count()).select_from(Application).where(Application.user_id == user_id),
            )
            or 0
        )

        last_application_at = await self.db.scalar(
            select(func.max(Application.updated_at)).where(Application.user_id == user_id),
        )
        last_activity_at = user.updated_at
        for candidate in (profile_row.updated_at if profile_row else None, last_application_at):
            if candidate and (last_activity_at is None or candidate > last_activity_at):
                last_activity_at = candidate

        return AdminUserDetailResponse(
            id=user.id,
            email=user.email,
            full_name=user.full_name,
            role=user.role,
            is_active=user.is_active,
            is_verified=user.is_verified,
            created_at=user.created_at,
            updated_at=user.updated_at,
            profile=profile,
            application_count=application_count,
            last_activity_at=last_activity_at,
        )

    async def update_user(self, actor: User, user_id: UUID, data: AdminUserUpdate) -> AdminUserDetailResponse:
        if actor.id == user_id:
            if data.role is not None and data.role != actor.role:
                raise HTTPException(
                    status_code=status.HTTP_400_BAD_REQUEST,
                    detail="You cannot change your own role",
                )
            if data.is_active is not None and not data.is_active:
                raise HTTPException(
                    status_code=status.HTTP_400_BAD_REQUEST,
                    detail="You cannot deactivate your own account",
                )

        user = await self.users.get_by_id(user_id)
        if user is None:
            raise HTTPException(status_code=status.HTTP_404_NOT_FOUND, detail="User not found")

        if data.is_active is not None:
            user.is_active = data.is_active
        if data.role is not None:
            user.role = data.role

        await self.users.update(user)
        return await self.get_user(user_id)

    async def list_scholarships(
        self,
        *,
        q: str | None,
        deadline_status: str | None,
        skip: int,
        limit: int,
    ) -> PaginatedResponse[AdminScholarshipListItem]:
        stmt = select(Scholarship)
        count_stmt = select(func.count()).select_from(Scholarship)
        if q:
            pattern = f"%{q.strip()}%"
            clause = or_(Scholarship.title.ilike(pattern), Scholarship.provider.ilike(pattern))
            stmt = stmt.where(clause)
            count_stmt = count_stmt.where(clause)
        if deadline_status:
            stmt = stmt.where(Scholarship.deadline_status == deadline_status)
            count_stmt = count_stmt.where(Scholarship.deadline_status == deadline_status)

        total = await self.db.scalar(count_stmt) or 0
        result = await self.db.execute(
            stmt.order_by(Scholarship.updated_at.desc()).offset(skip).limit(limit),
        )
        items = [_scholarship_list_item(row) for row in result.scalars().all()]
        return PaginatedResponse(items=items, total=total, skip=skip, limit=limit)

    async def get_scholarship(self, scholarship_id: UUID) -> AdminScholarshipDetailResponse:
        row = await self.scholarships.get_by_id(scholarship_id)
        if row is None:
            raise HTTPException(status_code=status.HTTP_404_NOT_FOUND, detail="Scholarship not found")
        base = AdminScholarshipDetailResponse.model_validate(row)
        return base.model_copy(update={"status_until": row.status_until, "updated_at": row.updated_at})

    async def update_scholarship(
        self,
        scholarship_id: UUID,
        data: AdminScholarshipUpdate,
    ) -> AdminScholarshipDetailResponse:
        row = await self.scholarships.get_by_id(scholarship_id)
        if row is None:
            raise HTTPException(status_code=status.HTTP_404_NOT_FOUND, detail="Scholarship not found")

        if not data.model_fields_set:
            return await self.get_scholarship(scholarship_id)

        _validate_scholarship_patch(row, data)

        for field in data.model_fields_set:
            setattr(row, field, getattr(data, field))

        await self.scholarships.update(row)
        return await self.get_scholarship(scholarship_id)
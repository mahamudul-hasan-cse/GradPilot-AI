from fastapi import HTTPException, status
from sqlalchemy.exc import IntegrityError
from sqlalchemy.ext.asyncio import AsyncSession

from app.models.waitlist_entry import WaitlistEntry
from app.repositories.waitlist import WaitlistRepository
from app.schemas.public import WaitlistSignupRequest, WaitlistSignupResponse

ALLOWED_WAITLIST_PLANS = frozenset({"programme_eligibility_check"})
CONSENT_VERSION = "2025-12-22"


class WaitlistService:
    def __init__(self, db: AsyncSession):
        self.repo = WaitlistRepository(db)

    async def signup(self, data: WaitlistSignupRequest) -> WaitlistSignupResponse:
        if data.plan_id not in ALLOWED_WAITLIST_PLANS:
            raise HTTPException(status_code=status.HTTP_422_UNPROCESSABLE_ENTITY, detail="Unknown waitlist plan")
        if not data.consent:
            raise HTTPException(
                status_code=status.HTTP_422_UNPROCESSABLE_ENTITY,
                detail="You must agree to be contacted about the waitlist",
            )

        email = data.email.strip().lower()
        existing = await self.repo.get_by_email_and_plan(email, data.plan_id)
        if existing:
            return WaitlistSignupResponse(
                status="already_registered",
                message="This email is already on the waitlist for this offering.",
            )

        entry = WaitlistEntry(
            email=email,
            plan_id=data.plan_id,
            consent_given=True,
            consent_version=CONSENT_VERSION,
            source=data.source,
        )
        try:
            await self.repo.create(entry)
        except IntegrityError:
            return WaitlistSignupResponse(
                status="already_registered",
                message="This email is already on the waitlist for this offering.",
            )

        return WaitlistSignupResponse(
            status="registered",
            message=(
                "You are on the waitlist for optional paid extras. Core access remains free at launch; "
                "we will email you before anything is charged."
            ),
        )
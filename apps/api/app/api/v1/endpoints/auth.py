from fastapi import APIRouter, BackgroundTasks, Depends, Request, status
from sqlalchemy.ext.asyncio import AsyncSession

from app.core.dependencies import get_current_active_user
from app.db.session import get_db
from app.models.user import User
from app.schemas.auth import (
    AccountDeletionRequest,
    PasswordResetComplete,
    PasswordResetRequest,
    PasswordResetRequestResponse,
    PasswordResetStatusResponse,
    RefreshTokenRequest,
    TokenResponse,
    UserLogin,
    UserRegister,
    UserResponse,
)
from app.schemas.common import MessageResponse
from app.services.account_deletion import AccountDeletionService
from app.services.auth import AuthService
from app.services.password_reset import PasswordResetService, deliver_password_reset

router = APIRouter(prefix="/auth", tags=["Authentication"])


@router.post("/register", response_model=UserResponse, status_code=status.HTTP_201_CREATED)
async def register(data: UserRegister, db: AsyncSession = Depends(get_db)) -> UserResponse:
    service = AuthService(db)
    return await service.register(data)


@router.post("/login", response_model=TokenResponse)
async def login(
    data: UserLogin,
    request: Request,
    db: AsyncSession = Depends(get_db),
) -> TokenResponse:
    service = AuthService(db)
    client_host = request.client.host if request.client else None
    return await service.login(data, client_host=client_host)


@router.post("/refresh", response_model=TokenResponse)
async def refresh_token(
    data: RefreshTokenRequest,
    db: AsyncSession = Depends(get_db),
) -> TokenResponse:
    service = AuthService(db)
    return await service.refresh_token(data.refresh_token)


@router.get("/me", response_model=UserResponse)
async def get_me(
    current_user: User = Depends(get_current_active_user),
    db: AsyncSession = Depends(get_db),
) -> UserResponse:
    service = AuthService(db)
    return await service.get_current_user_profile(current_user)


@router.post("/logout", response_model=MessageResponse)
async def logout() -> MessageResponse:
    # Stateless JWT — client discards tokens; endpoint provided for API symmetry.
    return MessageResponse(message="Successfully logged out")


@router.get("/password-reset/status", response_model=PasswordResetStatusResponse)
async def password_reset_status() -> PasswordResetStatusResponse:
    return PasswordResetService.status()


@router.post("/password-reset/request", response_model=PasswordResetRequestResponse)
async def request_password_reset(
    data: PasswordResetRequest,
    request: Request,
    background_tasks: BackgroundTasks,
    db: AsyncSession = Depends(get_db),
) -> PasswordResetRequestResponse:
    service = PasswordResetService(db)
    client_host = request.client.host if request.client else None
    response = await service.request_reset(data, client_host=client_host)
    if response.email_delivery_available:
        background_tasks.add_task(deliver_password_reset, data.email)
    return response


@router.post("/password-reset/complete", response_model=MessageResponse)
async def complete_password_reset(
    data: PasswordResetComplete,
    db: AsyncSession = Depends(get_db),
) -> MessageResponse:
    service = PasswordResetService(db)
    await service.complete_reset(data)
    return MessageResponse(message="Password updated. You can sign in with your new password.")


@router.post("/account/delete", response_model=MessageResponse)
async def delete_account(
    data: AccountDeletionRequest,
    current_user: User = Depends(get_current_active_user),
    db: AsyncSession = Depends(get_db),
) -> MessageResponse:
    """Permanently delete the signed-in user, their data and their uploaded files."""
    await AccountDeletionService(db).delete_account(current_user, data)
    return MessageResponse(message="Account deleted")

from __future__ import annotations


from fastapi import APIRouter, Depends, Header, Query, Request, Response, status
from fastapi.security import HTTPAuthorizationCredentials
from sqlalchemy.orm import Session

from app.core.database import get_db
from app.core.config import get_settings

from .dependencies import get_current_user, require_permission
from .models import User
from . import service, google_login
from .schemas import AuthAuditRead, CustomerCreate, LoginRequest, PasswordChange, RefreshRequest, RoleCreate, RoleRead, GoogleLoginConfig, GoogleChallengeRead, GoogleLoginRequest, TokenResponse, UserCreate, UserRead, UserUpdate

router = APIRouter(prefix="/auth", tags=["authentication"])
admin_router = APIRouter(prefix="/admin", tags=["administration"])


def _browser_cookie(request: Request) -> tuple[str, bool]:
    local_http = (
        get_settings().environment == "development"
        and request.url.scheme == "http"
        and request.url.hostname in {"localhost", "127.0.0.1", "::1"}
    )
    return ("netbot_session_local", False) if local_http else ("__Host-netbot_session", True)


def _remember_browser(request: Request, response: Response, tokens: TokenResponse) -> TokenResponse:
    if request.headers.get("X-Netbot-Browser") == "1":
        name, secure = _browser_cookie(request)
        response.set_cookie(
            name, f"{tokens.access_token}~{tokens.refresh_token}",
            max_age=get_settings().access_token_expire_minutes * 60,
            httponly=True, secure=secure, samesite="strict", path="/",
        )
    return tokens


@router.post("/login", response_model=TokenResponse)
def login(data: LoginRequest, request: Request, response: Response,
          db: Session = Depends(get_db)) -> TokenResponse:
    return _remember_browser(request, response, service.login(data, db))


@router.get("/google/config", response_model=GoogleLoginConfig)
def google_config() -> GoogleLoginConfig:
    return google_login.configuration()


@router.post("/google/challenge", response_model=GoogleChallengeRead)
def google_challenge(db: Session = Depends(get_db)) -> GoogleChallengeRead:
    return google_login.challenge(db)


@router.post("/google", response_model=TokenResponse)
def google_sign_in(data: GoogleLoginRequest, request: Request, response: Response,
                   db: Session = Depends(get_db)) -> TokenResponse:
    return _remember_browser(request, response, google_login.login(data, db))


@router.get("/session", response_model=TokenResponse, status_code=status.HTTP_200_OK)
def browser_session(request: Request,
                    browser: str | None = Header(default=None, alias="X-Netbot-Browser"),
                    db: Session = Depends(get_db)) -> TokenResponse | Response:
    name, _ = _browser_cookie(request)
    access, _, refresh_token = request.cookies.get(name, "").partition("~")
    if browser != "1" or not access or not refresh_token:
        return Response(status_code=status.HTTP_204_NO_CONTENT)
    get_current_user(HTTPAuthorizationCredentials(scheme="Bearer", credentials=access), db)
    return TokenResponse(access_token=access, refresh_token=refresh_token)


@router.get("/google/config", response_model=GoogleLoginConfig)
def google_config() -> GoogleLoginConfig:
    return google_login.configuration()


@router.post("/google/challenge", response_model=GoogleChallengeRead)
def google_challenge(db: Session = Depends(get_db)) -> GoogleChallengeRead:
    return google_login.challenge(db)


@router.post("/google", response_model=TokenResponse)
def google_sign_in(data: GoogleLoginRequest, db: Session = Depends(get_db)) -> TokenResponse:
    return google_login.login(data, db)


@router.post("/refresh", response_model=TokenResponse)
def refresh(data: RefreshRequest, db: Session = Depends(get_db)) -> TokenResponse:
    return service.refresh(data, db)


@router.post("/logout", status_code=status.HTTP_204_NO_CONTENT)
def logout(data: RefreshRequest, request: Request, response: Response,
           db: Session = Depends(get_db)) -> None:
    service.logout(data, db)
    name, secure = _browser_cookie(request)
    if request.cookies.get(name, "").partition("~")[2] == data.refresh_token:
        response.delete_cookie(name, path="/", httponly=True, secure=secure, samesite="strict")


@router.post("/password", status_code=status.HTTP_204_NO_CONTENT)
def change_password(data: PasswordChange, user: User = Depends(get_current_user), db: Session = Depends(get_db)) -> None:
    return service.change_own_password(data, db, user)


@router.get("/me", response_model=UserRead)
def current_user(user: User = Depends(get_current_user)) -> UserRead:
    return service.user_read(user)


@admin_router.get("/users", response_model=list[UserRead])
def list_users(db: Session = Depends(get_db), actor: User = Depends(require_permission("users:read"))) -> list[UserRead]:
    return service.list_users(db, actor)


@admin_router.post("/users", response_model=UserRead, status_code=status.HTTP_201_CREATED)
def create_user(data: UserCreate, db: Session = Depends(get_db), actor: User = Depends(require_permission("users:manage"))) -> UserRead:
    return service.create_user(data, db, actor)


@admin_router.post("/users/customers", response_model=UserRead, status_code=status.HTTP_201_CREATED)
def create_customer(data: CustomerCreate, db: Session = Depends(get_db),
                    actor: User = Depends(require_permission("users:manage"))) -> UserRead:
    return service.create_customer(data, db, actor)


@admin_router.patch("/users/{user_id}", response_model=UserRead)
def update_user(user_id: int, data: UserUpdate, db: Session = Depends(get_db), actor: User = Depends(require_permission("users:manage"))) -> UserRead:
    return service.update_user(user_id, data, db, actor)


@admin_router.post("/users/{user_id}/unlock", response_model=UserRead)
def unlock_user(user_id: int, db: Session = Depends(get_db), actor: User = Depends(require_permission("users:manage"))) -> UserRead:
    return service.unlock_user(user_id, db, actor)


@admin_router.get("/roles", response_model=list[RoleRead])
def list_roles(db: Session = Depends(get_db), actor: User = Depends(require_permission("roles:manage"))) -> list[RoleRead]:
    return service.list_roles(db, actor)


@admin_router.post("/roles", response_model=RoleRead, status_code=status.HTTP_201_CREATED)
def create_role(data: RoleCreate, db: Session = Depends(get_db), actor: User = Depends(require_permission("roles:manage"))) -> RoleRead:
    return service.create_role(data, db, actor)


@admin_router.get("/auth-audit", response_model=list[AuthAuditRead])
def list_auth_audit(db: Session = Depends(get_db), actor: User = Depends(require_permission("auth:audit:read")),
                    limit: int = Query(default=50, ge=1, le=100), offset: int = Query(default=0, ge=0)):
    return service.list_audit(db, actor, limit=limit, offset=offset)

"""Administrator and learner session endpoints.

Routes (all under ``/api/v1/auth``):

* ``GET /session`` — minimal status plus CSRF bootstrap; never a learner list.
* ``GET /accounts`` — role-specific sign-in names, without private account data.
* ``POST /login`` — opaque session cookie on valid credentials for the requested role.
* ``POST /password`` — adult password change and session replacement.
* ``POST /logout`` — immediate revocation of the presenting session.

State-changing requests require the ``X-CSRF-Token`` header and a passing
``Origin`` check. Cookies are ``HttpOnly`` (session) and ``SameSite=Lax``;
``Secure`` follows the configured public origin so loopback development over
plain HTTP keeps working while HTTPS deployments set it. Login attempts are
rate-limited per client address. A missing or placeholder ``SESSION_SECRET``
fails closed with 500; the liveness probe stays exempt.
"""

from __future__ import annotations

import hmac
import math
import secrets
from typing import Literal, cast
from urllib.parse import urlsplit
from uuid import UUID

from fastapi import APIRouter, HTTPException, Request, Response, status
from pydantic import BaseModel, ConfigDict, Field, SecretStr
from sqlalchemy import select, update
from sqlalchemy.engine import Engine
from sqlalchemy.orm import Session

from math_tutor import auth as auth_service
from math_tutor import settings
from math_tutor.adapters.db.models import Administrator, DeviceSession, Learner

router = APIRouter(prefix="/api/v1/auth", tags=["auth"])

SESSION_COOKIE = "mt_session"
ANON_CSRF_COOKIE = "mt_csrf_anon"
CSRF_HEADER = "x-csrf-token"

_NOT_CONFIGURED = "Server authentication is not configured."
_BAD_CREDENTIALS = "Invalid login name or password."
_NOT_AUTHENTICATED = "Not authenticated."
_CSRF_FAILED = "CSRF validation failed."
_ORIGIN_REJECTED = "Origin not allowed."
_RATE_LIMITED = "Too many login attempts. Try again later."


class LoginRequest(BaseModel):
    """Credentials bound to the administrator or learner sign-in screen."""

    model_config = ConfigDict(frozen=True)

    login_name: str = Field(min_length=1, max_length=64)
    password: str = Field(min_length=1, max_length=auth_service.MAX_ADMIN_PASSWORD_LENGTH)
    role: Literal["adult", "learner"]


class SignInAccount(BaseModel):
    """A deliberately public name for selecting the intended sign-in account."""

    model_config = ConfigDict(frozen=True, extra="forbid")

    login_name: str
    role: Literal["adult", "learner"]


class PasswordChangeRequest(BaseModel):
    """Write-only credentials for a signed-in administrator password change."""

    model_config = ConfigDict(frozen=True, extra="forbid")

    current_password: SecretStr = Field(
        min_length=1, max_length=auth_service.MAX_ADMIN_PASSWORD_LENGTH, repr=False
    )
    new_password: SecretStr = Field(
        min_length=1, max_length=auth_service.MAX_ADMIN_PASSWORD_LENGTH, repr=False
    )
    password_confirmation: SecretStr = Field(
        min_length=1, max_length=auth_service.MAX_ADMIN_PASSWORD_LENGTH, repr=False
    )


class SessionStatus(BaseModel):
    """Minimal session state plus the CSRF token the client must echo.

    Never carries password hashes, opaque token hashes, or learner lists.
    """

    model_config = ConfigDict(frozen=True)

    authenticated: bool
    role: Literal["adult", "learner"] | None = None
    login_name: str | None = None
    learner_id: UUID | None = None
    csrf_token: str
    setup_required: bool = False


class LogoutResponse(BaseModel):
    """Result of revoking the presenting session."""

    model_config = ConfigDict(frozen=True)

    authenticated: bool = False


def require_secret() -> str:
    """Return the session secret or fail closed when it is unconfigured."""

    try:
        settings.app_public_origin()
        return settings.session_secret()
    except ValueError:
        raise HTTPException(
            status_code=status.HTTP_500_INTERNAL_SERVER_ERROR,
            detail=_NOT_CONFIGURED,
        ) from None


def secure_cookies() -> bool:
    """Use the Secure cookie flag outside loopback development."""

    return urlsplit(settings.app_public_origin()).scheme == "https"


def origin_allowed(request: Request) -> bool:
    """Accept missing Origin (non-browser clients); otherwise same-origin only.

    Host must match configured authority. An explicit Origin must match the
    full configured origin, including scheme and port; caller-controlled Host
    and forwarding headers never expand the allowlist.
    """

    public = settings.app_public_origin()
    return request.headers.get("host", "").lower() == urlsplit(public).netloc and (
        request.headers.get("origin") in (None, public)
    )


def csrf_matches(presented: str | None, expected: str) -> bool:
    """Reject malformed headers without compare_digest raising on Unicode."""

    return (
        presented is not None and presented.isascii() and hmac.compare_digest(presented, expected)
    )


def engine_for(request: Request) -> Engine:
    """Return the application's database engine."""

    return cast(Engine, request.app.state.engine)


def client_key(request: Request) -> str:
    """Return the rate-limit key for this caller."""

    if request.client is not None:
        return request.client.host
    return "unknown"


def set_session_cookie(response: Response, token: str, max_age: int) -> None:
    """Store the opaque session token with the T02 cookie contract."""

    response.set_cookie(
        SESSION_COOKIE,
        token,
        max_age=max_age,
        path="/",
        httponly=True,
        samesite="lax",
        secure=secure_cookies(),
    )


def set_anon_csrf_cookie(response: Response, token: str) -> None:
    """Store the anonymous bootstrap token for double-submit login CSRF."""

    response.set_cookie(
        ANON_CSRF_COOKIE,
        token,
        max_age=auth_service.ANON_CSRF_LIFETIME_SECONDS,
        path="/",
        httponly=False,
        samesite="lax",
        secure=secure_cookies(),
    )


def mint_anon_csrf(secret: str) -> str:
    """Return a fresh anonymous bootstrap token signed with the secret."""

    return auth_service.sign_anon_csrf(secrets.token_urlsafe(24), secret)


def login_csrf_valid(request: Request, secret: str) -> bool:
    """Bind reauthentication to its current session, or login to its bootstrap."""

    presented = request.headers.get(CSRF_HEADER)
    token = request.cookies.get(SESSION_COOKIE)
    if token:
        with Session(engine_for(request)) as db:
            row = auth_service.get_valid_session(db, token)
            if row is not None:
                return csrf_matches(presented, row.csrf_token)
    bootstrap = request.cookies.get(ANON_CSRF_COOKIE)
    return (
        bootstrap is not None
        and bootstrap.isascii()
        and csrf_matches(presented, bootstrap)
        and auth_service.verify_anon_csrf(bootstrap, secret)
    )


@router.get(
    "/session",
    response_model=SessionStatus,
    response_model_exclude_none=True,
    response_model_exclude_defaults=True,
)
def get_session(request: Request, response: Response) -> SessionStatus:
    """Report minimal session state and bootstrap a CSRF token."""

    secret = require_secret()
    token = request.cookies.get(SESSION_COOKIE)
    if token:
        with Session(engine_for(request)) as db:
            row = auth_service.get_valid_session(db, token)
            if row is not None:
                login_name = row.administrator.login_name if row.administrator is not None else None
                if row.learner_id:
                    learner = db.get(Learner, row.learner_id)
                    login_name = learner.alias if learner else None
                return SessionStatus(
                    authenticated=True,
                    role=cast(Literal["adult", "learner"], row.role),
                    login_name=login_name,
                    learner_id=row.learner_id,
                    csrf_token=row.csrf_token,
                )
        response.delete_cookie(SESSION_COOKIE, path="/")
    anon = mint_anon_csrf(secret)
    set_anon_csrf_cookie(response, anon)
    with Session(engine_for(request)) as db:
        needs_setup = auth_service.setup_required(db)
    return SessionStatus(authenticated=False, csrf_token=anon, setup_required=needs_setup)


@router.get("/accounts", response_model=list[SignInAccount])
def sign_in_accounts(request: Request, role: Literal["adult", "learner"]) -> list[SignInAccount]:
    """List only sign-in names for the requested role, including before login."""

    require_secret()
    if not origin_allowed(request):
        raise HTTPException(status_code=status.HTTP_403_FORBIDDEN, detail=_ORIGIN_REJECTED)
    with Session(engine_for(request)) as db:
        names = (
            db.scalars(select(Administrator.login_name).order_by(Administrator.login_name)).all()
            if role == "adult"
            else db.scalars(
                select(Learner.alias)
                .where(
                    Learner.enabled.is_(True),
                    Learner.deleted_at.is_(None),
                    Learner.password_hash.is_not(None),
                )
                .order_by(Learner.alias_key)
            ).all()
        )
        return [SignInAccount(login_name=name, role=role) for name in names]


@router.post(
    "/login",
    response_model=SessionStatus,
    response_model_exclude_none=True,
    response_model_exclude_defaults=True,
)
def login(credentials: LoginRequest, request: Request, response: Response) -> SessionStatus:
    """Authenticate one account and recheck its credentials before issuing a cookie."""

    secret = require_secret()
    if not origin_allowed(request):
        raise HTTPException(status_code=status.HTTP_403_FORBIDDEN, detail=_ORIGIN_REJECTED)
    if not login_csrf_valid(request, secret):
        raise HTTPException(status_code=status.HTTP_403_FORBIDDEN, detail=_CSRF_FAILED)
    retry_after = auth_service.register_login_attempt(client_key(request))
    if retry_after is not None:
        raise HTTPException(
            status_code=status.HTTP_429_TOO_MANY_REQUESTS,
            detail=_RATE_LIMITED,
            headers={"Retry-After": str(max(1, math.ceil(retry_after)))},
        )
    with Session(engine_for(request)) as db:
        account: Administrator | Learner | None = auth_service.authenticate_admin(
            db, credentials.login_name, credentials.password
        )
        if account is None:
            account = auth_service.authenticate_learner(
                db, credentials.login_name, credentials.password
            )
        if account is None:
            raise HTTPException(status_code=status.HTTP_401_UNAUTHORIZED, detail=_BAD_CREDENTIALS)
        # End the read snapshot after password verification. The short write
        # transaction rechecks the hash so a concurrent reset cannot be bypassed.
        account_id, password_hash = account.id, account.password_hash
        is_administrator = isinstance(account, Administrator)
        db.rollback()
        db.connection(execution_options={"sqlite_begin_immediate": True})
        account = (
            db.get(Administrator, account_id, populate_existing=True)
            if is_administrator
            else db.get(Learner, account_id, populate_existing=True)
        )
        if (
            account is None
            or account.password_hash != password_hash
            or (
                isinstance(account, Learner)
                and (not account.enabled or account.deleted_at is not None)
            )
        ):
            raise HTTPException(status_code=status.HTTP_401_UNAUTHORIZED, detail=_BAD_CREDENTIALS)
        account_role = "adult" if isinstance(account, Administrator) else "learner"
        if credentials.role != account_role:
            destination = "Administrator" if account_role == "adult" else "Learner"
            raise HTTPException(
                status_code=status.HTTP_403_FORBIDDEN,
                detail=f"Use {destination} sign-in for this account.",
            )
        previous = request.cookies.get(SESSION_COOKIE)
        if previous:
            old_session = auth_service.get_valid_session(db, previous)
            if old_session is not None:
                auth_service.revoke_session(db, old_session)
        if isinstance(account, Administrator):
            row, token = auth_service.create_device_session(db, account)
            name = account.login_name
        else:
            row, token = auth_service.create_learner_session(db, account)
            name = account.alias
        role = cast(Literal["adult", "learner"], row.role)
        learner_id = row.learner_id
        csrf = row.csrf_token
        max_age = max(1, int((row.expires_at - auth_service.utcnow()).total_seconds()))
        db.commit()
    set_session_cookie(response, token, max_age)
    response.delete_cookie(ANON_CSRF_COOKIE, path="/")
    return SessionStatus(
        authenticated=True, role=role, login_name=name, learner_id=learner_id, csrf_token=csrf
    )


@router.post(
    "/password",
    response_model=SessionStatus,
    response_model_exclude_none=True,
    response_model_exclude_defaults=True,
)
def change_password(
    body: PasswordChangeRequest, request: Request, response: Response
) -> SessionStatus:
    """Change the administrator's password and replace all their signed-in sessions."""

    require_secret()
    if not origin_allowed(request):
        raise HTTPException(status_code=status.HTTP_403_FORBIDDEN, detail=_ORIGIN_REJECTED)
    token = request.cookies.get(SESSION_COOKIE, "")
    with Session(engine_for(request)) as db:
        current = auth_service.get_valid_session(db, token)
        if current is None:
            raise HTTPException(status_code=status.HTTP_401_UNAUTHORIZED, detail=_NOT_AUTHENTICATED)
        if current.role != "adult" or current.administrator is None:
            raise HTTPException(
                status_code=status.HTTP_403_FORBIDDEN, detail="Adult access required."
            )
        if not csrf_matches(request.headers.get(CSRF_HEADER), current.csrf_token):
            raise HTTPException(status_code=status.HTTP_403_FORBIDDEN, detail=_CSRF_FAILED)
        retry_after = auth_service.register_login_attempt("password:" + client_key(request))
        if retry_after is not None:
            raise HTTPException(
                status_code=status.HTTP_429_TOO_MANY_REQUESTS,
                detail="Too many password change attempts. Try again later.",
                headers={"Retry-After": str(max(1, math.ceil(retry_after)))},
            )
        verified_admin = current.administrator
        account_id, previous_hash = verified_admin.id, verified_admin.password_hash
        if not auth_service.verify_password(
            previous_hash, body.current_password.get_secret_value()
        ):
            raise HTTPException(
                status_code=status.HTTP_403_FORBIDDEN, detail="The current password is incorrect."
            )
        password = body.new_password.get_secret_value()
        if password != body.password_confirmation.get_secret_value():
            raise HTTPException(status_code=422, detail="The new passwords do not match.")
        try:
            auth_service.validate_admin_credentials(verified_admin.login_name, password)
        except ValueError as error:
            raise HTTPException(status_code=422, detail=str(error)) from None
        password_hash = auth_service.hash_password(password)
        # Verification and expensive hashing run before the short write lock.
        # Recheck both session authority and the verified hash under that lock.
        db.rollback()
        db.connection(execution_options={"sqlite_begin_immediate": True})
        current = auth_service.get_valid_session(db, token)
        admin = db.get(Administrator, account_id, populate_existing=True)
        if (
            current is None
            or current.role != "adult"
            or current.administrator_id != account_id
            or admin is None
            or admin.password_hash != previous_hash
        ):
            raise HTTPException(status_code=status.HTTP_401_UNAUTHORIZED, detail=_NOT_AUTHENTICATED)
        if not csrf_matches(request.headers.get(CSRF_HEADER), current.csrf_token):
            raise HTTPException(status_code=status.HTTP_403_FORBIDDEN, detail=_CSRF_FAILED)
        admin.password_hash = password_hash
        admin.local_only_password = len(password) < auth_service.PASSWORD_DOWNGRADE_GUARD_LENGTH
        admin.updated_at = auth_service.utcnow()
        db.execute(
            update(DeviceSession)
            .where(DeviceSession.administrator_id == account_id, DeviceSession.revoked_at.is_(None))
            .values(revoked_at=auth_service.utcnow())
        )
        row, replacement = auth_service.create_device_session(db, admin)
        name, csrf = admin.login_name, row.csrf_token
        max_age = max(1, int((row.expires_at - auth_service.utcnow()).total_seconds()))
        db.commit()
    set_session_cookie(response, replacement, max_age)
    response.delete_cookie(ANON_CSRF_COOKIE, path="/")
    return SessionStatus(authenticated=True, role="adult", login_name=name, csrf_token=csrf)


@router.post("/logout", response_model=LogoutResponse)
def logout(request: Request, response: Response) -> LogoutResponse:
    """Revoke the presenting session and clear its cookie."""

    require_secret()
    if not origin_allowed(request):
        raise HTTPException(status_code=status.HTTP_403_FORBIDDEN, detail=_ORIGIN_REJECTED)
    token = request.cookies.get(SESSION_COOKIE)
    if not token:
        raise HTTPException(status_code=status.HTTP_401_UNAUTHORIZED, detail=_NOT_AUTHENTICATED)
    with Session(engine_for(request)) as db:
        db.connection(execution_options={"sqlite_begin_immediate": True})
        row = auth_service.get_valid_session(db, token)
        if row is None:
            response.delete_cookie(SESSION_COOKIE, path="/")
            raise HTTPException(status_code=status.HTTP_401_UNAUTHORIZED, detail=_NOT_AUTHENTICATED)
        presented = request.headers.get(CSRF_HEADER)
        if not csrf_matches(presented, row.csrf_token):
            raise HTTPException(status_code=status.HTTP_403_FORBIDDEN, detail=_CSRF_FAILED)
        auth_service.revoke_session(db, row)
        db.commit()
    response.delete_cookie(SESSION_COOKIE, path="/")
    return LogoutResponse()

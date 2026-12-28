"""JWT authentication, workspace creation, and audit logging routes."""

from datetime import UTC, datetime, timedelta

import jwt
from fastapi import APIRouter, Depends, HTTPException, status
from passlib.context import CryptContext
from pydantic import BaseModel, EmailStr
from sqlalchemy import select
from sqlalchemy.ext.asyncio import AsyncSession

from app.core.config import settings
from app.core.database import get_db
from app.models.auth import AuditLog, User, Workspace, WorkspaceMember

router = APIRouter(prefix="/auth", tags=["auth"])
pwd_context = CryptContext(schemes=["bcrypt"], deprecated="auto")


class RegisterRequest(BaseModel):
    email: EmailStr
    full_name: str
    password: str
    workspace_name: str = "My Lab Workspace"


class LoginRequest(BaseModel):
    email: EmailStr
    password: str


def create_access_token(sub: str) -> str:
    exp = datetime.now(UTC) + timedelta(hours=24)
    return jwt.encode({"sub": sub, "exp": exp}, settings.jwt_secret, algorithm=settings.jwt_algorithm)


@router.post("/register", status_code=status.HTTP_201_CREATED)
async def register_user(payload: RegisterRequest, db: AsyncSession = Depends(get_db)) -> dict:
    existing = await db.execute(select(User).where(User.email == payload.email))
    if existing.scalar_one_or_none() is not None:
        raise HTTPException(status_code=409, detail="Email already registered.")

    user = User(
        email=payload.email,
        full_name=payload.full_name,
        hashed_password=pwd_context.hash(payload.password),
    )
    db.add(user)
    await db.flush()

    ws = Workspace(name=payload.workspace_name, owner_id=user.id)
    db.add(ws)
    await db.flush()

    db.add(WorkspaceMember(workspace_id=ws.id, user_id=user.id, role="owner"))
    db.add(
        AuditLog(
            workspace_id=ws.id,
            user_id=user.id,
            entity_type="workspace",
            entity_id=str(ws.id),
            action="created",
        )
    )
    await db.commit()
    return {
        "user_id": str(user.id),
        "workspace_id": str(ws.id),
        "access_token": create_access_token(str(user.id)),
        "token_type": "bearer",
    }


@router.post("/login")
async def login(payload: LoginRequest, db: AsyncSession = Depends(get_db)) -> dict:
    res = await db.execute(select(User).where(User.email == payload.email))
    user = res.scalar_one_or_none()
    if user is None or not pwd_context.verify(payload.password, user.hashed_password):
        raise HTTPException(status_code=401, detail="Invalid credentials.")
    return {"access_token": create_access_token(str(user.id)), "token_type": "bearer"}

from typing import Annotated

from fastapi import Cookie, Depends, HTTPException, status
from sqlalchemy import select
from sqlalchemy.orm import Session

from app.db import get_db
from app.models import ProjectMember, User
from app.security import read_session_token

SESSION_COOKIE = "groupproof_session"

DB = Annotated[Session, Depends(get_db)]


def current_user(
    db: DB, groupproof_session: Annotated[str | None, Cookie()] = None
) -> User:
    user_id = read_session_token(groupproof_session) if groupproof_session else None
    user = db.get(User, user_id) if user_id else None
    if user is None:
        raise HTTPException(status.HTTP_401_UNAUTHORIZED, "Sign in to continue.")
    return user


CurrentUser = Annotated[User, Depends(current_user)]


def require_member(project_id: int, db: DB, user: CurrentUser) -> ProjectMember:
    member = db.scalar(
        select(ProjectMember).where(
            ProjectMember.project_id == project_id,
            ProjectMember.user_id == user.id,
            ProjectMember.active.is_(True),
        )
    )
    if member is None:
        # 404 rather than 403 so project ids do not leak to non-members.
        raise HTTPException(status.HTTP_404_NOT_FOUND, "Project not found.")
    return member


Member = Annotated[ProjectMember, Depends(require_member)]


def require_owner(member: Member) -> ProjectMember:
    if member.role != "owner":
        raise HTTPException(status.HTTP_403_FORBIDDEN, "Only the project owner can do this.")
    return member


Owner = Annotated[ProjectMember, Depends(require_owner)]

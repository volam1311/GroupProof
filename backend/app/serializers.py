from sqlalchemy import select
from sqlalchemy.orm import Session

from app.models import ProjectMember
from app.schemas import MemberOut


def member_out(m: ProjectMember) -> MemberOut:
    return MemberOut(
        id=m.id,
        user_id=m.user_id,
        name=m.user.name,
        email=m.user.email,
        role=m.role,
        github_login=m.github_login,
        joined_at=m.joined_at,
    )


def active_members(db: Session, project_id: int) -> list[ProjectMember]:
    """Active members in a stable name order. Never ordered by how much evidence they have."""
    members = db.scalars(
        select(ProjectMember).where(
            ProjectMember.project_id == project_id, ProjectMember.active.is_(True)
        )
    ).all()
    return sorted(members, key=lambda m: (m.user.name.casefold(), m.id))


def member_names(db: Session, project_id: int) -> dict[int, str]:
    rows = db.scalars(select(ProjectMember).where(ProjectMember.project_id == project_id)).all()
    return {m.id: m.user.name for m in rows}

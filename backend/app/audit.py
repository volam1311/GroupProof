from sqlalchemy.orm import Session

from app.models import AuditLog


def record(
    db: Session,
    project_id: int,
    action: str,
    target_type: str,
    target_id: int | None = None,
    actor_user_id: int | None = None,
    **detail,
) -> None:
    db.add(
        AuditLog(
            project_id=project_id,
            actor_user_id=actor_user_id,
            action=action,
            target_type=target_type,
            target_id=target_id,
            detail=detail,
        )
    )

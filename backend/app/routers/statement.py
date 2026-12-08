import re

from fastapi import APIRouter, HTTPException, status
from fastapi.responses import Response
from sqlalchemy import select

from app import audit
from app.db import utcnow
from app.deps import DB, Member
from app.export_md import render, resolve_zone
from app.models import StatementSnapshot
from app.schemas import ExportIn, PeriodIn, SectionIn, SnapshotDetail, SnapshotOut, StatementOut
from app.serializers import member_names
from app.statement import build, get_or_create, section_for

router = APIRouter(prefix="/api/projects/{project_id}/statement", tags=["statement"])


@router.get("", response_model=StatementOut)
def read_statement(project_id: int, db: DB, member: Member) -> StatementOut:
    statement = get_or_create(db, member.project)
    db.commit()
    return build(db, member.project, statement, member)


@router.patch("/period", response_model=StatementOut)
def set_period(project_id: int, body: PeriodIn, db: DB, member: Member) -> StatementOut:
    if body.period_start and body.period_end and body.period_start > body.period_end:
        raise HTTPException(status.HTTP_400_BAD_REQUEST, "The period must start before it ends.")
    statement = get_or_create(db, member.project)
    statement.period_start = body.period_start
    statement.period_end = body.period_end
    audit.record(
        db, project_id, "statement.period_set", "statement", statement.id, member.user_id,
        start=body.period_start.isoformat() if body.period_start else None,
        end=body.period_end.isoformat() if body.period_end else None,
    )
    db.commit()
    return build(db, member.project, statement, member)


@router.put("/sections/me", response_model=StatementOut)
def edit_my_section(project_id: int, body: SectionIn, db: DB, member: Member) -> StatementOut:
    """A member edits only their own section. Changing the words clears their check."""
    statement = get_or_create(db, member.project)
    section = section_for(statement, member)
    if body.body != section.body:
        section.body = body.body
        section.updated_at = utcnow()
        was_checked = section.checked_at is not None
        section.checked_at = None
        audit.record(
            db, project_id, "statement.section_edited", "statement_section", section.id, member.user_id,
            cleared_check=was_checked,
        )
    db.commit()
    return build(db, member.project, statement, member)


@router.post("/sections/me/check", response_model=StatementOut)
def check_my_section(project_id: int, db: DB, member: Member) -> StatementOut:
    statement = get_or_create(db, member.project)
    section = section_for(statement, member)
    section.checked_at = utcnow()
    audit.record(db, project_id, "statement.section_checked", "statement_section", section.id, member.user_id)
    db.commit()
    return build(db, member.project, statement, member)


@router.delete("/sections/me/check", response_model=StatementOut)
def uncheck_my_section(project_id: int, db: DB, member: Member) -> StatementOut:
    statement = get_or_create(db, member.project)
    section = section_for(statement, member)
    section.checked_at = None
    audit.record(db, project_id, "statement.section_unchecked", "statement_section", section.id, member.user_id)
    db.commit()
    return build(db, member.project, statement, member)


def _snapshot_out(db: DB, snap: StatementSnapshot, project_id: int, detail: bool = False):
    names = member_names(db, project_id)
    data = dict(
        id=snap.id,
        created_at=snap.created_at,
        exported_by=names.get(snap.exported_by, "A former member"),
        checked=snap.checked,
    )
    return SnapshotDetail(**data, markdown=snap.markdown) if detail else SnapshotOut(**data)


@router.post("/export", response_model=SnapshotDetail, status_code=status.HTTP_201_CREATED)
def export_statement(project_id: int, db: DB, member: Member, body: ExportIn | None = None) -> SnapshotDetail:
    statement = get_or_create(db, member.project)
    view = build(db, member.project, statement, None)
    now = utcnow()
    snap = StatementSnapshot(
        statement_id=statement.id,
        markdown=render(view, now, resolve_zone(body.timezone if body else None)),
        checked=[
            {
                "member_id": s.member_id,
                "name": s.name,
                "checked_at": s.checked_at.isoformat() if s.checked_at else None,
            }
            for s in view.sections
        ],
        exported_by=member.id,
        created_at=now,
    )
    db.add(snap)
    db.flush()
    audit.record(db, project_id, "statement.exported", "statement", statement.id, member.user_id, snapshot=snap.id)
    db.commit()
    return _snapshot_out(db, snap, project_id, detail=True)


@router.get("/snapshots", response_model=list[SnapshotOut])
def list_snapshots(project_id: int, db: DB, member: Member) -> list[SnapshotOut]:
    statement = get_or_create(db, member.project)
    db.commit()
    snaps = db.scalars(
        select(StatementSnapshot)
        .where(StatementSnapshot.statement_id == statement.id)
        .order_by(StatementSnapshot.created_at.desc(), StatementSnapshot.id.desc())
    ).all()
    return [_snapshot_out(db, s, project_id) for s in snaps]


def _snapshot(db: DB, member, snapshot_id: int) -> StatementSnapshot:
    statement = get_or_create(db, member.project)
    snap = db.get(StatementSnapshot, snapshot_id)
    if snap is None or snap.statement_id != statement.id:
        raise HTTPException(status.HTTP_404_NOT_FOUND, "Snapshot not found.")
    return snap


@router.get("/snapshots/{snapshot_id}", response_model=SnapshotDetail)
def read_snapshot(project_id: int, snapshot_id: int, db: DB, member: Member) -> SnapshotDetail:
    return _snapshot_out(db, _snapshot(db, member, snapshot_id), project_id, detail=True)


@router.get("/snapshots/{snapshot_id}/download")
def download_snapshot(project_id: int, snapshot_id: int, db: DB, member: Member) -> Response:
    snap = _snapshot(db, member, snapshot_id)
    slug = re.sub(r"[^a-z0-9]+", "-", member.project.name.lower()).strip("-") or "statement"
    filename = f"{slug}-contribution-statement-{snap.created_at:%Y%m%d-%H%M}.md"
    return Response(
        snap.markdown,
        media_type="text/markdown; charset=utf-8",
        headers={"Content-Disposition": f'attachment; filename="{filename}"'},
    )

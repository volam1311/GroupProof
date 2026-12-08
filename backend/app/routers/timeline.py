from datetime import datetime

from fastapi import APIRouter, Query

from app.deps import DB, Member
from app.evidence_view import evidence_out
from app.schemas import EvidenceOut, UnsettledItem
from app.serializers import member_names
from app.unsettled import compute, load_records

router = APIRouter(prefix="/api/projects/{project_id}", tags=["timeline"])


@router.get("/unsettled", response_model=list[UnsettledItem])
def unsettled(project_id: int, db: DB, member: Member) -> list[UnsettledItem]:
    return compute(db, project_id)


@router.get("/timeline", response_model=list[EvidenceOut])
def timeline(
    project_id: int,
    db: DB,
    member: Member,
    member_id: int | None = None,
    source: str | None = Query(default=None, pattern="^(github|manual)$"),
    evidence_type: str | None = None,
    task_id: int | None = None,
    date_from: datetime | None = None,
    date_to: datetime | None = None,
    limit: int = Query(default=500, ge=1, le=1000),
) -> list[EvidenceOut]:
    """Evidence in time order, newest first. Filters find an event; they never rank people."""
    records = load_records(db, project_id, date_from, date_to)
    if member_id is not None:
        records = [r for r in records if any(c.member_id == member_id for c in r.contributors)]
    if source:
        records = [r for r in records if r.source == source]
    if evidence_type:
        records = [r for r in records if r.evidence_type == evidence_type]
    if task_id is not None:
        records = [r for r in records if any(l.task_id == task_id for l in r.task_links)]
    names = member_names(db, project_id)
    records.sort(key=lambda r: (r.occurred_at, r.id), reverse=True)
    return [evidence_out(r, names) for r in records[:limit]]

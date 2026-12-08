from fastapi import APIRouter, HTTPException, status
from sqlalchemy import select

from app import audit
from app.db import utcnow
from app.deps import DB, Member
from app.evidence_view import evidence_out
from app.models import (
    AuditLog,
    Dispute,
    EvidenceContributor,
    EvidenceRecord,
    EvidenceTaskLink,
    ProjectMember,
    Task,
    User,
)
from app.schemas import (
    AddContributorIn,
    DisputeIn,
    EvidenceOut,
    HistoryOut,
    LinkTaskIn,
    ManualEvidenceIn,
    ResolveDisputeIn,
    WhoElseIn,
)
from app.security import new_token
from app.serializers import member_names

router = APIRouter(prefix="/api/projects/{project_id}/evidence", tags=["evidence"])


def get_evidence(db: DB, project_id: int, evidence_id: int) -> EvidenceRecord:
    record = db.get(EvidenceRecord, evidence_id)
    if record is None or record.project_id != project_id:
        raise HTTPException(status.HTTP_404_NOT_FOUND, "Evidence not found.")
    return record


def _active_member(db: DB, project_id: int, member_id: int) -> ProjectMember:
    member = db.get(ProjectMember, member_id)
    if member is None or member.project_id != project_id or not member.active:
        raise HTTPException(status.HTTP_400_BAD_REQUEST, "That person is not a member of this project.")
    return member


def _task(db: DB, project_id: int, task_id: int) -> Task:
    task = db.get(Task, task_id)
    if task is None or task.project_id != project_id:
        raise HTTPException(status.HTTP_400_BAD_REQUEST, "Task label not found.")
    return task


def _out(db: DB, record: EvidenceRecord) -> EvidenceOut:
    db.refresh(record)
    return evidence_out(record, member_names(db, record.project_id))


def _add_named(record: EvidenceRecord, member: ProjectMember, by: ProjectMember) -> bool:
    if any(c.member_id == member.id for c in record.contributors):
        return False
    record.contributors.append(EvidenceContributor(member_id=member.id, basis="team_added", added_by=by.id))
    return True


def _log(db: DB, record: EvidenceRecord, me: ProjectMember, action: str, **detail) -> None:
    audit.record(db, record.project_id, action, "evidence", record.id, me.user_id, **detail)


@router.get("/{evidence_id}", response_model=EvidenceOut)
def read_evidence(project_id: int, evidence_id: int, db: DB, member: Member) -> EvidenceOut:
    return evidence_out(get_evidence(db, project_id, evidence_id), member_names(db, project_id))


@router.post("", response_model=EvidenceOut, status_code=status.HTTP_201_CREATED)
def add_manual_evidence(project_id: int, body: ManualEvidenceIn, db: DB, member: Member) -> EvidenceOut:
    record = EvidenceRecord(
        project_id=project_id,
        source="manual",
        evidence_type=body.evidence_type,
        source_id=f"manual/{new_token(9)}",
        source_url=str(body.url),
        title=body.title.strip(),
        description=body.description,
        occurred_at=body.occurred_at or utcnow(),
        verification_status="manually_submitted",
        who_else_state="not_applicable",
        submitted_by=member.id,
        meta={},
    )
    record.contributors.append(EvidenceContributor(member_id=member.id, basis="submitter", added_by=member.id))
    for member_id in dict.fromkeys(body.contributor_ids):
        if member_id != member.id:
            _add_named(record, _active_member(db, project_id, member_id), member)
    for task_id in dict.fromkeys(body.task_ids):
        _task(db, project_id, task_id)
        record.task_links.append(
            EvidenceTaskLink(task_id=task_id, status="team_confirmed", linked_by=member.id, confirmed_by=member.id)
        )
    db.add(record)
    db.flush()
    _log(db, record, member, "evidence.submitted", title=record.title, url=record.source_url)
    db.commit()
    return _out(db, record)


@router.post("/{evidence_id}/who-else", response_model=EvidenceOut)
def answer_who_else(
    project_id: int, evidence_id: int, body: WhoElseIn, db: DB, member: Member
) -> EvidenceOut:
    record = get_evidence(db, project_id, evidence_id)
    if body.skip:
        if body.member_ids:
            raise HTTPException(status.HTTP_400_BAD_REQUEST, "Either name people or skip, not both.")
        record.who_else_state = "skipped"
        _log(db, record, member, "evidence.who_else_skipped")
    else:
        if not body.member_ids:
            raise HTTPException(status.HTTP_400_BAD_REQUEST, "Name at least one person, or skip.")
        added = []
        for member_id in dict.fromkeys(body.member_ids):
            person = _active_member(db, project_id, member_id)
            if _add_named(record, person, member):
                added.append(person.user.name)
        record.who_else_state = "answered"
        _log(db, record, member, "evidence.who_else_answered", added=added)
    db.commit()
    return _out(db, record)


@router.post("/{evidence_id}/contributors", response_model=EvidenceOut)
def add_contributor(
    project_id: int, evidence_id: int, body: AddContributorIn, db: DB, member: Member
) -> EvidenceOut:
    record = get_evidence(db, project_id, evidence_id)
    person = _active_member(db, project_id, body.member_id)
    if not _add_named(record, person, member):
        raise HTTPException(status.HTTP_409_CONFLICT, f"{person.user.name} is already named on this.")
    if record.who_else_state == "open":
        record.who_else_state = "answered"
    _log(db, record, member, "evidence.contributor_added", name=person.user.name)
    db.commit()
    return _out(db, record)


@router.delete("/{evidence_id}/contributors/{member_id}", response_model=EvidenceOut)
def remove_contributor(
    project_id: int, evidence_id: int, member_id: int, db: DB, member: Member
) -> EvidenceOut:
    """Only names the team added can be removed, by the person who added them or the person named.
    What GitHub recorded is never removed; raise a dispute for that."""
    record = get_evidence(db, project_id, evidence_id)
    target = next(
        (c for c in record.contributors if c.member_id == member_id and c.basis == "team_added"), None
    )
    if target is None:
        raise HTTPException(
            status.HTTP_400_BAD_REQUEST,
            "Only names the team added can be removed. Raise a correction for anything else.",
        )
    if member.id not in {target.added_by, target.member_id}:
        raise HTTPException(
            status.HTTP_403_FORBIDDEN, "Only the person who added this name, or the person named, can remove it."
        )
    name = target.member.user.name
    record.contributors.remove(target)
    _log(db, record, member, "evidence.contributor_removed", name=name)
    db.commit()
    return _out(db, record)


@router.post("/{evidence_id}/tasks", response_model=EvidenceOut)
def link_task(project_id: int, evidence_id: int, body: LinkTaskIn, db: DB, member: Member) -> EvidenceOut:
    record = get_evidence(db, project_id, evidence_id)
    task = _task(db, project_id, body.task_id)
    link = next((l for l in record.task_links if l.task_id == task.id), None)
    if link is None:
        record.task_links.append(
            EvidenceTaskLink(task_id=task.id, status="team_confirmed", linked_by=member.id, confirmed_by=member.id)
        )
    else:
        link.status = "team_confirmed"
        link.confirmed_by = member.id
    _log(db, record, member, "evidence.task_linked", task=task.name)
    db.commit()
    return _out(db, record)


@router.post("/{evidence_id}/tasks/{task_id}/confirm", response_model=EvidenceOut)
def confirm_task_link(project_id: int, evidence_id: int, task_id: int, db: DB, member: Member) -> EvidenceOut:
    record = get_evidence(db, project_id, evidence_id)
    link = next((l for l in record.task_links if l.task_id == task_id), None)
    if link is None:
        raise HTTPException(status.HTTP_404_NOT_FOUND, "That task is not linked.")
    link.status = "team_confirmed"
    link.confirmed_by = member.id
    _log(db, record, member, "evidence.task_confirmed", task=link.task.name)
    db.commit()
    return _out(db, record)


@router.delete("/{evidence_id}/tasks/{task_id}", response_model=EvidenceOut)
def unlink_task(project_id: int, evidence_id: int, task_id: int, db: DB, member: Member) -> EvidenceOut:
    record = get_evidence(db, project_id, evidence_id)
    link = next((l for l in record.task_links if l.task_id == task_id), None)
    if link is None:
        raise HTTPException(status.HTTP_404_NOT_FOUND, "That task is not linked.")
    name = link.task.name
    if link.origin == "citation":
        meta = dict(record.meta or {})
        meta["rejected_task_ids"] = sorted(set(meta.get("rejected_task_ids", [])) | {task_id})
        record.meta = meta
    record.task_links.remove(link)
    _log(db, record, member, "evidence.task_unlinked", task=name)
    db.commit()
    return _out(db, record)


@router.post("/{evidence_id}/disputes", response_model=EvidenceOut, status_code=status.HTTP_201_CREATED)
def open_dispute(project_id: int, evidence_id: int, body: DisputeIn, db: DB, member: Member) -> EvidenceOut:
    record = get_evidence(db, project_id, evidence_id)
    record.disputes.append(Dispute(raised_by=member.id, reason=body.reason.strip()))
    _log(db, record, member, "evidence.dispute_opened", reason=body.reason.strip())
    db.commit()
    return _out(db, record)


@router.post("/{evidence_id}/disputes/{dispute_id}/resolve", response_model=EvidenceOut)
def resolve_dispute(
    project_id: int, evidence_id: int, dispute_id: int, body: ResolveDisputeIn, db: DB, member: Member
) -> EvidenceOut:
    record = get_evidence(db, project_id, evidence_id)
    dispute = next((d for d in record.disputes if d.id == dispute_id), None)
    if dispute is None or dispute.status != "open":
        raise HTTPException(status.HTTP_404_NOT_FOUND, "No open correction with that id.")
    dispute.status = "resolved"
    dispute.resolution = body.resolution.strip()
    dispute.resolved_by = member.id
    dispute.resolved_at = utcnow()
    _log(db, record, member, "evidence.dispute_resolved", resolution=dispute.resolution)
    db.commit()
    return _out(db, record)


@router.get("/{evidence_id}/history", response_model=list[HistoryOut])
def evidence_history(project_id: int, evidence_id: int, db: DB, member: Member) -> list[HistoryOut]:
    record = get_evidence(db, project_id, evidence_id)
    rows = db.execute(
        select(AuditLog, User.name)
        .outerjoin(User, User.id == AuditLog.actor_user_id)
        .where(AuditLog.target_type == "evidence", AuditLog.target_id == record.id)
        .order_by(AuditLog.created_at, AuditLog.id)
    ).all()
    history = []
    if record.source == "github":
        history.append(
            HistoryOut(
                action="evidence.recorded",
                actor=None,
                detail={"source": "github", "actor_login": record.actor_login},
                created_at=record.ingested_at,
            )
        )
    history += [HistoryOut(action=a.action, actor=name, detail=a.detail, created_at=a.created_at) for a, name in rows]
    return history

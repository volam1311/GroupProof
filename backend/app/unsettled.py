"""What is still unsettled before the statement can be finished.

Every line names an event or a task. None names a member as empty, inactive, or behind, and
nothing here counts how much evidence a person has.
"""

from datetime import datetime

from sqlalchemy import select
from sqlalchemy.orm import Session, selectinload

from app.models import EvidenceRecord, EvidenceTaskLink, Task
from app.schemas import UnsettledItem

KIND_ORDER = ["who_else", "dispute", "suggested", "no_task", "task_missing", "task_only_commits", "unmatched_account"]


def load_records(
    db: Session, project_id: int, start: datetime | None = None, end: datetime | None = None
) -> list[EvidenceRecord]:
    query = (
        select(EvidenceRecord)
        .where(EvidenceRecord.project_id == project_id)
        .options(
            selectinload(EvidenceRecord.contributors),
            selectinload(EvidenceRecord.task_links).selectinload(EvidenceTaskLink.task),
            selectinload(EvidenceRecord.disputes),
        )
        .order_by(EvidenceRecord.occurred_at, EvidenceRecord.id)
    )
    if start:
        query = query.where(EvidenceRecord.occurred_at >= start)
    if end:
        query = query.where(EvidenceRecord.occurred_at <= end)
    return list(db.scalars(query))


def _is_pr(record: EvidenceRecord) -> bool:
    return record.evidence_type.startswith("pull_request")


def compute(
    db: Session, project_id: int, start: datetime | None = None, end: datetime | None = None
) -> list[UnsettledItem]:
    records = load_records(db, project_id, start, end)
    tasks = list(db.scalars(select(Task).where(Task.project_id == project_id).order_by(Task.name)))
    items: list[UnsettledItem] = []

    unmatched: dict[str, EvidenceRecord] = {}
    for r in records:
        quoted = f"\u201c{r.title}\u201d"
        if r.who_else_state == "open":
            items.append(UnsettledItem(
                kind="who_else", evidence_id=r.id,
                text=f"{quoted} has no answer yet to \u201cwho else should be on this?\u201d",
            ))
        for d in r.disputes:
            if d.status == "open":
                items.append(UnsettledItem(
                    kind="dispute", evidence_id=r.id, text=f"A correction on {quoted} is still open.",
                ))
        for link in r.task_links:
            if link.status == "suggested":
                items.append(UnsettledItem(
                    kind="suggested", evidence_id=r.id, task_id=link.task_id,
                    text=f"The suggested label \u201c{link.task.name}\u201d on {quoted} is waiting for a person.",
                ))
        if _is_pr(r) and not r.task_links:
            items.append(UnsettledItem(
                kind="no_task", evidence_id=r.id, text=f"The pull request {quoted} has no task label.",
            ))
        if r.source == "github" and r.actor_login and r.actor_member_id is None:
            unmatched.setdefault(r.actor_login.lower(), r)

    linked: dict[int, list[EvidenceRecord]] = {t.id: [] for t in tasks}
    for r in records:
        for link in r.task_links:
            if link.status == "team_confirmed" and link.task_id in linked:
                linked[link.task_id].append(r)

    for task in tasks:
        quoted = f"\u201c{task.name}\u201d"
        attached = linked[task.id]
        has_document = any(r.source == "manual" for r in attached)
        has_pr = any(_is_pr(r) for r in attached)
        if task.expects == "document" and not has_document:
            items.append(UnsettledItem(kind="task_missing", task_id=task.id, text=f"{quoted} has no document yet."))
        elif task.expects == "code" and not has_pr:
            items.append(UnsettledItem(kind="task_missing", task_id=task.id, text=f"{quoted} has no pull request yet."))
        elif task.expects == "any" and not attached:
            items.append(UnsettledItem(kind="task_missing", task_id=task.id, text=f"{quoted} has no evidence attached yet."))
        elif attached and not has_document and all(_is_pr(r) and not r.description.strip() for r in attached):
            items.append(UnsettledItem(
                kind="task_only_commits", task_id=task.id,
                text=f"{quoted} has only commits, and no pull request description or note.",
            ))

    for login, r in sorted(unmatched.items()):
        items.append(UnsettledItem(
            kind="unmatched_account", evidence_id=r.id,
            text=f"The GitHub account @{r.actor_login} is not matched to a project member yet, "
            "so its events carry no name on the statement.",
        ))

    return sorted(items, key=lambda i: KIND_ORDER.index(i.kind))

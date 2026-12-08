"""Deterministic task suggestions. A citation creates a *suggested* link that waits for a person;
nothing here reads code or guesses what a change achieved."""

import re

from sqlalchemy import select
from sqlalchemy.orm import Session

from app.models import EvidenceRecord, EvidenceTaskLink, Task

CITATION = re.compile(r"#task:\s*\"?([^\"\n]+?)\"?\s*(?:$|[,.;\n])", re.I | re.M)


def cited_tasks(text: str, tasks: list[Task]) -> list[Task]:
    lowered = text.casefold()
    cited = {c.strip().casefold() for c in CITATION.findall(text)}
    return [t for t in tasks if t.name.casefold() in cited or t.name.casefold() in lowered]


def suggest_for_record(db: Session, record: EvidenceRecord, tasks: list[Task] | None = None) -> None:
    if record.source != "github":
        return
    if tasks is None:
        tasks = list(db.scalars(select(Task).where(Task.project_id == record.project_id)))
    linked = {link.task_id for link in record.task_links}
    linked |= set((record.meta or {}).get("rejected_task_ids", []))
    for task in cited_tasks(f"{record.title}\n{record.description}", tasks):
        if task.id not in linked:
            record.task_links.append(EvidenceTaskLink(task_id=task.id, status="suggested", origin="citation"))
            linked.add(task.id)


def suggest_for_task(db: Session, task: Task) -> None:
    records = db.scalars(
        select(EvidenceRecord).where(
            EvidenceRecord.project_id == task.project_id, EvidenceRecord.source == "github"
        )
    ).all()
    for record in records:
        suggest_for_record(db, record, [task])

"""How an evidence record is described. The wording here is a product rule, not decoration:
the account GitHub recorded and the people the team names are always separate sentences."""

from app.models import EvidenceRecord
from app.schemas import ContributorOut, DisputeOut, EvidenceOut, PersonRef, TaskLinkOut

BASIS_NOTE = {
    "reviewer": "reviewed on GitHub",
    "co_author": "Co-authored-by on GitHub",
    "team_added": None,
    "submitter": None,
    "actor": None,
}

TYPE_LABELS = {
    "pull_request_merged": "Pull request merged",
    "pull_request_opened": "Pull request opened",
    "pull_request_closed": "Pull request closed without merge",
    "issue_opened": "Issue opened",
    "issue_closed": "Issue closed",
    "document": "Document",
    "spreadsheet": "Spreadsheet",
    "research_notes": "Research notes",
    "meeting_notes": "Meeting notes",
    "test_results": "Test results",
    "design": "Design",
    "presentation": "Presentation",
    "other": "Other link",
}


def join_names(names: list[str]) -> str:
    if len(names) <= 1:
        return "".join(names)
    return ", ".join(names[:-1]) + " and " + names[-1]


def named_members(record: EvidenceRecord) -> list[PersonRef]:
    """Everyone named on the record, once each, in name order."""
    seen: dict[int, PersonRef] = {}
    for c in record.contributors:
        if c.member.active:
            seen.setdefault(c.member_id, PersonRef(member_id=c.member_id, name=c.member.user.name))
    return sorted(seen.values(), key=lambda p: (p.name.casefold(), p.member_id))


def recorded_line(record: EvidenceRecord, names: dict[int, str]) -> str | None:
    if record.source == "github":
        if record.actor_member_id:
            return f"GitHub recorded {names.get(record.actor_member_id, record.actor_login)}."
        if record.actor_login:
            return f"GitHub recorded @{record.actor_login}, who is not matched to a member yet."
        return "GitHub did not record an account."
    if record.submitted_by:
        return f"Manually submitted by {names.get(record.submitted_by, 'a former member')}."
    return "Manually submitted."


def also_named_line(record: EvidenceRecord) -> str:
    primary = record.actor_member_id if record.source == "github" else record.submitted_by
    notes: dict[int, list[str]] = {}
    for c in record.contributors:
        if c.member_id == primary or not c.member.active:
            continue
        bucket = notes.setdefault(c.member_id, [])
        note = BASIS_NOTE.get(c.basis)
        if note and note not in bucket:
            bucket.append(note)
    if not notes:
        return "No one else named yet."
    people = []
    for member_id, member_notes in notes.items():
        name = next(c.member.user.name for c in record.contributors if c.member_id == member_id)
        people.append((name, f"{name} ({', '.join(member_notes)})" if member_notes else name))
    people.sort(key=lambda p: p[0].casefold())
    return f"The team also names {join_names([p[1] for p in people])}."


def labels(record: EvidenceRecord) -> list[str]:
    result = ["source_verified" if record.source == "github" else "manually_submitted"]
    if any(link.status == "suggested" for link in record.task_links):
        result.append("suggested")
    settled = record.source == "manual" or record.who_else_state in {"answered", "skipped"}
    if settled and record.task_links and all(l.status == "team_confirmed" for l in record.task_links):
        result.append("team_confirmed")
    if any(d.status == "open" for d in record.disputes):
        result.append("disputed")
    return result


def evidence_out(record: EvidenceRecord, names: dict[int, str]) -> EvidenceOut:
    actor = (
        PersonRef(member_id=record.actor_member_id, name=names[record.actor_member_id])
        if record.actor_member_id in names
        else None
    )
    return EvidenceOut(
        id=record.id,
        source=record.source,
        evidence_type=record.evidence_type,
        source_id=record.source_id,
        source_url=record.source_url,
        title=record.title,
        description=record.description,
        occurred_at=record.occurred_at,
        ingested_at=record.ingested_at,
        actor_login=record.actor_login,
        actor=actor,
        recorded_line=recorded_line(record, names),
        also_named_line=also_named_line(record),
        named=named_members(record),
        contributors=[
            ContributorOut(
                member_id=c.member_id,
                name=c.member.user.name,
                basis=c.basis,
                added_by=names.get(c.added_by) if c.added_by else None,
                added_at=c.added_at,
            )
            for c in record.contributors
        ],
        who_else_state=record.who_else_state,
        labels=labels(record),
        task_links=[
            TaskLinkOut(task_id=l.task_id, task_name=l.task.name, status=l.status, origin=l.origin)
            for l in record.task_links
        ],
        disputes=[
            DisputeOut(
                id=d.id,
                raised_by=names.get(d.raised_by, "A former member"),
                reason=d.reason,
                status=d.status,
                resolution=d.resolution,
                resolved_by=names.get(d.resolved_by) if d.resolved_by else None,
                created_at=d.created_at,
                resolved_at=d.resolved_at,
            )
            for d in record.disputes
        ],
        commits=record.meta.get("commits", []) if record.meta else [],
        draft=bool((record.meta or {}).get("draft")),
    )

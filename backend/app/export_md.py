"""Markdown export. People appear in name order, every item links to its source, GitHub items keep
both authorship sentences, and nothing is a percentage, rank, total, or grade."""

from datetime import datetime, tzinfo
from zoneinfo import ZoneInfo, ZoneInfoNotFoundError

from app.evidence_view import TYPE_LABELS
from app.schemas import EvidenceOut, StatementOut

LABEL_TEXT = {
    "source_verified": "Source verified",
    "manually_submitted": "Manually submitted",
    "suggested": "Suggested link waiting",
    "team_confirmed": "Team confirmed",
    "disputed": "Correction open",
}

UTC = ZoneInfo("UTC")


def resolve_zone(name: str | None) -> tzinfo:
    try:
        return ZoneInfo(name) if name else UTC
    except (ZoneInfoNotFoundError, ValueError):
        return UTC


def _date(value: datetime | None, zone: tzinfo) -> str:
    if not value:
        return "not set"
    local = value.astimezone(zone)
    return f"{local.day} {local:%b %Y}"


def _escape(text: str) -> str:
    return text.replace("[", "\\[").replace("]", "\\]")


def _item(e: EvidenceOut, zone: tzinfo) -> list[str]:
    title = _escape(e.title)
    link = f"[{title}]({e.source_url})" if e.source_url else title
    kind = TYPE_LABELS.get(e.evidence_type, e.evidence_type)
    if e.draft:
        kind += " (draft)"
    labels = ", ".join(LABEL_TEXT[l] for l in e.labels)
    lines = [f"- {link}. {kind}, {_date(e.occurred_at, zone)}. {labels}."]
    if e.recorded_line:
        lines.append(f"  - {e.recorded_line}")
    lines.append(f"  - {e.also_named_line}")
    confirmed = [l.task_name for l in e.task_links if l.status == "team_confirmed"]
    suggested = [l.task_name for l in e.task_links if l.status == "suggested"]
    if confirmed:
        lines.append(f"  - Task: {', '.join(confirmed)}.")
    if suggested:
        lines.append(f"  - Suggested task, not yet confirmed: {', '.join(suggested)}.")
    for d in e.disputes:
        if d.status == "open":
            lines.append(f"  - Correction open: {d.reason}")
    return lines


def render(statement: StatementOut, exported_at: datetime, zone: tzinfo = UTC) -> str:
    out = [f"# Contribution statement: {statement.project_name}", ""]
    if statement.course:
        out.append(f"Course: {statement.course}  ")
    out.append(f"Period: {_date(statement.period_start, zone)} to {_date(statement.period_end, zone)}  ")
    out.append(f"Exported: {_date(exported_at, zone)}")
    out += [
        "",
        "> GitHub items say which account GitHub recorded and, separately, who the team also names. "
        "A recorded event shows that something happened. It does not measure quality or effort, and it "
        "does not show that the recorded account worked alone. Manually submitted items were added by a "
        "team member. Shared work is listed under each person named on it. People are listed in name "
        "order. No wording in this statement was drafted by a model.",
        "",
        "## Who has checked their section",
        "",
    ]
    for s in statement.sections:
        status = f"checked on {_date(s.checked_at, zone)}" if s.checked_at else "not checked yet"
        out.append(f"- {s.name}: {status}")
    for s in statement.sections:
        out += ["", f"## {s.name}", ""]
        out.append(s.body.strip() if s.body.strip() else "_No paragraph written yet._")
        out += ["", "### Evidence", ""]
        if s.items:
            for item in s.items:
                out += _item(item, zone)
        else:
            out.append("_No evidence is named in this section yet._")
    out += ["", "## Still unsettled", ""]
    if statement.unsettled:
        out += [f"- {i.text}" for i in statement.unsettled]
    else:
        out.append("Nothing is unsettled.")
    out.append("")
    return "\n".join(out)

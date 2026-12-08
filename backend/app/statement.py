from sqlalchemy import select
from sqlalchemy.orm import Session

from app.evidence_view import evidence_out
from app.models import Project, ProjectMember, Statement, StatementSection
from app.schemas import SectionOut, StatementOut
from app.serializers import active_members, member_names
from app.unsettled import compute, load_records


def get_or_create(db: Session, project: Project) -> Statement:
    statement = db.scalar(select(Statement).where(Statement.project_id == project.id))
    if statement is None:
        statement = Statement(project_id=project.id)
        db.add(statement)
        db.flush()
    existing = {s.member_id for s in statement.sections}
    for member in active_members(db, project.id):
        if member.id not in existing:
            statement.sections.append(StatementSection(member_id=member.id, body=""))
    db.flush()
    return statement


def section_for(statement: Statement, member: ProjectMember) -> StatementSection:
    return next(s for s in statement.sections if s.member_id == member.id)


def build(db: Session, project: Project, statement: Statement, me: ProjectMember | None) -> StatementOut:
    """Sections in name order. Shared evidence appears under each person named on it."""
    names = member_names(db, project.id)
    # Without an explicit period the statement follows the project's start and deadline.
    start = statement.period_start or project.starts_at
    end = statement.period_end or project.deadline
    records = load_records(db, project.id, start, end)
    sections_by_member = {s.member_id: s for s in statement.sections}
    sections = []
    for member in active_members(db, project.id):
        section = sections_by_member[member.id]
        mine = [r for r in records if any(c.member_id == member.id for c in r.contributors)]
        sections.append(
            SectionOut(
                member_id=member.id,
                name=member.user.name,
                body=section.body,
                checked_at=section.checked_at,
                is_me=me is not None and me.id == member.id,
                items=[evidence_out(r, names) for r in mine],
            )
        )
    return StatementOut(
        id=statement.id,
        project_name=project.name,
        course=project.course,
        period_start=start,
        period_end=end,
        sections=sections,
        unsettled=compute(db, project.id, start, end),
    )

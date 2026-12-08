"""Map GitHub accounts to project members.

Source-derived contributors (actor, reviewer, co_author) are recomputed from the logins and
trailers stored on the record, so a member who sets their GitHub login later is picked up.
Contributors the team added by hand are never touched here.
"""

import re

from sqlalchemy import select
from sqlalchemy.orm import Session

from app.models import EvidenceContributor, EvidenceRecord, ProjectMember

SOURCE_BASES = ("actor", "reviewer", "co_author")
_NOREPLY = re.compile(r"^(?:\d+\+)?([A-Za-z0-9-]+)@users\.noreply\.github\.com$", re.I)


def login_from_email(email: str | None) -> str | None:
    if not email:
        return None
    match = _NOREPLY.match(email.strip())
    return match.group(1) if match else None


class MemberDirectory:
    def __init__(self, members: list[ProjectMember]):
        self.by_login = {m.github_login.lower(): m for m in members if m.github_login}
        self.by_email = {m.user.email.lower(): m for m in members}

    @classmethod
    def for_project(cls, db: Session, project_id: int) -> "MemberDirectory":
        members = db.scalars(
            select(ProjectMember).where(
                ProjectMember.project_id == project_id, ProjectMember.active.is_(True)
            )
        ).all()
        return cls(list(members))

    def by_github(self, login: str | None) -> ProjectMember | None:
        return self.by_login.get(login.lower()) if login else None

    def by_co_author(self, co_author: dict) -> ProjectMember | None:
        login = co_author.get("login") or login_from_email(co_author.get("email"))
        member = self.by_github(login)
        if member is None and co_author.get("email"):
            member = self.by_email.get(co_author["email"].lower())
        return member


def sync_source_contributors(db: Session, evidence: EvidenceRecord, directory: MemberDirectory) -> None:
    if evidence.source != "github":
        return
    wanted: set[tuple[int, str]] = set()
    actor = directory.by_github(evidence.actor_login)
    evidence.actor_member_id = actor.id if actor else None
    if actor:
        wanted.add((actor.id, "actor"))
    for login in evidence.meta.get("reviewers", []):
        member = directory.by_github(login)
        if member:
            wanted.add((member.id, "reviewer"))
    for co_author in evidence.meta.get("co_authors", []):
        member = directory.by_co_author(co_author)
        if member:
            wanted.add((member.id, "co_author"))

    existing = {(c.member_id, c.basis): c for c in evidence.contributors if c.basis in SOURCE_BASES}
    for key, contributor in existing.items():
        if key not in wanted:
            evidence.contributors.remove(contributor)
    for member_id, basis in sorted(wanted - existing.keys()):
        evidence.contributors.append(EvidenceContributor(member_id=member_id, basis=basis))


def remap_project_actors(db: Session, project_id: int) -> None:
    directory = MemberDirectory.for_project(db, project_id)
    records = db.scalars(
        select(EvidenceRecord).where(
            EvidenceRecord.project_id == project_id, EvidenceRecord.source == "github"
        )
    ).all()
    for evidence in records:
        sync_source_contributors(db, evidence, directory)

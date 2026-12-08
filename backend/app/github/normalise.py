"""Turn GitHub objects into evidence records.

One pull request is one record; commits are kept as metadata on it and never become rows.
Diffs are never fetched or stored. Webhooks and backfill both go through these functions, and
every write is an upsert keyed on (project, source_id) so retries never duplicate evidence.
"""

import re
from datetime import datetime

from sqlalchemy import select
from sqlalchemy.orm import Session

from app.db import utcnow
from app.github.identity import MemberDirectory, login_from_email, sync_source_contributors
from app.matching import suggest_for_record
from app.models import EvidenceRecord, Integration

CO_AUTHOR = re.compile(r"^\s*Co-authored-by:\s*(?P<name>[^<]+?)\s*<(?P<email>[^>]+)>\s*$", re.I | re.M)
MAX_COMMITS = 100
REVIEW_STATES = {"approved", "changes_requested", "commented"}


def parse_time(value: str | None) -> datetime | None:
    if not value:
        return None
    return datetime.fromisoformat(value.replace("Z", "+00:00"))


def parse_co_authors(*texts: str | None) -> list[dict]:
    found: dict[str, dict] = {}
    for text in texts:
        for match in CO_AUTHOR.finditer(text or ""):
            email = match.group("email").strip()
            found.setdefault(
                email.lower(),
                {"name": match.group("name").strip(), "email": email, "login": login_from_email(email)},
            )
    return list(found.values())


def _merge_co_authors(existing: list[dict], new: list[dict]) -> list[dict]:
    merged = {c["email"].lower(): c for c in existing}
    for c in new:
        merged.setdefault(c["email"].lower(), c)
    return list(merged.values())


def _login(obj: dict | None) -> str | None:
    return (obj or {}).get("login")


def _get_or_new(db: Session, integration: Integration, source_id: str) -> tuple[EvidenceRecord, bool]:
    record = db.scalar(
        select(EvidenceRecord).where(
            EvidenceRecord.project_id == integration.project_id,
            EvidenceRecord.source_id == source_id,
        )
    )
    if record:
        return record, False
    record = EvidenceRecord(
        project_id=integration.project_id,
        source="github",
        source_id=source_id,
        verification_status="source_verified",
        who_else_state="not_applicable",
        meta={},
    )
    db.add(record)
    return record, True


def _is_stale(record: EvidenceRecord, obj: dict) -> bool:
    """GitHub does not guarantee delivery order; never let an older copy overwrite a newer one."""
    incoming = parse_time(obj.get("updated_at"))
    stored = parse_time((record.meta or {}).get("source_updated_at"))
    return bool(incoming and stored and incoming < stored)


def _settle_question(record: EvidenceRecord, finished: bool) -> None:
    """Merge or close is the moment to ask "who else should be on this?"."""
    if finished and record.who_else_state == "not_applicable":
        record.who_else_state = "open"


def upsert_pull_request(
    db: Session,
    integration: Integration,
    pr: dict,
    commits: list[dict] | None = None,
    directory: MemberDirectory | None = None,
) -> tuple[EvidenceRecord, bool]:
    repo = integration.repo_full_name
    record, created = _get_or_new(db, integration, f"{repo}/pr/{pr['number']}")
    merged = bool(pr.get("merged") or pr.get("merged_at"))
    closed = pr.get("state") == "closed"
    # A merged pull request cannot be un-merged, so an unmerged copy is a late delivery.
    if not created and (_is_stale(record, pr) or (record.evidence_type == "pull_request_merged" and not merged)):
        return record, False
    if merged:
        record.evidence_type = "pull_request_merged"
        record.occurred_at = parse_time(pr.get("merged_at")) or utcnow()
    elif closed:
        record.evidence_type = "pull_request_closed"
        record.occurred_at = parse_time(pr.get("closed_at")) or utcnow()
    else:
        record.evidence_type = "pull_request_opened"
        record.occurred_at = parse_time(pr.get("created_at")) or utcnow()
    record.source_url = pr.get("html_url")
    record.title = (pr.get("title") or f"Pull request #{pr['number']}")[:500]
    record.description = pr.get("body") or ""
    record.actor_login = _login(pr.get("user"))

    meta = dict(record.meta or {})
    meta.update(
        number=pr["number"],
        draft=bool(pr.get("draft")),
        branch=(pr.get("head") or {}).get("ref"),
        base=(pr.get("base") or {}).get("ref"),
        merged_by=_login(pr.get("merged_by")) or meta.get("merged_by"),
        source_updated_at=pr.get("updated_at") or meta.get("source_updated_at"),
    )
    co_authors = parse_co_authors(record.description)
    if commits is not None:
        meta["commits"] = [
            {
                "sha": c["sha"],
                "headline": (c.get("commit", {}).get("message") or "").splitlines()[0][:200]
                if c.get("commit", {}).get("message")
                else "",
                "author_login": _login(c.get("author")),
                "url": c.get("html_url"),
            }
            for c in commits[:MAX_COMMITS]
        ]
        co_authors += parse_co_authors(*(c.get("commit", {}).get("message") for c in commits))
    meta["co_authors"] = _merge_co_authors(meta.get("co_authors", []), co_authors)
    meta.setdefault("reviewers", [])
    record.meta = meta

    _settle_question(record, merged or closed)
    db.flush()
    sync_source_contributors(db, record, directory or MemberDirectory.for_project(db, integration.project_id))
    suggest_for_record(db, record)
    return record, created


def add_review(
    db: Session,
    integration: Integration,
    pr: dict,
    review: dict,
    directory: MemberDirectory | None = None,
) -> EvidenceRecord:
    record, _ = upsert_pull_request(db, integration, pr, directory=directory)
    reviewer = _login(review.get("user"))
    state = (review.get("state") or "").lower()
    if reviewer and state in REVIEW_STATES and reviewer.lower() != (record.actor_login or "").lower():
        meta = dict(record.meta)
        reviewers = list(meta.get("reviewers", []))
        if reviewer.lower() not in {r.lower() for r in reviewers}:
            reviewers.append(reviewer)
        meta["reviewers"] = reviewers
        review_urls = dict(meta.get("review_urls", {}))
        review_urls.setdefault(reviewer, review.get("html_url"))
        meta["review_urls"] = review_urls
        record.meta = meta
        db.flush()
        sync_source_contributors(
            db, record, directory or MemberDirectory.for_project(db, integration.project_id)
        )
    return record


def upsert_issue(
    db: Session,
    integration: Integration,
    issue: dict,
    closed_by: str | None = None,
    directory: MemberDirectory | None = None,
) -> tuple[EvidenceRecord, bool]:
    repo = integration.repo_full_name
    record, created = _get_or_new(db, integration, f"{repo}/issue/{issue['number']}")
    if not created and _is_stale(record, issue):
        return record, False
    closed = issue.get("state") == "closed"
    opened_by = _login(issue.get("user"))
    meta = dict(record.meta or {})
    if closed:
        record.evidence_type = "issue_closed"
        record.occurred_at = parse_time(issue.get("closed_at")) or utcnow()
        closer = closed_by or _login(issue.get("closed_by")) or meta.get("closed_by")
        meta["closed_by"] = closer
        record.actor_login = closer or opened_by
    else:
        record.evidence_type = "issue_opened"
        record.occurred_at = parse_time(issue.get("created_at")) or utcnow()
        record.actor_login = opened_by
    record.source_url = issue.get("html_url")
    record.title = (issue.get("title") or f"Issue #{issue['number']}")[:500]
    record.description = issue.get("body") or ""
    meta.update(
        number=issue["number"],
        opened_by=opened_by,
        source_updated_at=issue.get("updated_at") or meta.get("source_updated_at"),
    )
    meta["co_authors"] = _merge_co_authors(meta.get("co_authors", []), parse_co_authors(record.description))
    meta.setdefault("reviewers", [])
    record.meta = meta

    _settle_question(record, closed)
    db.flush()
    sync_source_contributors(db, record, directory or MemberDirectory.for_project(db, integration.project_id))
    suggest_for_record(db, record)
    return record, created

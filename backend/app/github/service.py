import logging
import threading

from sqlalchemy import func, select
from sqlalchemy.orm import Session

from app import db as db_module
from app.config import get_settings
from app.db import utcnow
from app.github import normalise
from app.github.client import GitHubError, make_client
from app.github.identity import MemberDirectory
from app.models import Integration, WebhookDelivery
from app.schemas import IntegrationOut
from app.security import decrypt

log = logging.getLogger(__name__)
_process_lock = threading.Lock()

PR_ACTIONS = {"opened", "edited", "reopened", "closed", "synchronize", "ready_for_review", "converted_to_draft"}
ISSUE_ACTIONS = {"opened", "edited", "reopened", "closed"}


def webhook_url(integration: Integration) -> str:
    return f"{get_settings().public_base_url}/api/webhooks/github/{integration.id}"


def integration_out(db: Session, integration: Integration | None) -> IntegrationOut | None:
    if integration is None:
        return None
    failed = db.scalar(
        select(func.count(WebhookDelivery.id)).where(
            WebhookDelivery.integration_id == integration.id, WebhookDelivery.status == "failed"
        )
    )
    return IntegrationOut(
        id=integration.id,
        repo_full_name=integration.repo_full_name,
        include_issues=integration.include_issues,
        has_token=bool(integration.access_token),
        webhook_url=webhook_url(integration),
        connected_at=integration.connected_at,
        last_backfill_at=integration.last_backfill_at,
        last_backfill_error=integration.last_backfill_error,
        failed_deliveries=failed or 0,
    )


def project_integration(db: Session, project_id: int) -> Integration | None:
    return db.scalar(select(Integration).where(Integration.project_id == project_id))


def _token(integration: Integration) -> str | None:
    return decrypt(integration.access_token) if integration.access_token else None


def _fetch_commits(integration: Integration, number: int) -> list[dict] | None:
    """Best effort: commits carry Co-authored-by trailers but are not in the webhook payload."""
    token = _token(integration)
    if not token:
        return None
    try:
        with make_client(token) as client:
            return client.list_pull_commits(integration.repo_full_name, number)
    except GitHubError as exc:
        log.warning("Could not fetch commits for PR %s: %s", number, exc)
        return None


def apply_event(db: Session, integration: Integration, event: str, payload: dict) -> str:
    """Apply one webhook payload. Returns "processed" or "ignored"."""
    repo = (payload.get("repository") or {}).get("full_name", "")
    if repo.lower() != integration.repo_full_name.lower():
        return "ignored"
    action = payload.get("action")
    sender = (payload.get("sender") or {}).get("login")

    if event == "pull_request" and action in PR_ACTIONS:
        pr = payload["pull_request"]
        commits = None
        if action in {"opened", "synchronize", "closed", "reopened"}:
            commits = _fetch_commits(integration, pr["number"])
        normalise.upsert_pull_request(db, integration, pr, commits)
        return "processed"
    if event == "pull_request_review" and action == "submitted":
        normalise.add_review(db, integration, payload["pull_request"], payload["review"])
        return "processed"
    if event == "issues" and action in ISSUE_ACTIONS and integration.include_issues:
        issue = payload["issue"]
        if "pull_request" in issue:
            return "ignored"
        closed_by = sender if action == "closed" else None
        normalise.upsert_issue(db, integration, issue, closed_by=closed_by)
        return "processed"
    return "ignored"


def process_pending(integration_id: int) -> None:
    """Apply every received delivery for one repository, oldest first.

    Runs after the webhook response with its own session. The integration row lock serialises
    workers, so two deliveries for the same pull request never interleave; whichever worker gets
    the lock drains the queue and the others find nothing left to do. SQLite ignores row locks,
    so a process-wide lock gives the same ordering for single-process deployments.
    """
    with _process_lock:
        _process_pending(integration_id)


def _process_pending(integration_id: int) -> None:
    db = db_module.SessionLocal()
    try:
        integration = db.scalar(
            select(Integration).where(Integration.id == integration_id).with_for_update()
        )
        if integration is None:
            return
        pending = db.scalars(
            select(WebhookDelivery)
            .where(WebhookDelivery.integration_id == integration_id, WebhookDelivery.status == "received")
            .order_by(WebhookDelivery.received_at, WebhookDelivery.id)
        ).all()
        for delivery in pending:
            try:
                with db.begin_nested():
                    delivery.status = apply_event(db, integration, delivery.event, delivery.payload)
                delivery.error = None
                # The normalised record is what we keep; the raw payload is only held for retries.
                delivery.payload = {}
            except Exception as exc:  # recorded so the team can see and retry it
                delivery.status = "failed"
                delivery.error = f"{type(exc).__name__}: {exc}"[:2000]
                log.exception("Webhook delivery %s failed", delivery.delivery_id)
            delivery.processed_at = utcnow()
        db.commit()
    finally:
        db.close()


def backfill(db: Session, integration: Integration) -> dict:
    """Pull existing pull requests, reviews, and issues. Safe to repeat."""
    integration = db.scalar(select(Integration).where(Integration.id == integration.id).with_for_update())
    token = _token(integration)
    repo = integration.repo_full_name
    directory = MemberDirectory.for_project(db, integration.project_id)
    counts = {"pull_requests": 0, "issues": 0}
    try:
        with make_client(token) as client:
            for pr in client.list_pulls(repo):
                commits = client.list_pull_commits(repo, pr["number"])
                normalise.upsert_pull_request(db, integration, pr, commits, directory)
                for review in client.list_reviews(repo, pr["number"]):
                    normalise.add_review(db, integration, pr, review, directory)
                counts["pull_requests"] += 1
            if integration.include_issues:
                for issue in client.list_issues(repo):
                    if "pull_request" in issue:
                        continue
                    normalise.upsert_issue(db, integration, issue, directory=directory)
                    counts["issues"] += 1
    except GitHubError as exc:
        db.rollback()
        integration = db.get(Integration, integration.id)
        integration.last_backfill_error = str(exc)
        db.commit()
        raise
    integration.last_backfill_at = utcnow()
    integration.last_backfill_error = None
    db.commit()
    return counts

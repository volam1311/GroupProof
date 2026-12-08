import json

from fastapi import APIRouter, BackgroundTasks, Depends, Header, HTTPException, Request, status
from sqlalchemy import select
from sqlalchemy.exc import IntegrityError
from starlette.concurrency import run_in_threadpool

from app import audit
from app.config import get_settings
from app.deps import DB, Member, Owner
from app.github import service
from app.github.client import GitHubError, make_client
from app.models import Integration, WebhookDelivery
from app.ratelimit import webhook_limit
from app.schemas import ConnectRepoIn, ConnectRepoOut, IntegrationOut
from app.security import decrypt, encrypt, new_token, verify_github_signature

router = APIRouter(prefix="/api", tags=["github"])

MAX_WEBHOOK_BYTES = 5 * 1024 * 1024


def _process_deliveries(tasks: BackgroundTasks, integration_id: int) -> None:
    if get_settings().serverless:
        service.process_pending(integration_id)
    else:
        tasks.add_task(service.process_pending, integration_id)


def _connect_out(db: DB, integration: Integration) -> ConnectRepoOut:
    base = service.integration_out(db, integration)
    return ConnectRepoOut(**base.model_dump(), webhook_secret=decrypt(integration.webhook_secret))


@router.get("/projects/{project_id}/github", response_model=IntegrationOut | ConnectRepoOut | None)
def get_integration(project_id: int, db: DB, member: Member):
    integration = service.project_integration(db, project_id)
    if integration is None:
        return None
    if member.role == "owner":
        return _connect_out(db, integration)
    return service.integration_out(db, integration)


@router.post(
    "/projects/{project_id}/github", response_model=ConnectRepoOut, status_code=status.HTTP_201_CREATED
)
def connect_repository(project_id: int, body: ConnectRepoIn, db: DB, owner: Owner) -> ConnectRepoOut:
    if not body.consent:
        raise HTTPException(
            status.HTTP_400_BAD_REQUEST,
            "The team needs to agree to what GroupProof collects before connecting a repository.",
        )
    if service.project_integration(db, project_id):
        raise HTTPException(
            status.HTTP_409_CONFLICT, "This project already has a repository. Disconnect it first."
        )
    token = (body.access_token or "").strip() or None
    repo = body.repo_full_name
    if token:
        try:
            with make_client(token) as client:
                repo = client.get_repo(repo)["full_name"]
        except GitHubError as exc:
            raise HTTPException(status.HTTP_400_BAD_REQUEST, str(exc)) from exc
    integration = Integration(
        project_id=project_id,
        repo_full_name=repo,
        webhook_secret=encrypt(new_token(32)),
        access_token=encrypt(token) if token else None,
        include_issues=body.include_issues,
        connected_by=owner.user_id,
    )
    db.add(integration)
    db.flush()
    audit.record(
        db, project_id, "integration.connected", "integration", integration.id, owner.user_id,
        repo=repo, include_issues=body.include_issues, token=bool(token),
    )
    db.commit()
    return _connect_out(db, integration)


@router.delete("/projects/{project_id}/github", status_code=status.HTTP_204_NO_CONTENT)
def disconnect_repository(project_id: int, db: DB, owner: Owner) -> None:
    integration = service.project_integration(db, project_id)
    if integration is None:
        raise HTTPException(status.HTTP_404_NOT_FOUND, "No repository is connected.")
    audit.record(
        db, project_id, "integration.disconnected", "integration", integration.id, owner.user_id,
        repo=integration.repo_full_name,
    )
    db.delete(integration)
    db.commit()


@router.post("/projects/{project_id}/github/backfill")
def run_backfill(project_id: int, db: DB, member: Member) -> dict:
    integration = service.project_integration(db, project_id)
    if integration is None:
        raise HTTPException(status.HTTP_404_NOT_FOUND, "No repository is connected.")
    if not integration.access_token:
        raise HTTPException(
            status.HTTP_400_BAD_REQUEST, "Add a read-only access token to backfill existing history."
        )
    try:
        counts = service.backfill(db, integration)
    except GitHubError as exc:
        raise HTTPException(status.HTTP_502_BAD_GATEWAY, str(exc)) from exc
    audit.record(
        db, project_id, "integration.backfilled", "integration", integration.id, member.user_id,
        **counts,
    )
    db.commit()
    return counts


@router.post("/projects/{project_id}/github/retry-failed")
def retry_failed(project_id: int, db: DB, member: Member, tasks: BackgroundTasks) -> dict:
    integration = service.project_integration(db, project_id)
    if integration is None:
        raise HTTPException(status.HTTP_404_NOT_FOUND, "No repository is connected.")
    failed = db.scalars(
        select(WebhookDelivery).where(
            WebhookDelivery.integration_id == integration.id, WebhookDelivery.status == "failed"
        )
    ).all()
    for delivery in failed:
        delivery.status = "received"
    db.commit()
    if failed:
        _process_deliveries(tasks, integration.id)
    return {"retried": len(failed)}


@router.post("/webhooks/github/{integration_id}", dependencies=[Depends(webhook_limit)])
async def receive_webhook(
    integration_id: int,
    request: Request,
    db: DB,
    tasks: BackgroundTasks,
    x_github_event: str = Header(),
    x_github_delivery: str = Header(),
    x_hub_signature_256: str | None = Header(default=None),
) -> dict:
    body = await request.body()
    if len(body) > MAX_WEBHOOK_BYTES:
        raise HTTPException(status.HTTP_413_REQUEST_ENTITY_TOO_LARGE, "Payload too large.")
    integration = db.get(Integration, integration_id)
    if integration is None or not verify_github_signature(
        decrypt(integration.webhook_secret), body, x_hub_signature_256
    ):
        raise HTTPException(status.HTTP_401_UNAUTHORIZED, "Invalid signature.")
    if x_github_event == "ping":
        return {"status": "pong"}

    if db.scalar(select(WebhookDelivery).where(WebhookDelivery.delivery_id == x_github_delivery)):
        return {"status": "duplicate"}
    try:
        payload = json.loads(body)
    except json.JSONDecodeError as exc:
        raise HTTPException(status.HTTP_400_BAD_REQUEST, "Body is not JSON.") from exc
    delivery = WebhookDelivery(
        delivery_id=x_github_delivery,
        integration_id=integration.id,
        event=x_github_event,
        action=payload.get("action"),
        payload=payload,
    )
    db.add(delivery)
    try:
        db.commit()
    except IntegrityError:
        db.rollback()
        return {"status": "duplicate"}
    await run_in_threadpool(_process_deliveries, tasks, integration.id)
    return {"status": "accepted"}

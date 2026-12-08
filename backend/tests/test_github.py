import httpx
import pytest
from sqlalchemy import select

from app.db import SessionLocal
from app.github import client as gh_client
from app.github import samples
from app.models import EvidenceRecord, WebhookDelivery
from tests.conftest import connect_repo, create_project, join, send_webhook

REPO = "campusbite/web"


def records(project_id: int) -> list[EvidenceRecord]:
    with SessionLocal() as db:
        rows = db.scalars(
            select(EvidenceRecord).where(EvidenceRecord.project_id == project_id).order_by(EvidenceRecord.id)
        ).all()
        for r in rows:
            _ = [(c.member.user.name, c.basis) for c in r.contributors]
        return list(rows)


def contributor_bases(record: EvidenceRecord) -> set[tuple[str, str]]:
    return {(c.member.user.name, c.basis) for c in record.contributors}


@pytest.fixture
def team(client_factory):
    alex, minh, sarah = client_factory("Alex"), client_factory("Minh"), client_factory("Sarah")
    pid = create_project(alex)["id"]
    join(alex, minh, pid)
    join(alex, sarah, pid)
    for client, login in ((alex, "alexdev"), (minh, "minh-n"), (sarah, "sarahk")):
        client.patch(f"/api/projects/{pid}/members/me", json={"github_login": login})
    return {"alex": alex, "minh": minh, "sarah": sarah, "pid": pid}


def test_connect_requires_consent_and_owner(team):
    pid = team["pid"]
    no_consent = team["alex"].post(
        f"/api/projects/{pid}/github", json={"repo_full_name": REPO, "consent": False}
    )
    assert no_consent.status_code == 400
    not_owner = team["minh"].post(
        f"/api/projects/{pid}/github", json={"repo_full_name": REPO, "consent": True}
    )
    assert not_owner.status_code == 403
    integration = connect_repo(team["alex"], pid)
    assert integration["webhook_url"].endswith(f"/api/webhooks/github/{integration['id']}")
    # Members see the connection but never the secret.
    seen = team["minh"].get(f"/api/projects/{pid}/github").json()
    assert "webhook_secret" not in seen


def test_repository_can_be_pasted_as_a_link_and_a_bare_name_is_explained(team):
    pid = team["pid"]
    bare = team["alex"].post(
        f"/api/projects/{pid}/github", json={"repo_full_name": "PersonalityQuest", "consent": True}
    )
    assert bare.status_code == 422
    assert bare.json()["detail"][0]["msg"].startswith("Enter the repository as owner/name")
    integration = connect_repo(team["alex"], pid, repo=" https://github.com/campusbite/web.git/ ")
    assert integration["repo_full_name"] == "campusbite/web"


def test_bad_signature_is_rejected(team):
    integration = connect_repo(team["alex"], team["pid"])
    pr = samples.pull_request(REPO, 1, "Schema", "minh-n")
    response = send_webhook(
        team["alex"], integration, "pull_request", samples.pull_request_event(REPO, "opened", pr),
        secret="not-the-secret",
    )
    assert response.status_code == 401
    assert records(team["pid"]) == []


def test_merged_pr_is_one_record_and_duplicates_are_ignored(team):
    integration = connect_repo(team["alex"], team["pid"])
    pr = samples.pull_request(REPO, 32, "Database schema", "minh-n")
    send_webhook(team["alex"], integration, "pull_request", samples.pull_request_event(REPO, "opened", pr))
    merged = samples.pull_request(REPO, 32, "Database schema", "minh-n", state="closed", merged=True)
    event = samples.pull_request_event(REPO, "closed", merged)
    assert send_webhook(team["alex"], integration, "pull_request", event, delivery="same").json() == {
        "status": "accepted"
    }
    assert send_webhook(team["alex"], integration, "pull_request", event, delivery="same").json() == {
        "status": "duplicate"
    }

    [record] = records(team["pid"])
    assert record.evidence_type == "pull_request_merged"
    assert record.actor_login == "minh-n"
    assert record.who_else_state == "open"
    assert contributor_bases(record) == {("Minh", "actor")}
    with SessionLocal() as db:
        statuses = [d.status for d in db.scalars(select(WebhookDelivery)).all()]
        assert statuses == ["processed", "processed"]
        assert all(d.payload == {} for d in db.scalars(select(WebhookDelivery)).all())


def test_review_and_co_author_trailer_add_people_without_changing_actor(team):
    integration = connect_repo(team["alex"], team["pid"])
    pr = samples.pull_request(
        REPO, 40, "Authentication endpoint", "alexdev",
        body="Adds login.\n\nCo-authored-by: Minh Nguyen <12345+minh-n@users.noreply.github.com>",
    )
    send_webhook(team["alex"], integration, "pull_request", samples.pull_request_event(REPO, "opened", pr))
    send_webhook(team["alex"], integration, "pull_request_review", samples.review_event(REPO, pr, "sarahk"))
    # The author approving their own PR never counts as a second person.
    send_webhook(team["alex"], integration, "pull_request_review", samples.review_event(REPO, pr, "alexdev"))

    [record] = records(team["pid"])
    assert record.actor_login == "alexdev"
    assert contributor_bases(record) == {("Alex", "actor"), ("Sarah", "reviewer"), ("Minh", "co_author")}
    assert record.who_else_state == "not_applicable"  # still open, not merged


def test_out_of_order_deliveries_never_move_a_record_backwards(team):
    integration = connect_repo(team["alex"], team["pid"])
    opened = samples.pull_request(REPO, 50, "Orders API", "alexdev")
    merged = samples.pull_request(REPO, 50, "Orders API", "alexdev", state="closed", merged=True)
    send_webhook(team["alex"], integration, "pull_request", samples.pull_request_event(REPO, "closed", merged))
    send_webhook(team["alex"], integration, "pull_request", samples.pull_request_event(REPO, "opened", opened))
    # A review submitted before the merge but delivered after it still names the reviewer.
    send_webhook(team["alex"], integration, "pull_request_review", samples.review_event(REPO, opened, "sarahk"))

    issue_closed = samples.issue(REPO, 9, "Flaky test", "alexdev", state="closed")
    issue_open = samples.issue(REPO, 9, "Flaky test", "alexdev")
    send_webhook(team["alex"], integration, "issues", samples.issue_event(REPO, "closed", issue_closed, "alexdev"))
    send_webhook(team["alex"], integration, "issues", samples.issue_event(REPO, "opened", issue_open, "alexdev"))

    pr_record, issue_record = records(team["pid"])
    assert pr_record.evidence_type == "pull_request_merged"
    assert pr_record.who_else_state == "open"
    assert contributor_bases(pr_record) == {("Alex", "actor"), ("Sarah", "reviewer")}
    assert issue_record.evidence_type == "issue_closed"


def test_pending_deliveries_are_applied_in_received_order(team):
    from app.github.service import process_pending

    integration = connect_repo(team["alex"], team["pid"])
    opened = samples.issue(REPO, 4, "Docs", "alexdev")
    closed = samples.issue(REPO, 4, "Docs", "alexdev", state="closed")
    with SessionLocal() as db:
        for n, (action, issue) in enumerate((("opened", opened), ("closed", closed))):
            db.add(WebhookDelivery(
                delivery_id=f"queued-{n}", integration_id=integration["id"], event="issues", action=action,
                payload=samples.issue_event(REPO, action, issue, "alexdev"),
            ))
        db.commit()
    process_pending(integration["id"])
    [record] = records(team["pid"])
    assert record.evidence_type == "issue_closed"
    with SessionLocal() as db:
        assert {d.status for d in db.scalars(select(WebhookDelivery)).all()} == {"processed"}


def test_unmatched_login_is_picked_up_when_member_sets_it(client_factory):
    alex, james = client_factory("Alex"), client_factory("James")
    pid = create_project(alex)["id"]
    join(alex, james, pid)
    integration = connect_repo(alex, pid)
    issue = samples.issue(REPO, 7, "Set up CI", "jamesw", state="closed")
    send_webhook(alex, integration, "issues", samples.issue_event(REPO, "closed", issue, "jamesw"))
    [record] = records(pid)
    assert record.actor_member_id is None and record.actor_login == "jamesw"

    james.patch(f"/api/projects/{pid}/members/me", json={"github_login": "jamesw"})
    [record] = records(pid)
    assert contributor_bases(record) == {("James", "actor")}


def test_issues_can_be_excluded(team):
    integration = connect_repo(team["alex"], team["pid"], include_issues=False)
    issue = samples.issue(REPO, 3, "Bug", "alexdev")
    send_webhook(team["alex"], integration, "issues", samples.issue_event(REPO, "opened", issue, "alexdev"))
    assert records(team["pid"]) == []


def _mock_github(handler):
    original = gh_client.make_client

    def factory(token):
        return gh_client.GitHubClient(token, transport=httpx.MockTransport(handler))

    return original, factory


def test_backfill_with_token_keeps_commits_as_metadata(team, monkeypatch):
    merged = samples.pull_request(REPO, 5, "Menu page", "minh-n", state="closed", merged=True)
    commits = [
        samples.commit("a1", "Add menu model", "minh-n"),
        samples.commit("b2", "Style menu\n\nCo-authored-by: Sarah K <sarah@example.edu>", "minh-n"),
    ]

    def handler(request: httpx.Request) -> httpx.Response:
        assert request.headers["Authorization"] == "Bearer ghp_test"
        path = request.url.path
        if path == f"/repos/{REPO}":
            return httpx.Response(200, json={"full_name": REPO})
        if path == f"/repos/{REPO}/pulls":
            return httpx.Response(200, json=[merged])
        if path == f"/repos/{REPO}/pulls/5/commits":
            return httpx.Response(200, json=commits)
        if path == f"/repos/{REPO}/pulls/5/reviews":
            return httpx.Response(200, json=[])
        if path == f"/repos/{REPO}/issues":
            return httpx.Response(200, json=[{"number": 5, "pull_request": {}}])
        return httpx.Response(404)

    _, factory = _mock_github(handler)
    monkeypatch.setattr(gh_client, "make_client", factory)
    monkeypatch.setattr("app.routers.github.make_client", factory)
    monkeypatch.setattr("app.github.service.make_client", factory)

    connect_repo(team["alex"], team["pid"], access_token="ghp_test")
    result = team["minh"].post(f"/api/projects/{team['pid']}/github/backfill")
    assert result.json() == {"pull_requests": 1, "issues": 0}
    # Running it again changes nothing.
    team["minh"].post(f"/api/projects/{team['pid']}/github/backfill")

    [record] = records(team["pid"])
    assert [c["sha"] for c in record.meta["commits"]] == ["a1", "b2"]
    # Sarah is matched by the email on her GroupProof account.
    assert contributor_bases(record) == {("Minh", "actor"), ("Sarah", "co_author")}


def test_backfill_error_is_recorded(team, monkeypatch):
    def handler(request):
        if request.url.path == f"/repos/{REPO}":
            return httpx.Response(200, json={"full_name": REPO})
        return httpx.Response(401)

    _, factory = _mock_github(handler)
    monkeypatch.setattr("app.routers.github.make_client", factory)
    monkeypatch.setattr("app.github.service.make_client", factory)
    connect_repo(team["alex"], team["pid"], access_token="ghp_bad")
    response = team["alex"].post(f"/api/projects/{team['pid']}/github/backfill")
    assert response.status_code == 502
    integration = team["alex"].get(f"/api/projects/{team['pid']}").json()["integration"]
    assert integration["last_backfill_error"] == "GitHub rejected the access token."

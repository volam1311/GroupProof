import pytest
from sqlalchemy import select

from app.db import SessionLocal
from app.github import samples
from app.models import EvidenceRecord
from tests.conftest import connect_repo, create_project, join, send_webhook

REPO = "campusbite/web"


@pytest.fixture
def team(client_factory):
    alex, james, sarah = client_factory("Alex"), client_factory("James"), client_factory("Sarah")
    pid = create_project(alex)["id"]
    ids = {"alex": alex.get(f"/api/projects/{pid}").json()["me"]["id"]}
    ids["james"] = join(alex, james, pid)["id"]
    ids["sarah"] = join(alex, sarah, pid)["id"]
    alex.patch(f"/api/projects/{pid}/members/me", json={"github_login": "alexdev"})
    integration = connect_repo(alex, pid)
    return {"alex": alex, "james": james, "sarah": sarah, "pid": pid, "ids": ids, "integration": integration}


def closed_issue(team) -> dict:
    issue = samples.issue(REPO, 12, "Continuous integration", "alexdev", state="closed")
    send_webhook(team["alex"], team["integration"], "issues", samples.issue_event(REPO, "closed", issue, "alexdev"))
    return _only(team)


def _only(team) -> dict:
    with SessionLocal() as db:
        record_id = db.scalar(select(EvidenceRecord.id).where(EvidenceRecord.project_id == team["pid"]))
    return team["alex"].get(f"/api/projects/{team['pid']}/evidence/{record_id}").json()


def test_who_else_adds_a_person_and_keeps_the_github_line(team):
    record = closed_issue(team)
    assert record["recorded_line"] == "GitHub recorded Alex."
    assert record["also_named_line"] == "No one else named yet."
    assert record["who_else_state"] == "open"

    url = f"/api/projects/{team['pid']}/evidence/{record['id']}"
    answered = team["alex"].post(f"{url}/who-else", json={"member_ids": [team["ids"]["james"]]}).json()
    assert answered["recorded_line"] == "GitHub recorded Alex."
    assert answered["also_named_line"] == "The team also names James."
    assert answered["actor_login"] == "alexdev"
    assert [p["name"] for p in answered["named"]] == ["Alex", "James"]
    assert answered["who_else_state"] == "answered"

    history = [h["action"] for h in team["alex"].get(f"{url}/history").json()]
    assert history == ["evidence.recorded", "evidence.who_else_answered"]


def test_skip_is_allowed(team):
    record = closed_issue(team)
    url = f"/api/projects/{team['pid']}/evidence/{record['id']}"
    skipped = team["alex"].post(f"{url}/who-else", json={"skip": True}).json()
    assert skipped["who_else_state"] == "skipped"
    assert team["alex"].post(f"{url}/who-else", json={}).status_code == 400


def test_github_actor_cannot_be_removed_but_team_names_can(team):
    record = closed_issue(team)
    url = f"/api/projects/{team['pid']}/evidence/{record['id']}"
    assert team["james"].delete(f"{url}/contributors/{team['ids']['alex']}").status_code == 400
    team["alex"].post(f"{url}/contributors", json={"member_id": team["ids"]["james"]})
    # Sarah neither added James nor is James.
    assert team["sarah"].delete(f"{url}/contributors/{team['ids']['james']}").status_code == 403
    after = team["james"].delete(f"{url}/contributors/{team['ids']['james']}").json()
    assert after["also_named_line"] == "No one else named yet."


def test_manual_evidence_and_task_links(team):
    pid = team["pid"]
    task = team["sarah"].post(
        f"/api/projects/{pid}/tasks", json={"name": "Write the test plan", "expects": "document"}
    ).json()
    record = team["sarah"].post(
        f"/api/projects/{pid}/evidence",
        json={
            "title": "Test plan v2",
            "url": "https://docs.example.edu/test-plan",
            "evidence_type": "document",
            "task_ids": [task["id"]],
        },
    ).json()
    assert record["source"] == "manual"
    assert record["recorded_line"] == "Manually submitted by Sarah."
    assert record["labels"] == ["manually_submitted", "team_confirmed"]
    assert record["task_links"][0]["status"] == "team_confirmed"


def test_citation_creates_a_suggestion_that_waits(team):
    pid = team["pid"]
    task = team["alex"].post(f"/api/projects/{pid}/tasks", json={"name": "Implement authentication"}).json()
    pr = samples.pull_request(REPO, 40, "Login endpoint", "alexdev", body="Part of #task: Implement authentication")
    send_webhook(team["alex"], team["integration"], "pull_request", samples.pull_request_event(REPO, "opened", pr))
    record = _only(team)
    assert record["task_links"] == [
        {"task_id": task["id"], "task_name": "Implement authentication", "status": "suggested", "origin": "citation"}
    ]
    assert "suggested" in record["labels"]

    url = f"/api/projects/{pid}/evidence/{record['id']}"
    rejected = team["alex"].delete(f"{url}/tasks/{task['id']}").json()
    assert rejected["task_links"] == []
    # An edit to the PR does not bring the rejected suggestion back.
    send_webhook(team["alex"], team["integration"], "pull_request", samples.pull_request_event(REPO, "edited", pr))
    assert _only(team)["task_links"] == []

    confirmed = team["alex"].post(f"{url}/tasks", json={"task_id": task["id"]}).json()
    assert confirmed["task_links"][0]["status"] == "team_confirmed"


def test_dispute_open_and_resolve(team):
    record = closed_issue(team)
    url = f"/api/projects/{team['pid']}/evidence/{record['id']}"
    disputed = team["james"].post(f"{url}/disputes", json={"reason": "Wrong task label"}).json()
    assert "disputed" in disputed["labels"]
    dispute_id = disputed["disputes"][0]["id"]
    resolved = team["alex"].post(
        f"{url}/disputes/{dispute_id}/resolve", json={"resolution": "Moved to CI label"}
    ).json()
    assert "disputed" not in resolved["labels"]
    assert resolved["disputes"][0]["resolved_by"] == "Alex"
    history = [h["action"] for h in team["alex"].get(f"{url}/history").json()]
    assert history[-2:] == ["evidence.dispute_opened", "evidence.dispute_resolved"]

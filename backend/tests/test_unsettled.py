from app.github import samples
from tests.conftest import connect_repo, create_project, join, send_webhook

REPO = "campusbite/web"
MEMBER_NAMES = ("Alex", "Minh", "Sarah")


def test_unsettled_names_tasks_and_events_never_people(client_factory):
    alex, minh, sarah = client_factory("Alex"), client_factory("Minh"), client_factory("Sarah")
    pid = create_project(alex)["id"]
    join(alex, minh, pid)
    join(alex, sarah, pid)
    alex.patch(f"/api/projects/{pid}/members/me", json={"github_login": "alexdev"})
    minh.patch(f"/api/projects/{pid}/members/me", json={"github_login": "minh-n"})
    integration = connect_repo(alex, pid)
    alex.post(f"/api/projects/{pid}/tasks", json={"name": "Write the test plan", "expects": "document"})
    alex.post(f"/api/projects/{pid}/tasks", json={"name": "Implement authentication", "expects": "code"})

    merged = samples.pull_request(REPO, 32, "Database schema", "minh-n", state="closed", merged=True)
    send_webhook(alex, integration, "pull_request", samples.pull_request_event(REPO, "closed", merged))
    stranger = samples.pull_request(REPO, 33, "Menu page", "outside-dev")
    send_webhook(alex, integration, "pull_request", samples.pull_request_event(REPO, "opened", stranger))

    items = alex.get(f"/api/projects/{pid}/unsettled").json()
    texts = [i["text"] for i in items]
    assert "\u201cDatabase schema\u201d has no answer yet to \u201cwho else should be on this?\u201d" in texts
    assert "The pull request \u201cDatabase schema\u201d has no task label." in texts
    assert "\u201cWrite the test plan\u201d has no document yet." in texts
    assert "\u201cImplement authentication\u201d has no pull request yet." in texts
    assert any("@outside-dev" in t for t in texts)
    for text in texts:
        for name in MEMBER_NAMES:
            assert name not in text, text

    # Sarah attaches the test plan: the task line goes away. Nothing ever said Sarah had nothing.
    task_id = next(i["task_id"] for i in items if "test plan" in i["text"])
    sarah.post(
        f"/api/projects/{pid}/evidence",
        json={"title": "Test plan", "url": "https://docs.example.edu/plan", "task_ids": [task_id]},
    )
    texts = [i["text"] for i in alex.get(f"/api/projects/{pid}/unsettled").json()]
    assert not any("test plan" in t for t in texts)

    summary = alex.get("/api/projects").json()[0]
    assert summary["unsettled"] == len(alex.get(f"/api/projects/{pid}/unsettled").json())


def test_timeline_filters_and_newest_first(client_factory):
    alex, minh = client_factory("Alex"), client_factory("Minh")
    pid = create_project(alex)["id"]
    minh_id = join(alex, minh, pid)["id"]
    minh.patch(f"/api/projects/{pid}/members/me", json={"github_login": "minh-n"})
    integration = connect_repo(alex, pid)
    older = samples.pull_request(REPO, 1, "Schema", "minh-n", created_at="2026-11-01T00:00:00Z")
    newer = samples.pull_request(REPO, 2, "Routes", "alexdev", created_at="2026-11-05T00:00:00Z")
    for pr in (older, newer):
        send_webhook(alex, integration, "pull_request", samples.pull_request_event(REPO, "opened", pr))
    alex.post(
        f"/api/projects/{pid}/evidence",
        json={"title": "Meeting notes", "url": "https://docs.example.edu/m1",
              "evidence_type": "meeting_notes", "occurred_at": "2026-11-03T00:00:00Z"},
    )

    titles = [e["title"] for e in alex.get(f"/api/projects/{pid}/timeline").json()]
    assert titles == ["Routes", "Meeting notes", "Schema"]
    assert [e["title"] for e in alex.get(f"/api/projects/{pid}/timeline?member_id={minh_id}").json()] == ["Schema"]
    assert [e["title"] for e in alex.get(f"/api/projects/{pid}/timeline?source=manual").json()] == ["Meeting notes"]
    ranged = alex.get(
        f"/api/projects/{pid}/timeline",
        params={"date_from": "2026-11-02T00:00:00Z", "date_to": "2026-11-04T00:00:00Z"},
    ).json()
    assert [e["title"] for e in ranged] == ["Meeting notes"]
    assert all(e["source_url"] for e in alex.get(f"/api/projects/{pid}/timeline").json())

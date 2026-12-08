"""PLAN.md section 13, end to end, through the public API."""

import re

from app.github import samples
from tests.conftest import connect_repo, create_project, join, send_webhook

REPO = "campusbite/web"
PEOPLE = ["Alex", "James", "Minh", "Sarah"]


def section(md: str, name: str) -> str:
    start = md.index(f"\n## {name}\n")
    following = md.find("\n## ", start + 1)
    return md[start:following if following != -1 else None]


def test_section_13_first_slice(client_factory):
    alex, minh, sarah, james = (client_factory(n) for n in ("Alex", "Minh", "Sarah", "James"))

    # 1. Create a project and invite members.
    pid = create_project(alex)["id"]
    ids = {"Alex": alex.get(f"/api/projects/{pid}").json()["me"]["id"]}
    for name, client in (("Minh", minh), ("Sarah", sarah), ("James", james)):
        ids[name] = join(alex, client, pid)["id"]
    for client, login in ((alex, "alexdev"), (minh, "minh-n"), (sarah, "sarahk"), (james, "jamesw")):
        client.patch(f"/api/projects/{pid}/members/me", json={"github_login": login})

    # 2. Add a task label.
    auth_task = alex.post(
        f"/api/projects/{pid}/tasks", json={"name": "Implement authentication", "expects": "code"}
    ).json()

    # 3. Connect one repository.
    integration = connect_repo(alex, pid)

    # 4. Receive a pull request webhook; commits do not become rows.
    pr = samples.pull_request(REPO, 32, "Authentication endpoint", "alexdev", body="Adds login and sessions.")
    send_webhook(alex, integration, "pull_request", samples.pull_request_event(REPO, "opened", pr))
    merged = samples.pull_request(
        REPO, 32, "Authentication endpoint", "alexdev", body="Adds login and sessions.", state="closed", merged=True
    )
    send_webhook(alex, integration, "pull_request", samples.pull_request_event(REPO, "closed", merged))

    # 5. It is on the timeline; the unsettled lines name the event, not a person.
    timeline = alex.get(f"/api/projects/{pid}/timeline").json()
    assert [e["title"] for e in timeline] == ["Authentication endpoint"]
    pr_id = timeline[0]["id"]
    unsettled = [i["text"] for i in alex.get(f"/api/projects/{pid}/unsettled").json()]
    assert "The pull request \u201cAuthentication endpoint\u201d has no task label." in unsettled
    assert any("who else should be on this?" in t for t in unsettled)
    assert not any(name in t for t in unsettled for name in PEOPLE)

    # 6. Link it to the label; a review copies Sarah on; the GitHub line is unchanged.
    alex.post(f"/api/projects/{pid}/evidence/{pr_id}/tasks", json={"task_id": auth_task["id"]})
    send_webhook(alex, integration, "pull_request_review", samples.review_event(REPO, merged, "sarahk"))
    pr_record = alex.get(f"/api/projects/{pid}/evidence/{pr_id}").json()
    assert pr_record["recorded_line"] == "GitHub recorded Alex."
    assert pr_record["also_named_line"] == "The team also names Sarah (reviewed on GitHub)."
    alex.post(f"/api/projects/{pid}/evidence/{pr_id}/who-else", json={"skip": True})

    # 7. A manual test-plan link on another label. Before it exists, the missing line names the task.
    plan_task = alex.post(
        f"/api/projects/{pid}/tasks", json={"name": "Write the test plan", "expects": "document"}
    ).json()
    unsettled = [i["text"] for i in alex.get(f"/api/projects/{pid}/unsettled").json()]
    assert "\u201cWrite the test plan\u201d has no document yet." in unsettled
    sarah.post(
        f"/api/projects/{pid}/evidence",
        json={
            "title": "Test plan",
            "url": "https://docs.example.edu/campusbite/test-plan",
            "evidence_type": "document",
            "occurred_at": "2026-11-20T00:00:00Z",
            "task_ids": [plan_task["id"]],
        },
    )
    unsettled = [i["text"] for i in alex.get(f"/api/projects/{pid}/unsettled").json()]
    assert not any("test plan" in t for t in unsettled)

    # 8. A second GitHub event; answer "who else" with another member.
    issue = samples.issue(REPO, 12, "Set up continuous integration", "alexdev", state="closed")
    send_webhook(alex, integration, "issues", samples.issue_event(REPO, "closed", issue, "alexdev"))
    issue_id = next(e["id"] for e in alex.get(f"/api/projects/{pid}/timeline").json() if e["title"].startswith("Set up"))
    corrected = alex.post(
        f"/api/projects/{pid}/evidence/{issue_id}/who-else", json={"member_ids": [ids["James"]]}
    ).json()
    assert corrected["recorded_line"] == "GitHub recorded Alex."
    assert corrected["also_named_line"] == "The team also names James."

    # Phase 2: each person writes and checks their own section.
    james.put(f"/api/projects/{pid}/statement/sections/me", json={"body": "Paired with Alex on CI."})
    james.post(f"/api/projects/{pid}/statement/sections/me/check")

    # 9. Export.
    md = minh.post(f"/api/projects/{pid}/statement/export").json()["markdown"]

    positions = [md.index(f"\n## {name}\n") for name in PEOPLE]
    assert positions == sorted(positions), "sections must be in name order"

    alex_section, james_section = section(md, "Alex"), section(md, "James")
    for text in (alex_section, james_section):
        assert "[Set up continuous integration](https://github.com/campusbite/web/issues/12)" in text
        assert "GitHub recorded Alex." in text
        assert "The team also names James." in text
    assert "Paired with Alex on CI." in james_section
    assert "- James: checked on" in md
    assert "- Alex: not checked yet" in md

    assert "[Authentication endpoint](https://github.com/campusbite/web/pull/32)" in alex_section
    assert "Task: Implement authentication." in alex_section
    assert "The team also names Sarah (reviewed on GitHub)." in section(md, "Sarah")

    sarah_section = section(md, "Sarah")
    assert "[Test plan](https://docs.example.edu/campusbite/test-plan)" in sarah_section
    assert "Manually submitted by Sarah." in sarah_section
    assert "Minh" in md and "_No evidence is named in this section yet._" in section(md, "Minh")

    # Nothing is a percentage, a rank, a total, or a count beside a name.
    assert "%" not in md
    for name in PEOPLE:
        assert not re.search(rf"{name}\W{{0,3}}\(?\d+\)?\s*(items|events|commits|evidence)?\s*$", md, re.M), name
        assert not re.search(rf"## {name}.*\d", md)
    assert not re.search(r"\b(rank|score|grade|percent)", md, re.I)

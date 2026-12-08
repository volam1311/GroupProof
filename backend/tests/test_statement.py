from tests.conftest import create_project, join


def test_member_edits_and_checks_only_their_own_section(client_factory):
    zoe, alex = client_factory("Zoe"), client_factory("Alex")
    pid = create_project(zoe)["id"]
    join(zoe, alex, pid)

    statement = alex.get(f"/api/projects/{pid}/statement").json()
    assert [s["name"] for s in statement["sections"]] == ["Alex", "Zoe"]
    assert [s["is_me"] for s in statement["sections"]] == [True, False]

    alex.put(f"/api/projects/{pid}/statement/sections/me", json={"body": "I built the login flow."})
    checked = alex.post(f"/api/projects/{pid}/statement/sections/me/check").json()
    mine = checked["sections"][0]
    assert mine["body"] == "I built the login flow." and mine["checked_at"]
    assert checked["sections"][1]["body"] == ""

    # Editing the words clears the check; saving the same words does not.
    same = alex.put(f"/api/projects/{pid}/statement/sections/me", json={"body": "I built the login flow."}).json()
    assert same["sections"][0]["checked_at"]
    edited = alex.put(f"/api/projects/{pid}/statement/sections/me", json={"body": "I paired on login."}).json()
    assert edited["sections"][0]["checked_at"] is None


def test_short_section_is_allowed_and_export_snapshots_who_checked(client_factory):
    alex, minh = client_factory("Alex"), client_factory("Minh")
    pid = create_project(alex)["id"]
    join(alex, minh, pid)
    minh.post(f"/api/projects/{pid}/statement/sections/me/check")

    snap = alex.post(f"/api/projects/{pid}/statement/export").json()
    assert snap["exported_by"] == "Alex"
    assert [(c["name"], bool(c["checked_at"])) for c in snap["checked"]] == [("Alex", False), ("Minh", True)]
    md = snap["markdown"]
    assert "- Alex: not checked yet" in md
    assert "- Minh: checked on" in md
    assert md.index("## Alex") < md.index("## Minh")

    listed = alex.get(f"/api/projects/{pid}/statement/snapshots").json()
    assert [s["id"] for s in listed] == [snap["id"]]
    download = minh.get(f"/api/projects/{pid}/statement/snapshots/{snap['id']}/download")
    assert download.headers["content-type"].startswith("text/markdown")
    assert "attachment" in download.headers["content-disposition"]
    assert download.text == md


def test_export_prints_dates_in_the_requested_timezone(client_factory):
    alex = client_factory("Alex")
    pid = create_project(
        alex, starts_at="2026-11-01T00:00:00+11:00", deadline="2026-12-20T23:59:00+11:00"
    )["id"]
    md = alex.post(f"/api/projects/{pid}/statement/export", json={"timezone": "Australia/Melbourne"}).json()["markdown"]
    assert "Period: 1 Nov 2026 to 20 Dec 2026" in md
    utc = alex.post(f"/api/projects/{pid}/statement/export", json={"timezone": "Not/AZone"}).json()["markdown"]
    assert "Period: 31 Oct 2026 to 20 Dec 2026" in utc


def test_period_validation(client_factory):
    alex = client_factory("Alex")
    pid = create_project(alex)["id"]
    bad = alex.patch(
        f"/api/projects/{pid}/statement/period",
        json={"period_start": "2026-12-01T00:00:00Z", "period_end": "2026-11-01T00:00:00Z"},
    )
    assert bad.status_code == 400

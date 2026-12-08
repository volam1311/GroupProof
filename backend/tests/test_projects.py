from tests.conftest import create_project, join


def test_signup_login_and_me(client_factory):
    alex = client_factory("Alex")
    assert alex.get("/api/auth/me").json()["name"] == "Alex"
    alex.post("/api/auth/logout")
    alex.cookies.clear()
    assert alex.get("/api/auth/me").status_code == 401
    bad = alex.post("/api/auth/login", json={"email": "alex@example.edu", "password": "wrong-pass"})
    assert bad.status_code == 401
    ok = alex.post("/api/auth/login", json={"email": "ALEX@example.edu", "password": "correct-horse"})
    assert ok.status_code == 200


def test_invite_join_remove_and_audit(client_factory):
    alex, minh = client_factory("Alex"), client_factory("Minh")
    project = create_project(alex)
    pid = project["id"]
    assert minh.get(f"/api/projects/{pid}").status_code == 404

    invite = alex.post(f"/api/projects/{pid}/invitations", json={}).json()
    assert invite["url"].endswith(f"/join/{invite['token']}")
    preview = minh.get(f"/api/invitations/{invite['token']}").json()
    assert preview["project_name"] == "CampusBite web app"
    assert preview["already_member"] is False

    me = minh.post(f"/api/invitations/{invite['token']}/accept").json()["me"]
    assert me["role"] == "member"
    members = alex.get(f"/api/projects/{pid}").json()["members"]
    assert [m["name"] for m in members] == ["Alex", "Minh"]

    # Members cannot invite or remove; owners can.
    assert minh.post(f"/api/projects/{pid}/invitations", json={}).status_code == 403
    assert alex.delete(f"/api/projects/{pid}/members/{me['id']}").status_code == 204
    assert minh.get(f"/api/projects/{pid}").status_code == 404

    actions = [a["action"] for a in alex.get(f"/api/projects/{pid}/audit").json()]
    assert "member.removed" in actions and "member.joined" in actions


def test_email_bound_invite(client_factory):
    alex, sarah, james = client_factory("Alex"), client_factory("Sarah"), client_factory("James")
    pid = create_project(alex)["id"]
    invite = alex.post(f"/api/projects/{pid}/invitations", json={"email": "sarah@example.edu"}).json()
    assert james.post(f"/api/invitations/{invite['token']}/accept").status_code == 403
    assert sarah.post(f"/api/invitations/{invite['token']}/accept").status_code == 200


def test_github_login_is_unique_per_project(client_factory):
    alex, minh = client_factory("Alex"), client_factory("Minh")
    pid = create_project(alex)["id"]
    join(alex, minh, pid)
    assert alex.patch(f"/api/projects/{pid}/members/me", json={"github_login": "@alexdev"}).json()[
        "github_login"
    ] == "alexdev"
    clash = minh.patch(f"/api/projects/{pid}/members/me", json={"github_login": "AlexDev"})
    assert clash.status_code == 409


def test_github_login_accepts_a_profile_link_and_rejects_anything_else(client_factory):
    alex, minh = client_factory("Alex"), client_factory("Minh")
    pid = create_project(alex)["id"]
    join(alex, minh, pid)
    url = f"/api/projects/{pid}/members/me"

    saved = alex.patch(url, json={"github_login": " https://github.com/alex-dev/ "})
    assert saved.json()["github_login"] == "alex-dev"
    for bad in ("alex@uni.edu", "alex dev", "-alex", "alex--dev", "a" * 40, "%", "alex_dev"):
        response = minh.patch(url, json={"github_login": bad})
        assert response.status_code == 422, bad
        assert response.json()["detail"][0]["msg"].startswith("Enter your GitHub username")
    assert minh.patch(url, json={"github_login": "minh-n"}).status_code == 200
    assert minh.patch(url, json={"github_login": "  "}).json()["github_login"] is None


def test_task_labels_have_no_status(client_factory):
    alex = client_factory("Alex")
    pid = create_project(alex)["id"]
    task = alex.post(
        f"/api/projects/{pid}/tasks", json={"name": "Implement authentication", "expects": "code"}
    ).json()
    assert set(task) == {"id", "name", "group", "expects"}
    dup = alex.post(f"/api/projects/{pid}/tasks", json={"name": "implement authentication"})
    assert dup.status_code == 409

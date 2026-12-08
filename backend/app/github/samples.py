"""Realistic-shaped GitHub webhook payloads for tests and local demos."""

REPO_URL = "https://github.com/{repo}"


def _user(login: str) -> dict:
    return {"login": login, "html_url": f"https://github.com/{login}"}


def pull_request(
    repo: str,
    number: int,
    title: str,
    author: str,
    *,
    body: str = "",
    state: str = "open",
    merged: bool = False,
    draft: bool = False,
    branch: str = "feature",
    created_at: str = "2026-11-14T02:00:00Z",
    merged_at: str | None = None,
    merged_by: str | None = None,
) -> dict:
    closed = state == "closed"
    return {
        "number": number,
        "html_url": f"{REPO_URL.format(repo=repo)}/pull/{number}",
        "title": title,
        "body": body,
        "state": state,
        "draft": draft,
        "merged": merged,
        "merged_at": merged_at or ("2026-11-15T09:30:00Z" if merged else None),
        "closed_at": (merged_at or "2026-11-15T09:30:00Z") if closed else None,
        "created_at": created_at,
        "updated_at": (merged_at or "2026-11-15T09:30:00Z") if closed else created_at,
        "merged_by": _user(merged_by or author) if merged else None,
        "user": _user(author),
        "head": {"ref": branch},
        "base": {"ref": "main"},
    }


def pull_request_event(repo: str, action: str, pr: dict, sender: str | None = None) -> dict:
    return {
        "action": action,
        "number": pr["number"],
        "pull_request": pr,
        "repository": {"full_name": repo},
        "sender": _user(sender or pr["user"]["login"]),
    }


def review_event(repo: str, pr: dict, reviewer: str, state: str = "approved") -> dict:
    return {
        "action": "submitted",
        "review": {
            "id": 9000 + pr["number"],
            "user": _user(reviewer),
            "state": state,
            "html_url": f"{pr['html_url']}#pullrequestreview-{9000 + pr['number']}",
            "submitted_at": "2026-11-15T08:00:00Z",
        },
        "pull_request": pr,
        "repository": {"full_name": repo},
        "sender": _user(reviewer),
    }


def issue(
    repo: str,
    number: int,
    title: str,
    author: str,
    *,
    state: str = "open",
    body: str = "",
    created_at: str = "2026-11-10T01:00:00Z",
    closed_at: str | None = None,
) -> dict:
    return {
        "number": number,
        "html_url": f"{REPO_URL.format(repo=repo)}/issues/{number}",
        "title": title,
        "body": body,
        "state": state,
        "user": _user(author),
        "created_at": created_at,
        "closed_at": closed_at or ("2026-11-18T05:00:00Z" if state == "closed" else None),
        "updated_at": (closed_at or "2026-11-18T05:00:00Z") if state == "closed" else created_at,
    }


def issue_event(repo: str, action: str, issue_obj: dict, sender: str) -> dict:
    return {
        "action": action,
        "issue": issue_obj,
        "repository": {"full_name": repo},
        "sender": _user(sender),
    }


def commit(sha: str, message: str, author: str) -> dict:
    return {
        "sha": sha,
        "html_url": f"https://github.com/commit/{sha}",
        "commit": {"message": message},
        "author": _user(author),
    }

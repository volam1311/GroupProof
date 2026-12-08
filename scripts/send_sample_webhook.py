"""Send signed sample GitHub webhooks to a running GroupProof backend.

Copy the payload URL and secret from Team and repository in the app, then:

    cd backend
    uv run python ../scripts/send_sample_webhook.py \
        --url http://localhost:8000/api/webhooks/github/1 --secret <secret> --repo campusbite/web

By default this replays the PLAN.md section 11 example. Use --only to send one kind of event.
"""

import argparse
import json
import sys
import uuid
from pathlib import Path

import httpx

sys.path.insert(0, str(Path(__file__).resolve().parents[1] / "backend"))

from app.github import samples  # noqa: E402
from app.security import github_signature  # noqa: E402


def scenario(repo: str, logins: dict[str, str]) -> list[tuple[str, dict]]:
    alex, minh, sarah, james = (logins[k] for k in ("alex", "minh", "sarah", "james"))
    schema = samples.pull_request(repo, 31, "Database schema", minh, body="Tables for menus and orders.",
                                  created_at="2026-11-12T03:00:00Z")
    schema_merged = samples.pull_request(repo, 31, "Database schema", minh, body="Tables for menus and orders.",
                                         state="closed", merged=True, created_at="2026-11-12T03:00:00Z",
                                         merged_at="2026-11-13T04:00:00Z")
    auth = samples.pull_request(repo, 32, "Authentication endpoint", alex,
                                body="Login and sessions.\n\n#task: Implement authentication",
                                created_at="2026-11-14T02:00:00Z")
    auth_merged = samples.pull_request(repo, 32, "Authentication endpoint", alex,
                                       body="Login and sessions.\n\n#task: Implement authentication",
                                       state="closed", merged=True, created_at="2026-11-14T02:00:00Z",
                                       merged_at="2026-11-15T09:30:00Z")
    ci = samples.issue(repo, 12, "Set up continuous integration", alex, created_at="2026-11-10T01:00:00Z")
    ci_closed = samples.issue(repo, 12, "Set up continuous integration", alex, state="closed",
                              created_at="2026-11-10T01:00:00Z", closed_at="2026-11-18T05:00:00Z")
    menu = samples.pull_request(repo, 34, "Menu page", james, draft=True, branch="menu",
                                body="Work in progress on the menu.", created_at="2026-11-19T06:00:00Z")
    return [
        ("pull_request", samples.pull_request_event(repo, "opened", schema)),
        ("pull_request", samples.pull_request_event(repo, "closed", schema_merged)),
        ("pull_request", samples.pull_request_event(repo, "opened", auth)),
        ("pull_request_review", samples.review_event(repo, auth, sarah)),
        ("pull_request", samples.pull_request_event(repo, "closed", auth_merged)),
        ("issues", samples.issue_event(repo, "opened", ci, alex)),
        ("issues", samples.issue_event(repo, "closed", ci_closed, alex)),
        ("pull_request", samples.pull_request_event(repo, "opened", menu)),
    ]


def main() -> None:
    parser = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    parser.add_argument("--url", required=True, help="Payload URL shown in the app")
    parser.add_argument("--secret", required=True, help="Webhook secret shown in the app")
    parser.add_argument("--repo", default="campusbite/web", help="Must match the connected repository")
    parser.add_argument("--only", choices=["pull_request", "pull_request_review", "issues"])
    for name in ("alex", "minh", "sarah", "james"):
        parser.add_argument(f"--{name}", default=f"{name}-dev", help=f"GitHub login to use for {name.title()}")
    args = parser.parse_args()

    logins = {n: getattr(args, n) for n in ("alex", "minh", "sarah", "james")}
    events = [e for e in scenario(args.repo, logins) if not args.only or e[0] == args.only]
    with httpx.Client(timeout=10) as client:
        for event, payload in events:
            body = json.dumps(payload).encode()
            response = client.post(
                args.url,
                content=body,
                headers={
                    "Content-Type": "application/json",
                    "X-GitHub-Event": event,
                    "X-GitHub-Delivery": str(uuid.uuid4()),
                    "X-Hub-Signature-256": github_signature(args.secret, body),
                },
            )
            label = payload.get("pull_request", payload.get("issue", {})).get("title")
            print(f"{response.status_code} {event}:{payload['action']:<10} {label}  {response.text}")
            response.raise_for_status()


if __name__ == "__main__":
    main()

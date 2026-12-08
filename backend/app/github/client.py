from collections.abc import Iterator

import httpx

from app.config import get_settings

MAX_PAGES = 10


class GitHubError(Exception):
    pass


class GitHubClient:
    def __init__(self, token: str | None, transport: httpx.BaseTransport | None = None):
        headers = {
            "Accept": "application/vnd.github+json",
            "X-GitHub-Api-Version": "2022-11-28",
            "User-Agent": "GroupProof",
        }
        if token:
            headers["Authorization"] = f"Bearer {token}"
        self.http = httpx.Client(
            base_url=get_settings().github_api_url, headers=headers, timeout=20, transport=transport
        )

    def close(self) -> None:
        self.http.close()

    def __enter__(self) -> "GitHubClient":
        return self

    def __exit__(self, *exc) -> None:
        self.close()

    def _get(self, path: str, params: dict | None = None) -> httpx.Response:
        try:
            response = self.http.get(path, params=params)
        except httpx.HTTPError as exc:
            raise GitHubError(f"Could not reach GitHub: {exc}") from exc
        if response.status_code == 401:
            raise GitHubError("GitHub rejected the access token.")
        if response.status_code == 403 and response.headers.get("x-ratelimit-remaining") == "0":
            raise GitHubError("GitHub rate limit reached. Try the backfill again later.")
        if response.status_code == 404:
            raise GitHubError("GitHub could not find that repository with this token.")
        if response.status_code >= 400:
            raise GitHubError(f"GitHub returned {response.status_code}.")
        return response

    def _paginate(self, path: str, params: dict | None = None) -> Iterator[dict]:
        params = {"per_page": 100, **(params or {})}
        url: str | None = path
        for _ in range(MAX_PAGES):
            if url is None:
                return
            response = self._get(url, params)
            yield from response.json()
            url = response.links.get("next", {}).get("url")
            params = None  # the next link already carries the query

    def get_repo(self, repo: str) -> dict:
        return self._get(f"/repos/{repo}").json()

    def get_pull(self, repo: str, number: int) -> dict:
        return self._get(f"/repos/{repo}/pulls/{number}").json()

    def list_pulls(self, repo: str) -> Iterator[dict]:
        return self._paginate(f"/repos/{repo}/pulls", {"state": "all", "sort": "updated"})

    def list_reviews(self, repo: str, number: int) -> list[dict]:
        return list(self._paginate(f"/repos/{repo}/pulls/{number}/reviews"))

    def list_pull_commits(self, repo: str, number: int) -> list[dict]:
        return list(self._paginate(f"/repos/{repo}/pulls/{number}/commits"))

    def list_issues(self, repo: str) -> Iterator[dict]:
        return self._paginate(f"/repos/{repo}/issues", {"state": "all", "sort": "updated"})


def make_client(token: str | None) -> GitHubClient:
    """Indirection so tests can supply a mock transport."""
    return GitHubClient(token)

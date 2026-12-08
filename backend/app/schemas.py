import re
from datetime import datetime

from pydantic import BaseModel, ConfigDict, EmailStr, Field, HttpUrl, field_validator
from pydantic_core import PydanticCustomError

REPO_NAME = re.compile(r"[A-Za-z0-9_.-]+/[A-Za-z0-9_.-]+")
# GitHub usernames: letters, digits, and single hyphens, not at either end, at most 39 characters.
GITHUB_LOGIN = re.compile(r"[A-Za-z0-9](?:[A-Za-z0-9]|-(?=[A-Za-z0-9])){0,38}")


class ORM(BaseModel):
    model_config = ConfigDict(from_attributes=True)


# Auth

class SignupIn(BaseModel):
    email: EmailStr
    name: str = Field(min_length=1, max_length=200)
    password: str = Field(min_length=8, max_length=200)


class LoginIn(BaseModel):
    email: EmailStr
    password: str


class UserOut(ORM):
    id: int
    email: str
    name: str


# Projects and members

class ProjectIn(BaseModel):
    name: str = Field(min_length=1, max_length=200)
    description: str = ""
    course: str | None = None
    starts_at: datetime | None = None
    deadline: datetime


class ProjectPatch(BaseModel):
    name: str | None = Field(default=None, min_length=1, max_length=200)
    description: str | None = None
    course: str | None = None
    starts_at: datetime | None = None
    deadline: datetime | None = None


class MemberOut(BaseModel):
    id: int
    user_id: int
    name: str
    email: str
    role: str
    github_login: str | None
    joined_at: datetime


class IntegrationOut(BaseModel):
    id: int
    repo_full_name: str
    include_issues: bool
    has_token: bool
    webhook_url: str
    connected_at: datetime
    last_backfill_at: datetime | None
    last_backfill_error: str | None
    failed_deliveries: int


class ProjectSummary(BaseModel):
    id: int
    name: str
    course: str | None
    deadline: datetime
    role: str
    unsettled: int


class ProjectOut(BaseModel):
    id: int
    name: str
    description: str
    course: str | None
    starts_at: datetime | None
    deadline: datetime
    me: MemberOut
    members: list[MemberOut]
    integration: IntegrationOut | None


class MemberPatch(BaseModel):
    github_login: str | None = Field(default=None, max_length=100)

    @field_validator("github_login")
    @classmethod
    def github_username(cls, value: str | None) -> str | None:
        """Accepts a username, @username, or a profile link, and returns the username. Blank clears it."""
        login = (value or "").strip()
        login = re.sub(r"^(https?://)?(www\.)?github\.com/", "", login, flags=re.IGNORECASE)
        login = login.removesuffix("/").removeprefix("@")
        if not login:
            return None
        if not GITHUB_LOGIN.fullmatch(login):
            raise PydanticCustomError(
                "github_login",
                "Enter your GitHub username, such as octocat. It is shown on your GitHub profile page.",
            )
        return login


class InviteIn(BaseModel):
    email: EmailStr | None = None


class InviteOut(BaseModel):
    token: str
    url: str
    email: str | None
    expires_at: datetime


class InvitePreview(BaseModel):
    project_name: str
    course: str | None
    invited_by: str
    expires_at: datetime
    already_member: bool


class AuditOut(BaseModel):
    id: int
    action: str
    target_type: str
    target_id: int | None
    actor: str | None
    detail: dict
    created_at: datetime


# Tasks

class TaskIn(BaseModel):
    name: str = Field(min_length=1, max_length=200)
    group: str | None = Field(default=None, max_length=100)
    expects: str = Field(default="any", pattern="^(any|document|code)$")


class TaskPatch(BaseModel):
    name: str | None = Field(default=None, min_length=1, max_length=200)
    group: str | None = Field(default=None, max_length=100)
    expects: str | None = Field(default=None, pattern="^(any|document|code)$")


class TaskOut(ORM):
    id: int
    name: str
    group: str | None
    expects: str


# GitHub

class ConnectRepoIn(BaseModel):
    repo_full_name: str
    access_token: str | None = Field(default=None, max_length=500)
    include_issues: bool = True
    consent: bool

    @field_validator("repo_full_name")
    @classmethod
    def owner_and_name(cls, value: str) -> str:
        """Accepts owner/name or a pasted GitHub URL, and returns owner/name."""
        name = value.strip()
        name = re.sub(r"^(https?://)?(www\.)?github\.com/", "", name, flags=re.IGNORECASE)
        name = re.sub(r"^git@github\.com:", "", name, flags=re.IGNORECASE)
        name = name.removesuffix("/").removesuffix(".git")
        if not REPO_NAME.fullmatch(name):
            raise PydanticCustomError(
                "repo_name",
                "Enter the repository as owner/name, such as campusbite/web, or paste its GitHub link.",
            )
        return name


class ConnectRepoOut(IntegrationOut):
    webhook_secret: str


# Evidence

MANUAL_TYPES = (
    "document",
    "spreadsheet",
    "research_notes",
    "meeting_notes",
    "test_results",
    "design",
    "presentation",
    "other",
)


class ManualEvidenceIn(BaseModel):
    title: str = Field(min_length=1, max_length=500)
    url: HttpUrl
    evidence_type: str = Field(default="document", pattern="^(" + "|".join(MANUAL_TYPES) + ")$")
    description: str = ""
    occurred_at: datetime | None = None
    task_ids: list[int] = []
    contributor_ids: list[int] = []


class WhoElseIn(BaseModel):
    member_ids: list[int] = []
    skip: bool = False


class AddContributorIn(BaseModel):
    member_id: int


class LinkTaskIn(BaseModel):
    task_id: int


class DisputeIn(BaseModel):
    reason: str = Field(min_length=1, max_length=4000)


class ResolveDisputeIn(BaseModel):
    resolution: str = Field(min_length=1, max_length=4000)


class PersonRef(BaseModel):
    member_id: int
    name: str


class ContributorOut(BaseModel):
    member_id: int
    name: str
    basis: str
    added_by: str | None
    added_at: datetime


class TaskLinkOut(BaseModel):
    task_id: int
    task_name: str
    status: str
    origin: str


class DisputeOut(BaseModel):
    id: int
    raised_by: str
    reason: str
    status: str
    resolution: str | None
    resolved_by: str | None
    created_at: datetime
    resolved_at: datetime | None


class EvidenceOut(BaseModel):
    id: int
    source: str
    evidence_type: str
    source_id: str
    source_url: str | None
    title: str
    description: str
    occurred_at: datetime
    ingested_at: datetime
    actor_login: str | None
    actor: PersonRef | None
    recorded_line: str | None
    also_named_line: str
    named: list[PersonRef]
    contributors: list[ContributorOut]
    who_else_state: str
    labels: list[str]
    task_links: list[TaskLinkOut]
    disputes: list[DisputeOut]
    commits: list[dict]
    draft: bool


class HistoryOut(BaseModel):
    action: str
    actor: str | None
    detail: dict
    created_at: datetime


# Unsettled

class UnsettledItem(BaseModel):
    kind: str
    text: str
    evidence_id: int | None = None
    task_id: int | None = None


# Statement

class SectionIn(BaseModel):
    body: str = Field(max_length=20000)


class StatementItem(BaseModel):
    evidence: EvidenceOut


class SectionOut(BaseModel):
    member_id: int
    name: str
    body: str
    checked_at: datetime | None
    is_me: bool
    items: list[EvidenceOut]


class StatementOut(BaseModel):
    id: int
    project_name: str
    course: str | None
    period_start: datetime | None
    period_end: datetime | None
    sections: list[SectionOut]
    unsettled: list[UnsettledItem]


class ExportIn(BaseModel):
    # IANA zone used to print dates, such as "Australia/Melbourne". Unknown zones fall back to UTC.
    timezone: str | None = Field(default=None, max_length=64)


class PeriodIn(BaseModel):
    period_start: datetime | None = None
    period_end: datetime | None = None


class SnapshotOut(BaseModel):
    id: int
    created_at: datetime
    exported_by: str
    checked: list[dict]


class SnapshotDetail(SnapshotOut):
    markdown: str

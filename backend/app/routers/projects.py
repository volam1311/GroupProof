from datetime import timedelta

from fastapi import APIRouter, HTTPException, status
from sqlalchemy import select

from app import audit, unsettled
from app.config import get_settings
from app.db import utcnow
from app.deps import DB, CurrentUser, Member, Owner
from app.github.identity import remap_project_actors
from app.github.service import integration_out, project_integration
from app.models import AuditLog, Invitation, Project, ProjectMember, User
from app.schemas import (
    AuditOut,
    InviteIn,
    InviteOut,
    InvitePreview,
    MemberOut,
    MemberPatch,
    ProjectIn,
    ProjectOut,
    ProjectPatch,
    ProjectSummary,
)
from app.security import new_token
from app.serializers import active_members, member_out

router = APIRouter(prefix="/api", tags=["projects"])


def project_out(db: DB, project: Project, me: ProjectMember) -> ProjectOut:
    return ProjectOut(
        id=project.id,
        name=project.name,
        description=project.description,
        course=project.course,
        starts_at=project.starts_at,
        deadline=project.deadline,
        me=member_out(me),
        members=[member_out(m) for m in active_members(db, project.id)],
        integration=integration_out(db, project_integration(db, project.id)),
    )


@router.get("/projects", response_model=list[ProjectSummary])
def list_projects(db: DB, user: CurrentUser) -> list[ProjectSummary]:
    rows = db.execute(
        select(Project, ProjectMember)
        .join(ProjectMember, ProjectMember.project_id == Project.id)
        .where(ProjectMember.user_id == user.id, ProjectMember.active.is_(True))
        .order_by(Project.deadline)
    ).all()
    return [
        ProjectSummary(
            id=p.id, name=p.name, course=p.course, deadline=p.deadline, role=m.role,
            unsettled=len(unsettled.compute(db, p.id)),
        )
        for p, m in rows
    ]


@router.post("/projects", response_model=ProjectOut, status_code=status.HTTP_201_CREATED)
def create_project(body: ProjectIn, db: DB, user: CurrentUser) -> ProjectOut:
    project = Project(**body.model_dump(), created_by=user.id)
    db.add(project)
    db.flush()
    owner = ProjectMember(project_id=project.id, user_id=user.id, role="owner")
    db.add(owner)
    db.flush()
    audit.record(db, project.id, "project.created", "project", project.id, user.id)
    audit.record(db, project.id, "member.joined", "member", owner.id, user.id, role="owner")
    db.commit()
    return project_out(db, project, owner)


@router.get("/projects/{project_id}", response_model=ProjectOut)
def get_project(project_id: int, db: DB, member: Member) -> ProjectOut:
    return project_out(db, member.project, member)


@router.patch("/projects/{project_id}", response_model=ProjectOut)
def update_project(project_id: int, body: ProjectPatch, db: DB, owner: Owner) -> ProjectOut:
    project = owner.project
    changes = body.model_dump(exclude_unset=True)
    for key, value in changes.items():
        setattr(project, key, value)
    audit.record(
        db, project.id, "project.updated", "project", project.id, owner.user_id,
        fields=sorted(changes),
    )
    db.commit()
    return project_out(db, project, owner)


@router.delete("/projects/{project_id}", status_code=status.HTTP_204_NO_CONTENT)
def delete_project(project_id: int, db: DB, owner: Owner) -> None:
    db.delete(owner.project)
    db.commit()


@router.patch("/projects/{project_id}/members/me", response_model=MemberOut)
def update_my_membership(project_id: int, body: MemberPatch, db: DB, member: Member) -> MemberOut:
    login = (body.github_login or "").strip().lstrip("@") or None
    if login:
        clash = db.scalar(
            select(ProjectMember).where(
                ProjectMember.project_id == project_id,
                ProjectMember.id != member.id,
                ProjectMember.active.is_(True),
                ProjectMember.github_login.ilike(login),
            )
        )
        if clash:
            raise HTTPException(
                status.HTTP_409_CONFLICT, "Another member has already claimed that GitHub account."
            )
    member.github_login = login
    audit.record(
        db, project_id, "member.github_login_set", "member", member.id, member.user_id,
        github_login=login,
    )
    db.flush()
    remap_project_actors(db, project_id)
    db.commit()
    return member_out(member)


@router.delete("/projects/{project_id}/members/{member_id}", status_code=status.HTTP_204_NO_CONTENT)
def remove_member(project_id: int, member_id: int, db: DB, owner: Owner) -> None:
    target = db.get(ProjectMember, member_id)
    if target is None or target.project_id != project_id or not target.active:
        raise HTTPException(status.HTTP_404_NOT_FOUND, "Member not found.")
    if target.id == owner.id:
        raise HTTPException(status.HTTP_400_BAD_REQUEST, "The owner cannot remove themselves.")
    target.active = False
    audit.record(
        db, project_id, "member.removed", "member", target.id, owner.user_id, name=target.user.name
    )
    db.commit()


@router.get("/projects/{project_id}/audit", response_model=list[AuditOut])
def membership_audit(project_id: int, db: DB, member: Member) -> list[AuditOut]:
    rows = db.execute(
        select(AuditLog, User.name)
        .outerjoin(User, User.id == AuditLog.actor_user_id)
        .where(
            AuditLog.project_id == project_id,
            AuditLog.target_type.in_(("project", "member", "invitation", "integration")),
        )
        .order_by(AuditLog.created_at.desc(), AuditLog.id.desc())
        .limit(200)
    ).all()
    return [
        AuditOut(
            id=a.id, action=a.action, target_type=a.target_type, target_id=a.target_id,
            actor=name, detail=a.detail, created_at=a.created_at,
        )
        for a, name in rows
    ]


# Invitations

def _invite_url(token: str) -> str:
    return f"{get_settings().frontend_origin}/join/{token}"


@router.post(
    "/projects/{project_id}/invitations", response_model=InviteOut, status_code=status.HTTP_201_CREATED
)
def create_invitation(project_id: int, body: InviteIn, db: DB, owner: Owner) -> InviteOut:
    invite = Invitation(
        project_id=project_id,
        token=new_token(),
        email=body.email.lower() if body.email else None,
        created_by=owner.user_id,
        expires_at=utcnow() + timedelta(days=get_settings().invite_days),
    )
    db.add(invite)
    db.flush()
    audit.record(
        db, project_id, "invitation.created", "invitation", invite.id, owner.user_id,
        email=invite.email,
    )
    db.commit()
    return InviteOut(
        token=invite.token, url=_invite_url(invite.token), email=invite.email,
        expires_at=invite.expires_at,
    )


def _valid_invite(db: DB, token: str) -> Invitation:
    invite = db.scalar(select(Invitation).where(Invitation.token == token))
    if invite is None or invite.revoked or invite.expires_at < utcnow():
        raise HTTPException(status.HTTP_404_NOT_FOUND, "This invitation is no longer valid.")
    return invite


@router.get("/invitations/{token}", response_model=InvitePreview)
def preview_invitation(token: str, db: DB, user: CurrentUser) -> InvitePreview:
    invite = _valid_invite(db, token)
    project = db.get(Project, invite.project_id)
    inviter = db.get(User, invite.created_by)
    existing = db.scalar(
        select(ProjectMember).where(
            ProjectMember.project_id == project.id,
            ProjectMember.user_id == user.id,
            ProjectMember.active.is_(True),
        )
    )
    return InvitePreview(
        project_name=project.name, course=project.course, invited_by=inviter.name,
        expires_at=invite.expires_at, already_member=existing is not None,
    )


@router.post("/invitations/{token}/accept", response_model=ProjectOut)
def accept_invitation(token: str, db: DB, user: CurrentUser) -> ProjectOut:
    invite = _valid_invite(db, token)
    if invite.email and invite.email != user.email.lower():
        raise HTTPException(
            status.HTTP_403_FORBIDDEN, "This invitation was sent to a different email address."
        )
    member = db.scalar(
        select(ProjectMember).where(
            ProjectMember.project_id == invite.project_id, ProjectMember.user_id == user.id
        )
    )
    if member is None:
        member = ProjectMember(project_id=invite.project_id, user_id=user.id, role="member")
        db.add(member)
        db.flush()
        audit.record(db, invite.project_id, "member.joined", "member", member.id, user.id)
    elif not member.active:
        member.active = True
        audit.record(db, invite.project_id, "member.rejoined", "member", member.id, user.id)
    if invite.email:
        invite.revoked = True
    db.commit()
    return project_out(db, member.project, member)

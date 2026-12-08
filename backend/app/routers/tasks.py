from fastapi import APIRouter, HTTPException, status
from sqlalchemy import func, select

from app import audit
from app.deps import DB, Member
from app.matching import suggest_for_task
from app.models import Task
from app.schemas import TaskIn, TaskOut, TaskPatch

router = APIRouter(prefix="/api/projects/{project_id}/tasks", tags=["tasks"])


def get_task(db: DB, project_id: int, task_id: int) -> Task:
    task = db.get(Task, task_id)
    if task is None or task.project_id != project_id:
        raise HTTPException(status.HTTP_404_NOT_FOUND, "Task label not found.")
    return task


def _ensure_unique(db: DB, project_id: int, name: str, exclude_id: int | None = None) -> None:
    query = select(Task).where(Task.project_id == project_id, func.lower(Task.name) == name.lower())
    if exclude_id:
        query = query.where(Task.id != exclude_id)
    if db.scalar(query):
        raise HTTPException(status.HTTP_409_CONFLICT, "A task label with that name already exists.")


@router.get("", response_model=list[TaskOut])
def list_tasks(project_id: int, db: DB, member: Member) -> list[Task]:
    return list(
        db.scalars(
            select(Task).where(Task.project_id == project_id).order_by(Task.group, Task.name)
        )
    )


@router.post("", response_model=TaskOut, status_code=status.HTTP_201_CREATED)
def create_task(project_id: int, body: TaskIn, db: DB, member: Member) -> Task:
    name = body.name.strip()
    _ensure_unique(db, project_id, name)
    task = Task(project_id=project_id, name=name, group=body.group or None, expects=body.expects)
    db.add(task)
    db.flush()
    audit.record(db, project_id, "task.created", "task", task.id, member.user_id, name=name)
    suggest_for_task(db, task)
    db.commit()
    return task


@router.patch("/{task_id}", response_model=TaskOut)
def update_task(project_id: int, task_id: int, body: TaskPatch, db: DB, member: Member) -> Task:
    task = get_task(db, project_id, task_id)
    changes = body.model_dump(exclude_unset=True)
    if "name" in changes:
        changes["name"] = changes["name"].strip()
        _ensure_unique(db, project_id, changes["name"], task.id)
    for key, value in changes.items():
        setattr(task, key, value)
    audit.record(db, project_id, "task.updated", "task", task.id, member.user_id, **changes)
    db.commit()
    return task


@router.delete("/{task_id}", status_code=status.HTTP_204_NO_CONTENT)
def delete_task(project_id: int, task_id: int, db: DB, member: Member) -> None:
    task = get_task(db, project_id, task_id)
    audit.record(db, project_id, "task.deleted", "task", task.id, member.user_id, name=task.name)
    db.delete(task)
    db.commit()

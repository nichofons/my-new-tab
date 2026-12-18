"""Task API. Every route is locked while privacy mode is on (423), so nothing can read tasks on stream."""

from __future__ import annotations

import datetime as dt
from typing import Optional
from zoneinfo import ZoneInfo

from fastapi import APIRouter, Depends, HTTPException, Request, Response
from pydantic import BaseModel, Field

from .events import EventBus
from .privacy import PrivacyState
from .quickadd import Repeat, parse
from .tasks import Priority, Task, TaskCreate, TaskStore, TaskUpdate
from .widgets.tasks import TasksData


def privacy_lock(request: Request) -> None:
    state: PrivacyState = request.app.state.privacy
    if state.active_for(request) and state.level_for("tasks", "hide") != "public":
        raise HTTPException(423, "Tasks are hidden while streaming")


router = APIRouter(prefix="/api/tasks", tags=["tasks"], dependencies=[Depends(privacy_lock)])


class QuickAdd(BaseModel):
    text: str = Field(min_length=1, max_length=500)


class ParsedTask(BaseModel):
    title: str
    due: Optional[dt.date] = None
    dueTime: Optional[dt.time] = None
    priority: Priority = 0
    repeat: Optional[Repeat] = None


class CompleteRequest(BaseModel):
    done: bool = True


class CompleteResult(BaseModel):
    task: Task
    next: Optional[Task] = None  # the next repeat, if completing created one


def store(request: Request) -> TaskStore:
    return request.app.state.tasks


def now_local(request: Request) -> dt.datetime:
    return dt.datetime.now(ZoneInfo(request.app.state.config.timezone))


def changed(request: Request) -> None:
    """Tell every open tab to refresh its task list. Carries no task data."""
    bus: EventBus = request.app.state.bus
    bus.publish("tasks", {"changed": True})


def parse_text(text: str, request: Request) -> ParsedTask:
    p = parse(text, now_local(request))
    return ParsedTask(title=p.title, due=p.due, dueTime=p.due_time, priority=p.priority, repeat=p.repeat)


@router.get("")
async def list_tasks(request: Request) -> TasksData:
    now = now_local(request)
    start = now.replace(hour=0, minute=0, second=0, microsecond=0).timestamp()
    return TasksData(tasks=store(request).list(done_since=start), today=now.date())


@router.get("/parse")
async def preview(text: str, request: Request) -> ParsedTask:
    """What quick-add would make of `text`, for showing the date and priority while you type."""
    return parse_text(text, request)


@router.post("/quick", status_code=201)
async def quick_add(body: QuickAdd, request: Request) -> Task:
    """Create a task from one line of text: "dentist fri 3pm !1"."""
    p = parse_text(body.text, request)
    task = store(request).create(TaskCreate(**p.model_dump()))
    changed(request)
    return task


@router.post("", status_code=201)
async def create(body: TaskCreate, request: Request) -> Task:
    task = store(request).create(body)
    changed(request)
    return task


@router.patch("/{task_id}")
async def update(task_id: int, body: TaskUpdate, request: Request) -> Task:
    task = store(request).update(task_id, body)
    if task is None:
        raise HTTPException(404, "No such task")
    changed(request)
    return task


@router.post("/{task_id}/complete")
async def complete(task_id: int, body: CompleteRequest, request: Request) -> CompleteResult:
    task, nxt = store(request).complete(task_id, body.done, now_local(request).date())
    if task is None:
        raise HTTPException(404, "No such task")
    changed(request)
    return CompleteResult(task=task, next=nxt)


@router.delete("/{task_id}", status_code=204)
async def delete(task_id: int, request: Request) -> Response:
    if not store(request).delete(task_id):
        raise HTTPException(404, "No such task")
    changed(request)
    return Response(status_code=204)

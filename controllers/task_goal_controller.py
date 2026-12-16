from __future__ import annotations

import uuid
from datetime import date
from typing import Optional

from controllers.base_controller import BaseController
from interfaces import ProductivityRepository
from models import Goal, NotFoundError, Session, Task, TaskPriority, TaskStatus


class TaskGoalController(BaseController):
    def __init__(self, productivity_repo: ProductivityRepository) -> None:
        self._repo = productivity_repo

    def _owned_task(self, session: Optional[Session], task_id: str) -> Task:
        active = self.require_active_session(session)
        task = self._repo.get_task(task_id)
        if task is None:
            raise NotFoundError("Record not found.")
        self.require_owner(active, task.owner_id)
        return task

    def list_tasks(self, session: Optional[Session]) -> list[Task]:
        active = self.require_active_session(session)
        return self._repo.list_tasks_by_owner(active.user_id)

    def add_task(
        self,
        session: Optional[Session],
        title: str,
        due_date: date,
        priority: TaskPriority | str,
    ) -> Task:
        active = self.require_active_session(session)
        task = Task(uuid.uuid4().hex, active.user_id, title, due_date, priority)
        self._repo.save_task(task)
        return task

    def edit_task(
        self,
        session: Optional[Session],
        task_id: str,
        title: str,
        due_date: date,
        priority: TaskPriority | str,
    ) -> Task:
        task = self._owned_task(session, task_id)
        task.edit_details(title, due_date, priority)
        self._repo.save_task(task)
        return task

    def update_task_status(
        self,
        session: Optional[Session],
        task_id: str,
        new_status: TaskStatus | str,
    ) -> Task:
        task = self._owned_task(session, task_id)
        task.update_status(new_status)
        self._repo.save_task(task)
        return task

    def delete_task(self, session: Optional[Session], task_id: str) -> None:
        task = self._owned_task(session, task_id)
        self._repo.delete_task(task.task_id)

    def _owned_goal(self, session: Optional[Session], goal_id: str) -> Goal:
        active = self.require_active_session(session)
        goal = self._repo.get_goal(goal_id)
        if goal is None:
            raise NotFoundError("Record not found.")
        self.require_owner(active, goal.owner_id)
        return goal

    def list_goals(self, session: Optional[Session]) -> list[Goal]:
        active = self.require_active_session(session)
        return self._repo.list_goals_by_owner(active.user_id)

    def add_goal(
        self,
        session: Optional[Session],
        title: str,
        target_date: Optional[date] = None,
    ) -> Goal:
        active = self.require_active_session(session)
        goal = Goal(uuid.uuid4().hex, active.user_id, title, target_date)
        self._repo.save_goal(goal)
        return goal

    def edit_goal(
        self,
        session: Optional[Session],
        goal_id: str,
        title: str,
        target_date: Optional[date] = None,
    ) -> Goal:
        goal = self._owned_goal(session, goal_id)
        goal.edit_details(title, target_date)
        self._repo.save_goal(goal)
        return goal

    def update_goal_progress(
        self,
        session: Optional[Session],
        goal_id: str,
        progress: int,
    ) -> Goal:
        goal = self._owned_goal(session, goal_id)
        goal.update_progress(progress)
        self._repo.save_goal(goal)
        return goal

    def delete_goal(self, session: Optional[Session], goal_id: str) -> None:
        goal = self._owned_goal(session, goal_id)
        self._repo.delete_goal(goal.goal_id)

from __future__ import annotations

import uuid
from datetime import datetime
from typing import Optional

from controllers.base_controller import BaseController
from interfaces import ScheduleRepository
from models.exceptions import ConflictError, NotFoundError
from models.person import Session
from models.schedule import Appointment


class AppointmentController(BaseController):
    def __init__(self, schedule_repo: ScheduleRepository) -> None:
        self._schedule_repo = schedule_repo

    def list_appointments(self, session: Optional[Session]) -> list[Appointment]:
        active = self.require_active_session(session)
        return sorted(self._schedule_repo.list_appointments_by_owner(active.user_id), key=lambda item: item.start_time)

    def get_appointment(self, session: Optional[Session], item_id: str) -> Appointment:
        active = self.require_active_session(session)
        appointment = self._schedule_repo.get_appointment(item_id)
        if appointment is None:
            raise NotFoundError("Record not found.")
        self.require_owner(active, appointment.owner_id)
        return appointment

    def _find_conflicts(self, candidate: Appointment, exclude_item_id: Optional[str] = None) -> list[Appointment]:
        existing = self._schedule_repo.list_appointments_by_owner(candidate.owner_id)
        return sorted(
            [item for item in existing if item.item_id != exclude_item_id and candidate.overlaps_with(item)],
            key=lambda item: item.start_time,
        )

    def add_appointment(
        self,
        session: Optional[Session],
        title: str,
        start_time: datetime,
        end_time: datetime,
        confirm_conflict: bool = False,
    ) -> Appointment:
        active = self.require_active_session(session)
        appointment = Appointment(uuid.uuid4().hex, active.user_id, title, start_time, end_time)
        conflicts = self._find_conflicts(appointment)
        if conflicts and not confirm_conflict:
            raise ConflictError(conflicts)
        self._schedule_repo.save_appointment(appointment)
        return appointment

    def edit_appointment(
        self,
        session: Optional[Session],
        item_id: str,
        title: str,
        start_time: datetime,
        end_time: datetime,
        confirm_conflict: bool = False,
    ) -> Appointment:
        appointment = self.get_appointment(session, item_id)
        candidate = Appointment(appointment.item_id, appointment.owner_id, title, start_time, end_time)
        if candidate.start_time != appointment.start_time or candidate.end_time != appointment.end_time:
            conflicts = self._find_conflicts(candidate, exclude_item_id=appointment.item_id)
            if conflicts and not confirm_conflict:
                raise ConflictError(conflicts)
        appointment.edit_details(title=title, start_time=start_time, end_time=end_time)
        self._schedule_repo.save_appointment(appointment)
        return appointment

    def delete_appointment(self, session: Optional[Session], item_id: str) -> None:
        self._schedule_repo.delete_appointment(self.get_appointment(session, item_id).item_id)

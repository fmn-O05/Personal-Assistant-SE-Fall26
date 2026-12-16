from __future__ import annotations

import uuid
from datetime import datetime
from typing import Optional

from controllers.base_controller import BaseController
from interfaces import ScheduleRepository
from models.exceptions import AuthorizationError, ConflictError, ValidationError
from models.person import Session
from models.schedule import Appointment


class AppointmentController(BaseController):
    """Handles FR05-FR06: Appointment CRUD and overlap detection."""

    def __init__(self, schedule_repo: ScheduleRepository) -> None:
        self._schedule_repo = schedule_repo

    def list_appointments(self, session: Optional[Session]) -> list[Appointment]:
        active_session = self.require_active_session(session)
        items = self._schedule_repo.list_appointments_by_owner(active_session.user_id)
        return sorted(items, key=lambda item: item.start_time)

    def get_appointment(self, session: Optional[Session], item_id: str) -> Appointment:
        active_session = self.require_active_session(session)
        appointment = self._schedule_repo.get_appointment(item_id)
        if appointment is None:
            raise AuthorizationError("Appointment not found.")
        self.require_owner(active_session, appointment.owner_id)
        return appointment

    def find_conflicts(
        self,
        candidate: Appointment,
        exclude_item_id: Optional[str] = None,
    ) -> list[Appointment]:
        existing = self._schedule_repo.list_appointments_by_owner(candidate.owner_id)
        conflicts = [
            item
            for item in existing
            if item.item_id != exclude_item_id and candidate.overlaps_with(item)
        ]
        return sorted(conflicts, key=lambda item: item.start_time)

    def create_appointment(
        self,
        session: Optional[Session],
        title: str,
        start_time: datetime,
        end_time: datetime,
        confirm_conflict: bool = False,
    ) -> Appointment:
        active_session = self.require_active_session(session)
        appointment = Appointment(
            item_id=uuid.uuid4().hex,
            owner_id=active_session.user_id,
            title=title,
            start_time=start_time,
            end_time=end_time,
        )
        conflicts = self.find_conflicts(appointment)
        if conflicts and not confirm_conflict:
            raise ConflictError(conflicts)

        self._schedule_repo.save_appointment(appointment)
        return appointment

    def update_appointment(
        self,
        session: Optional[Session],
        item_id: str,
        title: str,
        start_time: datetime,
        end_time: datetime,
        confirm_conflict: bool = False,
    ) -> Appointment:
        appointment = self.get_appointment(session, item_id)
        candidate = Appointment(
            item_id=appointment.item_id,
            owner_id=appointment.owner_id,
            title=title,
            start_time=start_time,
            end_time=end_time,
        )
        time_changed = (
            candidate.start_time != appointment.start_time
            or candidate.end_time != appointment.end_time
        )
        if time_changed:
            conflicts = self.find_conflicts(candidate, exclude_item_id=appointment.item_id)
            if conflicts and not confirm_conflict:
                raise ConflictError(conflicts)

        appointment.edit_details(title=title, start_time=start_time, end_time=end_time)
        self._schedule_repo.save_appointment(appointment)
        return appointment

    def delete_appointment(self, session: Optional[Session], item_id: str) -> None:
        appointment = self.get_appointment(session, item_id)
        self._schedule_repo.delete_appointment(appointment.item_id)

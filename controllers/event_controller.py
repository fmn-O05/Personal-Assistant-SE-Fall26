from __future__ import annotations

import uuid
from datetime import datetime
from typing import Optional

from controllers.base_controller import BaseController
from interfaces import Clock, ScheduleRepository
from models.enums import ReminderOption
from models.exceptions import NotFoundError, ValidationError
from models.person import Session
from models.schedule import Event


def _validate_reminder_option(option: ReminderOption | str, errors: dict[str, str]) -> None:
    if isinstance(option, ReminderOption):
        return
    if isinstance(option, str):
        try:
            ReminderOption(option.strip())
            return
        except ValueError:
            pass
    allowed = ", ".join(item.value for item in ReminderOption)
    errors["option"] = f"Reminder option must be one of: {allowed}."


class EventController(BaseController):
    """Handles FR10-FR11: Event CRUD, optional reminders, and due reminder delivery."""

    def __init__(self, schedule_repo: ScheduleRepository, clock: Clock) -> None:
        self._schedule_repo = schedule_repo
        self._clock = clock

    def list_events(self, session: Optional[Session]) -> list[Event]:
        active_session = self.require_active_session(session)
        events = self._schedule_repo.list_events_by_owner(active_session.user_id)
        return sorted(events, key=lambda item: item.start_time)

    def get_event(self, session: Optional[Session], item_id: str) -> Event:
        active_session = self.require_active_session(session)
        event = self._schedule_repo.get_event(item_id)
        if event is None:
            raise NotFoundError("Record not found.")
        self.require_owner(active_session, event.owner_id)
        return event

    def add_event(
        self,
        session: Optional[Session],
        title: str,
        start_time: datetime,
        end_time: Optional[datetime] = None,
        reminder_option: ReminderOption | str = ReminderOption.NONE,
    ) -> tuple[Event, Optional[Event]]:
        active_session = self.require_active_session(session)
        errors: dict[str, str] = {}
        event: Optional[Event] = None
        try:
            event = Event(
                item_id=uuid.uuid4().hex,
                owner_id=active_session.user_id,
                title=title,
                start_time=start_time,
                end_time=end_time,
            )
        except ValidationError as exc:
            errors.update(exc.field_errors)

        _validate_reminder_option(reminder_option, errors)
        if errors or event is None:
            raise ValidationError(errors)

        event.set_reminder(reminder_option)
        self._schedule_repo.save_event(event)

        if self._deliver_if_due(event):
            return event, event
        return event, None

    def edit_event(
        self,
        session: Optional[Session],
        item_id: str,
        title: str,
        start_time: datetime,
        end_time: Optional[datetime] = None,
        reminder_option: Optional[ReminderOption | str] = None,
    ) -> tuple[Event, Optional[Event]]:
        event = self.get_event(session, item_id)
        # Validate edits and reminder option together so failures stay atomic.
        errors: dict[str, str] = {}
        try:
            Event(
                item_id=event.item_id,
                owner_id=event.owner_id,
                title=title,
                start_time=start_time,
                end_time=end_time,
            )
        except ValidationError as exc:
            errors.update(exc.field_errors)

        if reminder_option is not None:
            _validate_reminder_option(reminder_option, errors)
        if errors:
            raise ValidationError(errors)

        event.edit_details(title=title, start_time=start_time, end_time=end_time)
        if reminder_option is not None:
            event.set_reminder(reminder_option)

        self._schedule_repo.save_event(event)
        if self._deliver_if_due(event):
            return event, event
        return event, None

    def delete_event(self, session: Optional[Session], item_id: str) -> None:
        event = self.get_event(session, item_id)
        self._schedule_repo.delete_event(event.item_id)

    def check_due_reminders(self, session: Optional[Session]) -> list[Event]:
        """Return events with newly due reminders and persist delivered=True."""
        active_session = self.require_active_session(session)
        now = self._clock.now()
        events = self._schedule_repo.list_events_by_owner(active_session.user_id)
        due_events: list[Event] = []

        for event in sorted(events, key=lambda item: item.start_time):
            reminder = event.reminder
            if reminder is not None and reminder.is_due(now):
                reminder.mark_delivered()
                self._schedule_repo.save_reminder(reminder)
                due_events.append(event)

        return due_events

    def _deliver_if_due(self, event: Event) -> bool:
        reminder = event.reminder
        if reminder is not None and reminder.is_due(self._clock.now()):
            reminder.mark_delivered()
            self._schedule_repo.save_reminder(reminder)
            return True
        return False

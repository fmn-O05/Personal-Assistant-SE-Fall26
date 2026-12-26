from __future__ import annotations

import uuid
from datetime import datetime
from typing import Optional

from controllers.base_controller import BaseController
from interfaces import Clock, ScheduleRepository
from models.enums import ReminderOption
from models.exceptions import NotFoundError, ValidationError
from models.person import Session, parse_enum, require_text
from models.schedule import Event, _check_time_range


class EventController(BaseController):
    def __init__(self, schedule_repo: ScheduleRepository, clock: Clock) -> None:
        self._schedule_repo = schedule_repo
        self._clock = clock

    def list_events(self, session: Optional[Session]) -> list[Event]:
        active = self.require_active_session(session)
        return sorted(self._schedule_repo.list_events_by_owner(active.user_id), key=lambda item: item.start_time)

    def get_event(self, session: Optional[Session], item_id: str) -> Event:
        active = self.require_active_session(session)
        event = self._schedule_repo.get_event(item_id)
        if event is None:
            raise NotFoundError("Record not found.")
        self.require_owner(active, event.owner_id)
        return event

    def add_event(
        self,
        session: Optional[Session],
        title: str,
        start_time: datetime,
        end_time: Optional[datetime] = None,
        reminder_option: ReminderOption | str = ReminderOption.NONE,
    ) -> tuple[Event, Optional[Event]]:
        active = self.require_active_session(session)
        errors: dict[str, str] = {}
        event: Optional[Event] = None
        try:
            event = Event(uuid.uuid4().hex, active.user_id, title, start_time, end_time)
        except ValidationError as exc:
            errors.update(exc.field_errors)
        parsed_option = parse_enum(reminder_option, ReminderOption, "option", "Reminder option", errors)
        if errors or event is None or parsed_option is None:
            raise ValidationError(errors)
        event.set_reminder(parsed_option)
        self._schedule_repo.save_event(event)
        return event, (event if self._deliver_if_due(event) else None)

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
        errors: dict[str, str] = {}
        require_text(title, "title", "Title", errors)
        _check_time_range(start_time, end_time, errors, end_required=False)
        parsed_option = (
            parse_enum(reminder_option, ReminderOption, "option", "Reminder option", errors)
            if reminder_option is not None
            else None
        )
        if errors:
            raise ValidationError(errors)
        event.edit_details(title=title, start_time=start_time, end_time=end_time)
        if parsed_option is not None:
            event.set_reminder(parsed_option)
        self._schedule_repo.save_event(event)
        return event, (event if self._deliver_if_due(event) else None)

    def delete_event(self, session: Optional[Session], item_id: str) -> None:
        self._schedule_repo.delete_event(self.get_event(session, item_id).item_id)

    def check_due_reminders(self, session: Optional[Session]) -> list[Event]:
        active = self.require_active_session(session)
        now = self._clock.now()
        due_events: list[Event] = []
        for event in sorted(self._schedule_repo.list_events_by_owner(active.user_id), key=lambda item: item.start_time):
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

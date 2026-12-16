from __future__ import annotations

import uuid
from datetime import datetime
from typing import Optional

from controllers.base_controller import BaseController
from interfaces import Clock, ScheduleRepository
from models.enums import ReminderOption
from models.exceptions import AuthorizationError
from models.person import Session
from models.schedule import Event, Reminder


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
            raise AuthorizationError("Event not found.")
        self.require_owner(active_session, event.owner_id)
        return event

    def create_event(
        self,
        session: Optional[Session],
        title: str,
        start_time: datetime,
        end_time: Optional[datetime] = None,
        reminder_option: ReminderOption | str = ReminderOption.NONE,
    ) -> tuple[Event, Optional[Reminder]]:
        active_session = self.require_active_session(session)
        event = Event(
            item_id=uuid.uuid4().hex,
            owner_id=active_session.user_id,
            title=title,
            start_time=start_time,
            end_time=end_time,
        )
        event.set_reminder(reminder_option)
        self._schedule_repo.save_event(event)

        due_reminder = self._deliver_if_due(event)
        return event, due_reminder

    def update_event(
        self,
        session: Optional[Session],
        item_id: str,
        title: str,
        start_time: datetime,
        end_time: Optional[datetime] = None,
        reminder_option: Optional[ReminderOption | str] = None,
    ) -> tuple[Event, Optional[Reminder]]:
        event = self.get_event(session, item_id)
        event.edit_details(title=title, start_time=start_time, end_time=end_time)
        if reminder_option is not None:
            event.set_reminder(reminder_option)

        self._schedule_repo.save_event(event)
        due_reminder = self._deliver_if_due(event)
        return event, due_reminder

    def delete_event(self, session: Optional[Session], item_id: str) -> None:
        event = self.get_event(session, item_id)
        self._schedule_repo.delete_event(event.item_id)

    def poll_due_reminders(self, session: Optional[Session]) -> list[tuple[Event, Reminder]]:
        """Return all newly due reminders for the active user and persist delivered=True."""
        active_session = self.require_active_session(session)
        now = self._clock.now()
        events = self._schedule_repo.list_events_by_owner(active_session.user_id)
        due_items: list[tuple[Event, Reminder]] = []

        for event in sorted(events, key=lambda item: item.start_time):
            reminder = event.reminder
            if reminder is not None and reminder.is_due(now):
                reminder.mark_delivered()
                self._schedule_repo.save_reminder(reminder)
                due_items.append((event, reminder))

        return due_items

    def _deliver_if_due(self, event: Event) -> Optional[Reminder]:
        reminder = event.reminder
        if reminder is not None and reminder.is_due(self._clock.now()):
            reminder.mark_delivered()
            self._schedule_repo.save_reminder(reminder)
            return reminder
        return None

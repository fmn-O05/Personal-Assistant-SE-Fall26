from __future__ import annotations

import uuid
from abc import ABC, abstractmethod
from datetime import datetime, timedelta
from typing import Optional

from models.enums import ReminderOption
from models.exceptions import ValidationError
from models.person import parse_enum, require_text

_REMINDER_OFFSETS = {
    ReminderOption.ONE_HOUR: timedelta(hours=1),
    ReminderOption.TWENTY_FOUR_HOURS: timedelta(hours=24),
}


def _is_local_datetime(value: object) -> bool:
    return isinstance(value, datetime) and value.tzinfo is None


def _compute_scheduled_time(event_start: datetime, option: ReminderOption) -> datetime:
    try:
        return event_start - _REMINDER_OFFSETS[option]
    except OverflowError:
        raise ValidationError(
            {"start_time": "Event start time is out of valid range for a reminder."}
        ) from None


def _check_time_range(start_time, end_time, errors: dict[str, str], end_required: bool) -> None:
    start_ok = _is_local_datetime(start_time)
    if not start_ok:
        errors["start_time"] = "Enter a valid local start time."
    if end_time is None:
        if end_required:
            errors["end_time"] = "Enter a valid local end time."
        return
    if not _is_local_datetime(end_time):
        errors["end_time"] = "Enter a valid local end time."
    elif start_ok and end_time <= start_time:
        errors["end_time"] = "End time must be after start time."


class ScheduleItem(ABC):
    def __init__(
        self,
        item_id: str,
        owner_id: str,
        title: str,
        start_time: datetime,
    ) -> None:
        errors: dict[str, str] = {}
        cleaned_id = require_text(item_id, "item_id", "Item ID", errors)
        cleaned_owner = require_text(owner_id, "owner_id", "Owner ID", errors)
        cleaned_title = require_text(title, "title", "Title", errors)
        if not _is_local_datetime(start_time):
            errors["start_time"] = "Enter a valid local start time."
        if errors:
            raise ValidationError(errors)
        self._item_id = cleaned_id
        self._owner_id = cleaned_owner
        self._title = cleaned_title
        self._start_time = start_time

    @property
    def item_id(self) -> str:
        return self._item_id

    @property
    def owner_id(self) -> str:
        return self._owner_id

    @property
    def title(self) -> str:
        return self._title

    @property
    def start_time(self) -> datetime:
        return self._start_time

    @abstractmethod
    def validate_time_range(self) -> bool:
        raise NotImplementedError

    def is_upcoming(self, now: datetime, window_end: datetime) -> bool:
        return now <= self._start_time < window_end


class Appointment(ScheduleItem):
    def __init__(
        self,
        item_id: str,
        owner_id: str,
        title: str,
        start_time: datetime,
        end_time: datetime,
    ) -> None:
        errors: dict[str, str] = {}
        _check_time_range(start_time, end_time, errors, end_required=True)
        try:
            super().__init__(item_id, owner_id, title, start_time)
        except ValidationError as exc:
            errors.update(exc.field_errors)
        if errors:
            raise ValidationError(errors)
        self._end_time = end_time
        if not self.validate_time_range():
            raise ValidationError({"end_time": "End time must be after start time."})

    @property
    def end_time(self) -> datetime:
        return self._end_time

    def validate_time_range(self) -> bool:
        return _is_local_datetime(self._end_time) and self._end_time > self._start_time

    def edit_details(self, title: str, start_time: datetime, end_time: datetime) -> bool:
        errors: dict[str, str] = {}
        cleaned_title = require_text(title, "title", "Title", errors)
        _check_time_range(start_time, end_time, errors, end_required=True)
        if errors:
            raise ValidationError(errors)
        old_start, old_end = self._start_time, self._end_time
        time_changed = (start_time != old_start) or (end_time != old_end)
        self._start_time = start_time
        self._end_time = end_time
        if not self.validate_time_range():
            self._start_time, self._end_time = old_start, old_end
            raise ValidationError({"end_time": "End time must be after start time."})
        self._title = cleaned_title
        return time_changed

    def overlaps_with(self, other: Appointment) -> bool:
        if self._owner_id != other._owner_id or self._item_id == other._item_id:
            return False
        return self._start_time < other._end_time and other._start_time < self._end_time


class Reminder:
    def __init__(
        self,
        reminder_id: str,
        event_id: str,
        option: ReminderOption | str,
        event_start: Optional[datetime] = None,
        scheduled_time: Optional[datetime] = None,
        delivered: bool = False,
    ) -> None:
        errors: dict[str, str] = {}
        cleaned_rid = require_text(reminder_id, "reminder_id", "Reminder ID", errors)
        cleaned_eid = require_text(event_id, "event_id", "Event ID", errors)
        parsed_option = parse_enum(option, ReminderOption, "option", "Reminder option", errors)
        if not isinstance(delivered, bool):
            errors["delivered"] = "Delivered flag must be a boolean."

        computed_schedule: Optional[datetime] = None
        if parsed_option is not None and parsed_option != ReminderOption.NONE:
            if scheduled_time is not None:
                if not _is_local_datetime(scheduled_time):
                    errors["scheduled_time"] = "Scheduled time must be a valid local datetime."
                else:
                    computed_schedule = scheduled_time
            elif _is_local_datetime(event_start):
                try:
                    computed_schedule = _compute_scheduled_time(event_start, parsed_option)
                except ValidationError as exc:
                    errors.update(exc.field_errors)
            else:
                errors["event_start"] = "Event start time is required to schedule a reminder."

        if errors or parsed_option is None:
            raise ValidationError(errors)

        self._reminder_id = cleaned_rid
        self._event_id = cleaned_eid
        self._option = parsed_option
        if parsed_option == ReminderOption.NONE:
            self._scheduled_time: Optional[datetime] = None
            self._delivered = False
        else:
            self._scheduled_time = computed_schedule
            self._delivered = delivered

    @property
    def reminder_id(self) -> str:
        return self._reminder_id

    @property
    def event_id(self) -> str:
        return self._event_id

    @property
    def option(self) -> ReminderOption:
        return self._option

    @property
    def scheduled_time(self) -> Optional[datetime]:
        return self._scheduled_time

    @property
    def delivered(self) -> bool:
        return self._delivered

    def is_due(self, now: datetime) -> bool:
        return (
            self._option != ReminderOption.NONE
            and not self._delivered
            and self._scheduled_time is not None
            and now >= self._scheduled_time
        )

    def mark_delivered(self) -> None:
        if self._option != ReminderOption.NONE:
            self._delivered = True

    def reschedule(self, event_start: datetime, option: ReminderOption | str) -> None:
        errors: dict[str, str] = {}
        parsed_option = parse_enum(option, ReminderOption, "option", "Reminder option", errors)
        if not _is_local_datetime(event_start):
            errors["event_start"] = "Event start time must be a valid local datetime."
        if errors or parsed_option is None:
            raise ValidationError(errors)

        if parsed_option == ReminderOption.NONE:
            self.cancel()
            return
        self._scheduled_time = _compute_scheduled_time(event_start, parsed_option)
        self._option = parsed_option
        self._delivered = False

    def cancel(self) -> None:
        self._option = ReminderOption.NONE
        self._scheduled_time = None
        self._delivered = False


class Event(ScheduleItem):
    def __init__(
        self,
        item_id: str,
        owner_id: str,
        title: str,
        start_time: datetime,
        end_time: Optional[datetime] = None,
        reminder: Optional[Reminder] = None,
    ) -> None:
        errors: dict[str, str] = {}
        _check_time_range(start_time, end_time, errors, end_required=False)
        if reminder is not None:
            if not isinstance(reminder, Reminder):
                errors["reminder"] = "Reminder must be a Reminder instance."
            elif isinstance(item_id, str) and item_id.strip() and reminder.event_id != item_id.strip():
                errors["reminder"] = "Reminder event_id must match the event item_id."
        try:
            super().__init__(item_id, owner_id, title, start_time)
        except ValidationError as exc:
            errors.update(exc.field_errors)
        if errors:
            raise ValidationError(errors)
        self._end_time = end_time
        if not self.validate_time_range():
            raise ValidationError({"end_time": "End time must be after start time."})
        self._reminder = None if (reminder is not None and reminder.option == ReminderOption.NONE) else reminder

    @property
    def end_time(self) -> Optional[datetime]:
        return self._end_time

    @property
    def reminder(self) -> Optional[Reminder]:
        return self._reminder

    def validate_time_range(self) -> bool:
        return self._end_time is None or (_is_local_datetime(self._end_time) and self._end_time > self._start_time)

    def edit_details(
        self,
        title: str,
        start_time: datetime,
        end_time: Optional[datetime] = None,
    ) -> bool:
        errors: dict[str, str] = {}
        cleaned_title = require_text(title, "title", "Title", errors)
        _check_time_range(start_time, end_time, errors, end_required=False)
        if errors:
            raise ValidationError(errors)
        old_start, old_end = self._start_time, self._end_time
        start_changed = start_time != old_start
        self._start_time = start_time
        self._end_time = end_time
        if not self.validate_time_range():
            self._start_time, self._end_time = old_start, old_end
            raise ValidationError({"end_time": "End time must be after start time."})
        self._title = cleaned_title
        if start_changed and self._reminder is not None and self._reminder.option != ReminderOption.NONE:
            self._reminder.reschedule(self._start_time, self._reminder.option)
        return start_changed

    def set_reminder(
        self,
        option: ReminderOption | str,
        reminder_id: Optional[str] = None,
    ) -> Optional[Reminder]:
        errors: dict[str, str] = {}
        parsed_option = parse_enum(option, ReminderOption, "option", "Reminder option", errors)
        if reminder_id is not None and not isinstance(reminder_id, str):
            errors["reminder_id"] = "Reminder ID must be text."
        if errors or parsed_option is None:
            raise ValidationError(errors)
        if parsed_option == ReminderOption.NONE:
            self.cancel_reminder()
            return None
        expected = _compute_scheduled_time(self._start_time, parsed_option)
        if (
            self._reminder is not None
            and self._reminder.option == parsed_option
            and self._reminder.scheduled_time == expected
        ):
            return self._reminder
        if self._reminder is not None:
            self._reminder.reschedule(self._start_time, parsed_option)
            return self._reminder
        rid = reminder_id.strip() if isinstance(reminder_id, str) and reminder_id.strip() else uuid.uuid4().hex
        self._reminder = Reminder(rid, self._item_id, parsed_option, event_start=self._start_time)
        return self._reminder

    def cancel_reminder(self) -> None:
        if self._reminder is not None:
            self._reminder.cancel()
        self._reminder = None

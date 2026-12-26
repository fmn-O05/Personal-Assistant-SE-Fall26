from __future__ import annotations

import uuid
from abc import ABC, abstractmethod
from datetime import datetime, timedelta
from typing import Optional

from models.enums import ReminderOption
from models.exceptions import ValidationError
from models.person import validate_non_blank

_REMINDER_OFFSETS = {
    ReminderOption.ONE_HOUR: timedelta(hours=1),
    ReminderOption.TWENTY_FOUR_HOURS: timedelta(hours=24),
}


def _parse_reminder_option(value, errors: dict[str, str]) -> Optional[ReminderOption]:
    if isinstance(value, ReminderOption):
        return value
    if isinstance(value, str):
        try:
            return ReminderOption(value.strip())
        except ValueError:
            pass
    allowed = ", ".join(item.value for item in ReminderOption)
    errors["option"] = f"Reminder option must be one of: {allowed}."
    return None


def _is_local_datetime(value: object) -> bool:
    return isinstance(value, datetime) and value.tzinfo is None


def _compute_scheduled_time(event_start: datetime, option: ReminderOption) -> datetime:
    try:
        return event_start - _REMINDER_OFFSETS[option]
    except OverflowError:
        raise ValidationError(
            {"start_time": "Event start time is out of valid range for a reminder."}
        ) from None


class ScheduleItem(ABC):
    def __init__(
        self,
        item_id: str,
        owner_id: str,
        title: str,
        start_time: datetime,
    ) -> None:
        errors: dict[str, str] = {}
        cleaned_id = ""
        cleaned_owner = ""
        cleaned_title = ""

        try:
            cleaned_id = validate_non_blank(item_id, "item_id", "Item ID")
        except ValidationError as exc:
            errors.update(exc.field_errors)
        try:
            cleaned_owner = validate_non_blank(owner_id, "owner_id", "Owner ID")
        except ValidationError as exc:
            errors.update(exc.field_errors)
        try:
            cleaned_title = validate_non_blank(title, "title", "Title")
        except ValidationError as exc:
            errors.update(exc.field_errors)
        if not _is_local_datetime(start_time):
            errors["start_time"] = "Enter a valid local start time."

        if errors:
            raise ValidationError(errors)

        self._item_id: str = cleaned_id
        self._owner_id: str = cleaned_owner
        self._title: str = cleaned_title
        self._start_time: datetime = start_time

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
        cleaned_id = ""
        cleaned_owner = ""
        cleaned_title = ""

        try:
            cleaned_id = validate_non_blank(item_id, "item_id", "Item ID")
        except ValidationError as exc:
            errors.update(exc.field_errors)
        try:
            cleaned_owner = validate_non_blank(owner_id, "owner_id", "Owner ID")
        except ValidationError as exc:
            errors.update(exc.field_errors)
        try:
            cleaned_title = validate_non_blank(title, "title", "Title")
        except ValidationError as exc:
            errors.update(exc.field_errors)

        if not _is_local_datetime(start_time):
            errors["start_time"] = "Enter a valid local start time."
        if not _is_local_datetime(end_time):
            errors["end_time"] = "Enter a valid local end time."
        elif _is_local_datetime(start_time) and end_time <= start_time:
            errors["end_time"] = "End time must be after start time."

        if errors:
            raise ValidationError(errors)

        super().__init__(cleaned_id, cleaned_owner, cleaned_title, start_time)
        self._end_time: datetime = end_time

    @property
    def end_time(self) -> datetime:
        return self._end_time

    def validate_time_range(self) -> bool:
        return self._end_time is not None and self._end_time > self._start_time

    def edit_details(self, title: str, start_time: datetime, end_time: datetime) -> bool:
        errors: dict[str, str] = {}
        cleaned_title = self._title
        try:
            cleaned_title = validate_non_blank(title, "title", "Title")
        except ValidationError as exc:
            errors.update(exc.field_errors)

        if not _is_local_datetime(start_time):
            errors["start_time"] = "Enter a valid local start time."
        if not _is_local_datetime(end_time):
            errors["end_time"] = "Enter a valid local end time."
        elif _is_local_datetime(start_time) and end_time <= start_time:
            errors["end_time"] = "End time must be after start time."

        if errors:
            raise ValidationError(errors)

        time_changed = (start_time != self._start_time) or (end_time != self._end_time)
        self._title = cleaned_title
        self._start_time = start_time
        self._end_time = end_time
        return time_changed

    def overlaps_with(self, other: Appointment) -> bool:
        """Return True when two different appointments of the same owner overlap (touching endpoints do not)."""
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
        cleaned_rid = ""
        cleaned_eid = ""

        try:
            cleaned_rid = validate_non_blank(reminder_id, "reminder_id", "Reminder ID")
        except ValidationError as exc:
            errors.update(exc.field_errors)
        try:
            cleaned_eid = validate_non_blank(event_id, "event_id", "Event ID")
        except ValidationError as exc:
            errors.update(exc.field_errors)

        parsed_option = _parse_reminder_option(option, errors)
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

        self._reminder_id: str = cleaned_rid
        self._event_id: str = cleaned_eid
        self._option: ReminderOption = parsed_option
        if parsed_option == ReminderOption.NONE:
            self._scheduled_time: Optional[datetime] = None
            self._delivered: bool = False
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
        parsed_option = _parse_reminder_option(option, errors)
        if not _is_local_datetime(event_start):
            errors["event_start"] = "Event start time must be a valid local datetime."
        if errors or parsed_option is None:
            raise ValidationError(errors)

        if parsed_option == ReminderOption.NONE:
            self._option = parsed_option
            self._scheduled_time = None
            self._delivered = False
        else:
            new_schedule = _compute_scheduled_time(event_start, parsed_option)
            self._option = parsed_option
            self._scheduled_time = new_schedule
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
        cleaned_id = ""
        cleaned_owner = ""
        cleaned_title = ""

        try:
            cleaned_id = validate_non_blank(item_id, "item_id", "Item ID")
        except ValidationError as exc:
            errors.update(exc.field_errors)
        try:
            cleaned_owner = validate_non_blank(owner_id, "owner_id", "Owner ID")
        except ValidationError as exc:
            errors.update(exc.field_errors)
        try:
            cleaned_title = validate_non_blank(title, "title", "Title")
        except ValidationError as exc:
            errors.update(exc.field_errors)

        if not _is_local_datetime(start_time):
            errors["start_time"] = "Enter a valid local start time."
        if end_time is not None:
            if not _is_local_datetime(end_time):
                errors["end_time"] = "Enter a valid local end time."
            elif _is_local_datetime(start_time) and end_time <= start_time:
                errors["end_time"] = "End time must be after start time."
        if reminder is not None:
            if not isinstance(reminder, Reminder):
                errors["reminder"] = "Reminder must be a Reminder instance."
            elif cleaned_id and reminder.event_id != cleaned_id:
                errors["reminder"] = "Reminder event_id must match the event item_id."

        if errors:
            raise ValidationError(errors)

        super().__init__(cleaned_id, cleaned_owner, cleaned_title, start_time)
        self._end_time: Optional[datetime] = end_time
        if reminder is not None and reminder.option == ReminderOption.NONE:
            self._reminder: Optional[Reminder] = None
        else:
            self._reminder = reminder

    @property
    def end_time(self) -> Optional[datetime]:
        return self._end_time

    @property
    def reminder(self) -> Optional[Reminder]:
        return self._reminder

    def validate_time_range(self) -> bool:
        return self._end_time is None or self._end_time > self._start_time

    def edit_details(
        self,
        title: str,
        start_time: datetime,
        end_time: Optional[datetime] = None,
    ) -> bool:
        errors: dict[str, str] = {}
        cleaned_title = self._title
        try:
            cleaned_title = validate_non_blank(title, "title", "Title")
        except ValidationError as exc:
            errors.update(exc.field_errors)

        if not _is_local_datetime(start_time):
            errors["start_time"] = "Enter a valid local start time."
        if end_time is not None:
            if not _is_local_datetime(end_time):
                errors["end_time"] = "Enter a valid local end time."
            elif _is_local_datetime(start_time) and end_time <= start_time:
                errors["end_time"] = "End time must be after start time."

        if errors:
            raise ValidationError(errors)

        start_changed = start_time != self._start_time
        self._title = cleaned_title
        self._start_time = start_time
        self._end_time = end_time

        if start_changed and self._reminder is not None and self._reminder.option != ReminderOption.NONE:
            self._reminder.reschedule(self._start_time, self._reminder.option)

        return start_changed

    def set_reminder(
        self,
        option: ReminderOption | str,
        reminder_id: Optional[str] = None,
    ) -> Optional[Reminder]:
        errors: dict[str, str] = {}
        parsed_option = _parse_reminder_option(option, errors)
        if reminder_id is not None and not isinstance(reminder_id, str):
            errors["reminder_id"] = "Reminder ID must be text."
        if errors or parsed_option is None:
            raise ValidationError(errors)

        if parsed_option == ReminderOption.NONE:
            self.cancel_reminder()
            return None

        expected_scheduled = _compute_scheduled_time(self._start_time, parsed_option)
        if (
            self._reminder is not None
            and self._reminder.option == parsed_option
            and self._reminder.scheduled_time == expected_scheduled
        ):
            return self._reminder

        if self._reminder is not None:
            self._reminder.reschedule(self._start_time, parsed_option)
            return self._reminder

        rid = reminder_id.strip() if isinstance(reminder_id, str) and reminder_id.strip() else uuid.uuid4().hex
        self._reminder = Reminder(
            reminder_id=rid,
            event_id=self._item_id,
            option=parsed_option,
            event_start=self._start_time,
        )
        return self._reminder

    def cancel_reminder(self) -> None:
        if self._reminder is not None:
            self._reminder.cancel()
        self._reminder = None

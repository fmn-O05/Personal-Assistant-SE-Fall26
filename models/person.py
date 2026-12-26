from __future__ import annotations

from datetime import date, datetime
from typing import TYPE_CHECKING, Optional

from models.enums import Role
from models.exceptions import ValidationError

if TYPE_CHECKING:
    from interfaces import PasswordHasher

_SPECIAL_CHARS = set("!@#$%^&*")


def is_pure_date(value) -> bool:
    return isinstance(value, date) and not isinstance(value, datetime)


def require_text(value, field: str, label: str, errors: dict[str, str]) -> str:
    if not isinstance(value, str) or not value.strip():
        errors[field] = f"{label} cannot be blank."
        return ""
    return value.strip()


def validate_non_blank(value: str, field: str, label: str) -> str:
    errors: dict[str, str] = {}
    cleaned = require_text(value, field, label, errors)
    if errors:
        raise ValidationError(errors)
    return cleaned


def parse_enum(value, enum_cls, field: str, label: str, errors: dict[str, str], optional: bool = False):
    if optional and (value is None or (isinstance(value, str) and not value.strip())):
        return None
    if isinstance(value, enum_cls):
        return value
    if isinstance(value, str):
        try:
            return enum_cls(value.strip())
        except ValueError:
            pass
    allowed = ", ".join(item.value for item in enum_cls)
    errors[field] = f"{label} must be one of: {allowed}."
    return None


def normalize_email(email: str) -> str:
    return email.strip().lower()


def validate_email(email: str) -> str:
    if not isinstance(email, str) or not email.strip():
        raise ValidationError({"email": "Email is required."})
    normalized = normalize_email(email)
    if any(ch.isspace() for ch in normalized) or normalized.count("@") != 1:
        raise ValidationError({"email": "Enter a valid email address."})
    local_part, domain_part = normalized.split("@")
    segments = domain_part.split(".")
    if not local_part or len(segments) < 2 or any(not seg for seg in segments):
        raise ValidationError({"email": "Enter a valid email address."})
    return normalized


def validate_password_strength(password: str, field: str = "password") -> None:
    if not isinstance(password, str) or len(password) < 8:
        raise ValidationError(
            {field: "Password must be at least 8 characters with A-Z, 0-9, and one of !@#$%^&*."}
        )
    if not (
        any("A" <= ch <= "Z" for ch in password)
        and any("0" <= ch <= "9" for ch in password)
        and any(ch in _SPECIAL_CHARS for ch in password)
    ):
        raise ValidationError(
            {field: "Password must include an uppercase letter (A-Z), a digit (0-9), and one of !@#$%^&*."}
        )


def _clean_optional_phone(phone: Optional[str], errors: dict[str, str]) -> Optional[str]:
    if phone is None:
        return None
    if not isinstance(phone, str):
        errors["phone"] = "Phone number must be text."
        return None
    return phone.strip() or None


class Person:
    def __init__(self, full_name: str, email: str, phone: Optional[str] = None) -> None:
        errors: dict[str, str] = {}
        cleaned_name = require_text(full_name, "full_name", "Full name", errors)
        cleaned_email = ""
        try:
            cleaned_email = validate_email(email)
        except ValidationError as exc:
            errors.update(exc.field_errors)
        cleaned_phone = _clean_optional_phone(phone, errors)
        if errors:
            raise ValidationError(errors)
        self._full_name = cleaned_name
        self._email = cleaned_email
        self._phone = cleaned_phone

    @property
    def full_name(self) -> str:
        return self._full_name

    @property
    def email(self) -> str:
        return self._email

    @property
    def phone(self) -> Optional[str]:
        return self._phone

    def update_contact(self, full_name: str, phone: Optional[str] = None) -> None:
        errors: dict[str, str] = {}
        cleaned_name = require_text(full_name, "full_name", "Full name", errors)
        cleaned_phone = _clean_optional_phone(phone, errors)
        if errors:
            raise ValidationError(errors)
        self._full_name = cleaned_name
        self._phone = cleaned_phone


class User(Person):
    def __init__(
        self,
        user_id: str,
        full_name: str,
        email: str,
        password_hash: str,
        password_salt: str,
        role: Optional[Role | str] = None,
        phone: Optional[str] = None,
    ) -> None:
        errors: dict[str, str] = {}
        cleaned_id = require_text(user_id, "user_id", "User ID", errors)
        cleaned_hash = require_text(password_hash, "password_hash", "Password hash", errors)
        cleaned_salt = require_text(password_salt, "password_salt", "Password salt", errors)
        parsed_role = parse_enum(role, Role, "role", "Role", errors, optional=True)
        try:
            super().__init__(full_name, email, phone)
        except ValidationError as exc:
            errors.update(exc.field_errors)
        if errors:
            raise ValidationError(errors)
        self._user_id = cleaned_id
        self._password_hash = cleaned_hash
        self._password_salt = cleaned_salt
        self._role = parsed_role

    @property
    def user_id(self) -> str:
        return self._user_id

    @property
    def role(self) -> Optional[Role]:
        return self._role

    def update_profile(
        self,
        full_name: str,
        role: Optional[Role | str] = None,
        phone: Optional[str] = None,
    ) -> None:
        errors: dict[str, str] = {}
        parsed_role = parse_enum(role, Role, "role", "Role", errors, optional=True)
        try:
            super().update_contact(full_name, phone)
        except ValidationError as exc:
            errors.update(exc.field_errors)
        if errors:
            raise ValidationError(errors)
        self._role = parsed_role

    def update_password(self, password_hash: str, password_salt: str) -> None:
        errors: dict[str, str] = {}
        cleaned_hash = require_text(password_hash, "password_hash", "Password hash", errors)
        cleaned_salt = require_text(password_salt, "password_salt", "Password salt", errors)
        if errors:
            raise ValidationError(errors)
        self._password_hash = cleaned_hash
        self._password_salt = cleaned_salt

    def verify_password(self, plain_password: str, hasher: PasswordHasher) -> bool:
        return isinstance(plain_password, str) and hasher.verify(
            plain_password, self._password_hash, self._password_salt
        )

    def credentials_for_storage(self) -> tuple[str, str]:
        return (self._password_hash, self._password_salt)

    def to_profile_dict(self) -> dict[str, Optional[str]]:
        return {
            "user_id": self._user_id,
            "full_name": self._full_name,
            "email": self._email,
            "phone": self._phone,
            "role": self._role.value if self._role is not None else None,
        }

    def __repr__(self) -> str:
        role_val = self._role.value if self._role is not None else None
        return (
            f"User(user_id={self._user_id!r}, full_name={self._full_name!r}, "
            f"email={self._email!r}, role={role_val!r})"
        )


class Session:
    def __init__(
        self,
        session_id: str,
        user_id: str,
        started_at: datetime,
        active: bool = True,
    ) -> None:
        errors: dict[str, str] = {}
        cleaned_sid = require_text(session_id, "session_id", "Session ID", errors)
        cleaned_uid = require_text(user_id, "user_id", "User ID", errors)
        if not isinstance(started_at, datetime):
            errors["started_at"] = "Session start time must be a valid datetime."
        if not isinstance(active, bool):
            errors["active"] = "Active flag must be a boolean."
        if errors:
            raise ValidationError(errors)
        self._session_id = cleaned_sid
        self._user_id = cleaned_uid
        self._started_at = started_at
        self._active = active

    @property
    def session_id(self) -> str:
        return self._session_id

    @property
    def user_id(self) -> str:
        return self._user_id

    @property
    def started_at(self) -> datetime:
        return self._started_at

    def is_active(self) -> bool:
        return self._active

    def authorize_owner(self, owner_id: str) -> bool:
        return self._active and isinstance(owner_id, str) and self._user_id == owner_id

    def close(self) -> None:
        self._active = False

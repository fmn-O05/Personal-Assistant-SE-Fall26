from __future__ import annotations

import uuid
from typing import Optional

from controllers.base_controller import BaseController
from interfaces import Clock, PasswordHasher, UserRepository
from models.enums import Role
from models.exceptions import AuthenticationError, NotFoundError, ValidationError
from models.person import (
    Session,
    User,
    normalize_email,
    parse_enum,
    require_text,
    validate_email,
    validate_password_strength,
)


class AuthController(BaseController):
    def __init__(
        self,
        user_repo: UserRepository,
        hasher: PasswordHasher,
        clock: Clock,
    ) -> None:
        self._user_repo = user_repo
        self._hasher = hasher
        self._clock = clock

    def register(
        self,
        full_name: str,
        email: str,
        password: str,
        role: Optional[Role | str] = None,
        phone: Optional[str] = None,
    ) -> User:
        errors: dict[str, str] = {}
        cleaned_name = require_text(full_name, "full_name", "Full name", errors)
        cleaned_email = ""
        try:
            cleaned_email = validate_email(email)
        except ValidationError as exc:
            errors.update(exc.field_errors)
        parsed_role = parse_enum(role, Role, "role", "Role", errors, optional=True)
        try:
            validate_password_strength(password, field="password")
        except ValidationError as exc:
            errors.update(exc.field_errors)
        if "email" not in errors and cleaned_email and self._user_repo.get_by_email(cleaned_email) is not None:
            errors["email"] = "An account with this email already exists."
        if errors:
            raise ValidationError(errors)

        password_hash, password_salt = self._hasher.hash_password(password)
        user = User(uuid.uuid4().hex, cleaned_name, cleaned_email, password_hash, password_salt, role=parsed_role, phone=phone)
        self._user_repo.save_user(user)
        return user

    def sign_in(self, email: str, password: str) -> tuple[Session, User]:
        if not isinstance(email, str) or not email.strip() or not isinstance(password, str) or not password:
            raise AuthenticationError("Invalid email or password.")
        user = self._user_repo.get_by_email(normalize_email(email))
        if user is None or not user.verify_password(password, self._hasher):
            raise AuthenticationError("Invalid email or password.")
        session = Session(uuid.uuid4().hex, user.user_id, self._clock.now(), active=True)
        return session, user

    def sign_out(self, session: Optional[Session]) -> None:
        if session is not None and session.is_active():
            session.close()

    def get_profile(self, session: Optional[Session]) -> User:
        active = self.require_active_session(session)
        user = self._user_repo.get_by_id(active.user_id)
        if user is None:
            raise NotFoundError("Record not found.")
        return user

    def update_profile(
        self,
        session: Optional[Session],
        full_name: str,
        role: Optional[Role | str] = None,
        phone: Optional[str] = None,
    ) -> User:
        user = self.get_profile(session)
        user.update_profile(full_name=full_name, role=role, phone=phone)
        self._user_repo.save_user(user)
        return user

    def change_password(
        self,
        session: Optional[Session],
        current_password: str,
        new_password: str,
    ) -> None:
        user = self.get_profile(session)
        errors: dict[str, str] = {}
        if not isinstance(current_password, str) or not current_password:
            errors["current_password"] = "Current password is required."
        elif not user.verify_password(current_password, self._hasher):
            errors["current_password"] = "Current password is incorrect."
        try:
            validate_password_strength(new_password, field="new_password")
        except ValidationError as exc:
            errors.update(exc.field_errors)
        if errors:
            raise ValidationError(errors)
        password_hash, password_salt = self._hasher.hash_password(new_password)
        user.update_password(password_hash, password_salt)
        self._user_repo.save_user(user)

from __future__ import annotations

import uuid
from typing import Optional

from controllers.base_controller import BaseController
from interfaces import Clock, FinanceRepository, PasswordHasher, UserRepository
from models.dashboard import DashboardSummary
from models.enums import Currency, Role
from models.exceptions import AuthenticationError, AuthorizationError, ValidationError
from models.person import (
    Session,
    User,
    normalize_email,
    validate_email,
    validate_non_blank,
    validate_password_strength,
)


class AuthController(BaseController):
    """Handles FR01-FR04: registration, sign-in/out, profile, currency, and password changes."""

    def __init__(
        self,
        user_repo: UserRepository,
        finance_repo: FinanceRepository,
        hasher: PasswordHasher,
        clock: Clock,
    ) -> None:
        self._user_repo = user_repo
        self._finance_repo = finance_repo
        self._hasher = hasher
        self._clock = clock

    def register(
        self,
        full_name: str,
        email: str,
        password: str,
        confirm_password: Optional[str] = None,
    ) -> User:
        errors: dict[str, str] = {}
        cleaned_name = ""
        cleaned_email = ""

        try:
            cleaned_name = validate_non_blank(full_name, "full_name", "Full name")
        except ValidationError as exc:
            errors.update(exc.field_errors)

        try:
            cleaned_email = validate_email(email)
        except ValidationError as exc:
            errors.update(exc.field_errors)

        try:
            validate_password_strength(password, field="password")
        except ValidationError as exc:
            errors.update(exc.field_errors)

        if confirm_password is not None and isinstance(password, str) and password != confirm_password:
            errors["confirm_password"] = "Passwords do not match."

        if cleaned_email and "email" not in errors:
            if self._user_repo.get_by_email(cleaned_email) is not None:
                errors["email"] = "An account with this email already exists."

        if errors:
            raise ValidationError(errors)

        password_hash, password_salt = self._hasher.hash_password(password)
        user = User(
            user_id=uuid.uuid4().hex,
            full_name=cleaned_name,
            email=cleaned_email,
            password_hash=password_hash,
            password_salt=password_salt,
        )
        self._user_repo.save_user(user)
        return user

    def sign_in(self, email: str, password: str) -> tuple[User, Session, DashboardSummary]:
        if not isinstance(email, str) or not email.strip() or not isinstance(password, str) or not password:
            raise AuthenticationError("Invalid email or password.")

        normalized = normalize_email(email)
        user = self._user_repo.get_by_email(normalized)
        if user is None or not user.verify_password(password, self._hasher):
            raise AuthenticationError("Invalid email or password.")

        now = self._clock.now()
        session = Session(
            session_id=uuid.uuid4().hex,
            user_id=user.user_id,
            started_at=now,
            active=True,
        )
        summary = DashboardSummary(owner_id=user.user_id, today=now.date())
        return user, session, summary

    def sign_out(self, session: Optional[Session]) -> None:
        if session is not None and session.is_active():
            session.close()

    def get_profile(self, session: Optional[Session]) -> User:
        active_session = self.require_active_session(session)
        user = self._user_repo.get_by_id(active_session.user_id)
        if user is None:
            raise AuthorizationError("User account not found.")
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

    def set_currency(self, session: Optional[Session], currency: Currency | str) -> User:
        user = self.get_profile(session)
        if self._finance_repo.has_financial_records(user.user_id):
            raise ValidationError(
                {"currency": "Currency cannot be changed once budgets or expenses exist."}
            )
        user.apply_currency(currency)
        self._user_repo.save_user(user)
        return user

    def change_password(
        self,
        session: Optional[Session],
        current_password: str,
        new_password: str,
        confirm_password: Optional[str] = None,
    ) -> User:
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

        if (
            confirm_password is not None
            and isinstance(new_password, str)
            and new_password != confirm_password
        ):
            errors["confirm_password"] = "Passwords do not match."

        if errors:
            raise ValidationError(errors)

        password_hash, password_salt = self._hasher.hash_password(new_password)
        user.update_password_credentials(password_hash, password_salt)
        self._user_repo.save_user(user)
        return user

from __future__ import annotations


class ValidationError(Exception):
    """Raised when one or more input fields fail validation."""

    def __init__(self, field_errors: dict[str, str]) -> None:
        self.field_errors: dict[str, str] = dict(field_errors)
        message = "; ".join(f"{field}: {msg}" for field, msg in self.field_errors.items())
        super().__init__(message or "Validation failed.")


class AuthenticationError(Exception):
    """Raised when sign-in credentials are invalid."""

    def __init__(self, message: str = "Invalid email or password.") -> None:
        super().__init__(message)


class AuthorizationError(Exception):
    """Raised when a user accesses a session or record they do not own."""

    def __init__(self, message: str = "Access denied.") -> None:
        super().__init__(message)


class NotFoundError(Exception):
    """Raised when a requested record does not exist."""

    def __init__(self, message: str = "Record not found.") -> None:
        super().__init__(message)


class ConflictError(Exception):
    """Raised when an appointment overlaps existing appointments."""

    def __init__(self, conflicts: list) -> None:
        self.conflicts: list = list(conflicts)
        super().__init__("Appointment conflicts with existing schedule.")

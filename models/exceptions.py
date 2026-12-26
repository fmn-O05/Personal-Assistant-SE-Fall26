class ValidationError(ValueError):
    def __init__(self, field_errors: dict[str, str]) -> None:
        self.field_errors = dict(field_errors)
        super().__init__(
            "; ".join(f"{field}: {msg}" for field, msg in self.field_errors.items())
        )


class AuthenticationError(Exception):
    pass


class AuthorizationError(Exception):
    pass


class NotFoundError(Exception):
    pass


class ConflictError(Exception):
    def __init__(self, conflicts: list) -> None:
        self.conflicts = list(conflicts)
        super().__init__("Appointment overlaps existing appointments.")

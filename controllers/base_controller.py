from __future__ import annotations

from typing import Optional

from models.exceptions import AuthorizationError
from models.person import Session


class BaseController:
    @staticmethod
    def require_active_session(session: Optional[Session]) -> Session:
        if session is None or not session.is_active():
            raise AuthorizationError("Please sign in to continue.")
        return session

    @staticmethod
    def require_owner(session: Optional[Session], owner_id: str) -> Session:
        active_session = BaseController.require_active_session(session)
        if not active_session.authorize_owner(owner_id):
            raise AuthorizationError("Access denied.")
        return active_session

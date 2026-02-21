from abc import ABC, abstractmethod
from typing import Optional
from ...features.email_password.models import User


class UserStore(ABC):
    """Abstract user store interface.

    Implementations must be synchronous and simple: create/get/update.
    """

    @abstractmethod
    def create_user(self, user: User) -> User:
        raise NotImplementedError()

    @abstractmethod
    def get_user_by_email(self, email: str) -> Optional[User]:
        raise NotImplementedError()

    @abstractmethod
    def update_user(self, user: User) -> User:
        raise NotImplementedError()

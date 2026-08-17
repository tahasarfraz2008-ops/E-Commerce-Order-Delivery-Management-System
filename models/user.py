"""
User hierarchy.

    User (abstract)
    ├── Customer (abstract, see customer.py)
    └── Admin

Demonstrates:
    - Abstraction: User defines *what* every account can do
      (get_role, describe) without saying how a Customer differs from
      an Admin.
    - Encapsulation: the internal id counter and the password are
      private (name-mangled with a leading double underscore) and can
      only be reached through controlled methods/properties.
    - Inheritance: Admin reuses everything User already implements.
"""
from abc import ABC, abstractmethod
import itertools


class User(ABC):
    """Abstract base class for anyone who can log into the system."""

    _id_counter = itertools.count(1)

    def __init__(self, name: str, email: str, password: str):
        self._id = next(User._id_counter)
        self._name = name
        self._email = email
        self.__password = password          # name-mangled -> truly private
        self._active = True

    # ---- encapsulated, read-only-from-outside state -------------------
    @property
    def id(self) -> int:
        return self._id

    @property
    def name(self) -> str:
        return self._name

    @property
    def email(self) -> str:
        return self._email

    def check_password(self, attempt: str) -> bool:
        """The password itself is never exposed, only a yes/no check."""
        return attempt == self.__password

    def deactivate(self):
        self._active = False

    @property
    def is_active(self) -> bool:
        return self._active

    # ---- abstraction: every concrete user must say what role it plays -
    @abstractmethod
    def get_role(self) -> str:
        """Return a human readable role name. Overridden per subclass."""
        raise NotImplementedError

    def describe(self) -> str:
        """Uses the polymorphic get_role() without knowing which
        concrete subclass it is talking to."""
        return f"[{self.get_role()}] {self._name} <{self._email}>"

    def __repr__(self):
        return f"<{self.__class__.__name__} id={self._id} name={self._name!r}>"


class Admin(User):
    """A staff member who manages the store (products, orders, refunds)."""

    def __init__(self, name: str, email: str, password: str, department: str = "Operations"):
        super().__init__(name, email, password)
        self._department = department

    @property
    def department(self) -> str:
        return self._department

    def get_role(self) -> str:
        return "Admin"

    def approve_refund(self, refund):
        """Admins are the ones allowed to approve a Refund object."""
        refund.approve()
        return refund

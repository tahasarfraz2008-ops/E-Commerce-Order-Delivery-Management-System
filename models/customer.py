"""
Customer hierarchy.

    User
    └── Customer (abstract)
        ├── RegularCustomer
        ├── PremiumCustomer
        └── BusinessCustomer

Demonstrates:
    - Inheritance: Customer extends User (id, name, email, password all
      reused). Each concrete customer type extends Customer further.
    - Polymorphism: calculate_discount() and gets_free_shipping() are
      called by Order/Discount code without ever branching on
      "if customer.type == 'premium'".
    - Encapsulation: wallet balance can only change through
      credit_wallet()/debit_wallet(), never by direct assignment.
"""
from abc import abstractmethod

from .user import User


class Customer(User):
    """Abstract base for every kind of shopper."""

    def __init__(self, name: str, email: str, password: str):
        super().__init__(name, email, password)
        self.__wallet_balance = 0.0     # private, protected via methods
        self._cart = None               # wired up to a ShoppingCart later
        self._order_history = []

    def get_role(self) -> str:
        return "Customer"

    # ---- wallet is fully encapsulated ---------------------------------
    @property
    def wallet_balance(self) -> float:
        return self.__wallet_balance

    def credit_wallet(self, amount: float):
        if amount <= 0:
            raise ValueError("Credit amount must be positive.")
        self.__wallet_balance += amount

    def debit_wallet(self, amount: float):
        if amount <= 0:
            raise ValueError("Debit amount must be positive.")
        if amount > self.__wallet_balance:
            raise ValueError("Insufficient wallet balance.")
        self.__wallet_balance -= amount

    def record_order(self, order):
        self._order_history.append(order)

    @property
    def order_history(self):
        return tuple(self._order_history)   # read-only view out

    # ---- the polymorphic hook every subclass must provide -------------
    @abstractmethod
    def calculate_discount(self, subtotal: float) -> float:
        """Return the DOLLAR amount of discount for this subtotal
        (not a percentage) so calling code never needs to know the rule."""
        raise NotImplementedError

    @abstractmethod
    def gets_free_shipping(self, subtotal: float) -> bool:
        raise NotImplementedError

    @abstractmethod
    def membership_tier(self) -> str:
        raise NotImplementedError


class RegularCustomer(Customer):
    """0% discount, no free shipping."""

    def calculate_discount(self, subtotal: float) -> float:
        return 0.0

    def gets_free_shipping(self, subtotal: float) -> bool:
        return False

    def membership_tier(self) -> str:
        return "Regular"


class PremiumCustomer(Customer):
    """10% discount, always free shipping."""

    DISCOUNT_RATE = 0.10

    def calculate_discount(self, subtotal: float) -> float:
        return round(subtotal * self.DISCOUNT_RATE, 2)

    def gets_free_shipping(self, subtotal: float) -> bool:
        return True

    def membership_tier(self) -> str:
        return "Premium"


class BusinessCustomer(Customer):
    """15% discount; free shipping only above a minimum order value."""

    DISCOUNT_RATE = 0.15
    FREE_SHIPPING_THRESHOLD = 200.0

    def __init__(self, name, email, password, company_name: str = ""):
        super().__init__(name, email, password)
        self._company_name = company_name

    @property
    def company_name(self) -> str:
        return self._company_name

    def calculate_discount(self, subtotal: float) -> float:
        return round(subtotal * self.DISCOUNT_RATE, 2)

    def gets_free_shipping(self, subtotal: float) -> bool:
        return subtotal >= self.FREE_SHIPPING_THRESHOLD

    def membership_tier(self) -> str:
        return "Business"

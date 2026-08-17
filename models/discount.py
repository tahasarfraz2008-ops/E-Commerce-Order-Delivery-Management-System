"""
Discount hierarchy (promotional discounts, separate from the customer's
own membership discount which lives on Customer).

    Discount (abstract)
    ├── PercentageDiscount
    ├── FixedAmountDiscount
    ├── BuyOneGetOneDiscount
    └── SeasonalDiscount

Demonstrates:
    - Polymorphism: Order.apply_discount(discount) calls
      discount.apply_discount(order) and stays correct no matter which
      concrete promotion is plugged in.
    - Encapsulation of the business rule "a discount can never make the
      order total negative" -- enforced centrally in apply_discount().
"""
from abc import ABC, abstractmethod

from .exceptions import InvalidDiscountError


class Discount(ABC):
    """Abstract base for any promotional discount that can be applied to an order."""

    def __init__(self, code: str):
        self._code = code

    @property
    def code(self) -> str:
        return self._code

    @abstractmethod
    def calculate_amount(self, order) -> float:
        """Return the dollar amount this discount removes from the order."""
        raise NotImplementedError

    def apply_discount(self, order) -> float:
        """Template method: computes the raw amount, then enforces the
        shared business rule that the order total can never go negative
        (regardless of which subclass calculated it)."""
        amount = self.calculate_amount(order)
        max_allowed = order.subtotal() + order.shipping_cost() + order.tax_amount()
        if amount < 0:
            raise InvalidDiscountError("Discount amount cannot be negative.")
        return round(min(amount, max_allowed), 2)


class PercentageDiscount(Discount):
    def __init__(self, code: str, percent: float):
        super().__init__(code)
        if not (0 <= percent <= 100):
            raise InvalidDiscountError("Percentage must be between 0 and 100.")
        self._percent = percent

    def calculate_amount(self, order) -> float:
        return round(order.subtotal() * (self._percent / 100), 2)


class FixedAmountDiscount(Discount):
    def __init__(self, code: str, amount: float):
        super().__init__(code)
        self._amount = amount

    def calculate_amount(self, order) -> float:
        return round(self._amount, 2)


class BuyOneGetOneDiscount(Discount):
    """Cheapest eligible item in the cart becomes free for every pair."""

    def calculate_amount(self, order) -> float:
        unit_prices = []
        for item in order.items:
            unit_prices.extend([item.unit_price()] * item.quantity)
        unit_prices.sort()
        free_pairs = len(unit_prices) // 2
        free_items = unit_prices[:free_pairs]
        return round(sum(free_items), 2)


class SeasonalDiscount(Discount):
    """A flat percentage tied to a named season/event, with an optional cap."""

    def __init__(self, code: str, season_name: str, percent: float, max_amount: float = None):
        super().__init__(code)
        self._season_name = season_name
        self._percent = percent
        self._max_amount = max_amount

    @property
    def season_name(self) -> str:
        return self._season_name

    def calculate_amount(self, order) -> float:
        amount = order.subtotal() * (self._percent / 100)
        if self._max_amount is not None:
            amount = min(amount, self._max_amount)
        return round(amount, 2)

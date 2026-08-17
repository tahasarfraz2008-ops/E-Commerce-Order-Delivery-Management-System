"""
DeliveryMethod hierarchy.

    DeliveryMethod (abstract)
    ├── StandardDelivery
    ├── ExpressDelivery
    └── SameDayDelivery

Demonstrates:
    - Abstraction + Polymorphism: Order asks
      self._delivery_method.calculate_shipping_cost(order) and
      .estimate_delivery_days() without knowing which concrete class
      it is holding.
"""
from abc import ABC, abstractmethod


class DeliveryMethod(ABC):
    """Abstract base for how an order physically reaches the customer."""

    @abstractmethod
    def calculate_shipping_cost(self, order) -> float:
        raise NotImplementedError

    @abstractmethod
    def estimate_delivery_days(self) -> int:
        raise NotImplementedError

    def label(self) -> str:
        return self.__class__.__name__


class StandardDelivery(DeliveryMethod):
    BASE_COST = 5.0

    def calculate_shipping_cost(self, order) -> float:
        # a little heavier orders cost a little more, but the customer's
        # own free-shipping perk (handled in Order) can zero this out.
        weight = order.total_weight_kg()
        return round(self.BASE_COST + max(0, weight - 5) * 0.5, 2)

    def estimate_delivery_days(self) -> int:
        return 5


class ExpressDelivery(DeliveryMethod):
    BASE_COST = 15.0

    def calculate_shipping_cost(self, order) -> float:
        weight = order.total_weight_kg()
        return round(self.BASE_COST + max(0, weight - 5) * 0.75, 2)

    def estimate_delivery_days(self) -> int:
        return 2


class SameDayDelivery(DeliveryMethod):
    BASE_COST = 30.0

    def calculate_shipping_cost(self, order) -> float:
        weight = order.total_weight_kg()
        return round(self.BASE_COST + max(0, weight - 5) * 1.0, 2)

    def estimate_delivery_days(self) -> int:
        return 0   # same day

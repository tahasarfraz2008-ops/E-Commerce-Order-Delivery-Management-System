"""
Product hierarchy.

    Product (abstract)
    ├── PhysicalProduct
    ├── DigitalProduct
    └── SubscriptionProduct

Demonstrates:
    - Inheritance: id, name, description and base_price live only once,
      in Product. Every subclass reuses them instead of duplicating them.
    - Abstraction: Product declares calculate_price() and
      requires_shipping() as abstract -- it describes *what* every
      product must be able to answer, not *how*.
    - Polymorphism: Order (see order.py) calls product.calculate_price()
      on any Product without an if/elif chain that checks product type.
    - Encapsulation: PhysicalProduct.stock cannot go negative; it can
      only be changed through reduce_stock()/restock().
"""
from abc import ABC, abstractmethod
import itertools

from .exceptions import InsufficientStockError


class Product(ABC):
    """Abstract base for anything that can be sold in the store."""

    _id_counter = itertools.count(1)

    def __init__(self, name: str, description: str, base_price: float, category: str = "General"):
        self._id = next(Product._id_counter)
        self._name = name
        self._description = description
        self._base_price = float(base_price)
        self._category = category

    @property
    def id(self) -> int:
        return self._id

    @property
    def name(self) -> str:
        return self._name

    @property
    def description(self) -> str:
        return self._description

    @property
    def base_price(self) -> float:
        return self._base_price

    @property
    def category(self) -> str:
        return self._category

    # ---- the abstraction every subclass must fulfil -------------------
    @abstractmethod
    def calculate_price(self, quantity: int = 1) -> float:
        """Each product type prices itself differently."""
        raise NotImplementedError

    @abstractmethod
    def requires_shipping(self) -> bool:
        raise NotImplementedError

    @abstractmethod
    def fulfil(self, quantity: int = 1) -> str:
        """What happens when this line item is actually delivered to the
        customer (ship it / unlock a download / start a subscription)."""
        raise NotImplementedError

    def short_info(self) -> str:
        return f"{self._name} (${self._base_price:.2f}) - {self.__class__.__name__}"

    def __repr__(self):
        return f"<{self.__class__.__name__} id={self._id} name={self._name!r}>"


class PhysicalProduct(Product):
    """A tangible product that has stock, weight and needs shipping."""

    def __init__(self, name, description, base_price, category="General",
                 stock: int = 0, weight_kg: float = 0.0):
        super().__init__(name, description, base_price, category)
        self.__stock = max(0, int(stock))       # private -> protected state
        self._weight_kg = weight_kg

    @property
    def stock(self) -> int:
        return self.__stock

    @property
    def weight_kg(self) -> float:
        return self._weight_kg

    def reduce_stock(self, quantity: int):
        """The ONLY way stock may go down. Guarantees it never goes negative."""
        if quantity > self.__stock:
            raise InsufficientStockError(
                f"Only {self.__stock} unit(s) of '{self._name}' left in stock."
            )
        self.__stock -= quantity

    def restock(self, quantity: int):
        if quantity < 0:
            raise ValueError("Cannot restock a negative amount.")
        self.__stock += quantity

    def calculate_price(self, quantity: int = 1) -> float:
        return self._base_price * quantity

    def requires_shipping(self) -> bool:
        return True

    def fulfil(self, quantity: int = 1) -> str:
        self.reduce_stock(quantity)
        return f"Packed {quantity}x '{self._name}' for shipping."


class DigitalProduct(Product):
    """A product delivered electronically -- no shipping, no physical stock."""

    def __init__(self, name, description, base_price, category="Digital",
                 file_size_mb: float = 0.0, download_url: str = "#"):
        super().__init__(name, description, base_price, category)
        self._file_size_mb = file_size_mb
        self._download_url = download_url

    def calculate_price(self, quantity: int = 1) -> float:
        # Digital goods are commonly sold with a small bulk discount
        # per extra licence -- different pricing rule than physical goods.
        price = self._base_price * quantity
        if quantity > 1:
            price *= 0.95
        return round(price, 2)

    def requires_shipping(self) -> bool:
        return False

    def fulfil(self, quantity: int = 1) -> str:
        return f"Generated {quantity} download link(s) for '{self._name}': {self._download_url}"


class SubscriptionProduct(Product):
    """A recurring-billing product (e.g. a streaming plan)."""

    def __init__(self, name, description, base_price, category="Subscription",
                 duration_months: int = 1, auto_renew: bool = True):
        super().__init__(name, description, base_price, category)
        self._duration_months = duration_months
        self._auto_renew = auto_renew

    @property
    def auto_renew(self) -> bool:
        return self._auto_renew

    def calculate_price(self, quantity: int = 1) -> float:
        # quantity == number of billing cycles purchased up front
        return round(self._base_price * self._duration_months * quantity, 2)

    def requires_shipping(self) -> bool:
        return False

    def fulfil(self, quantity: int = 1) -> str:
        renew = "auto-renewing" if self._auto_renew else "one-time"
        return f"Activated '{self._name}' subscription for {self._duration_months} month(s) ({renew})."

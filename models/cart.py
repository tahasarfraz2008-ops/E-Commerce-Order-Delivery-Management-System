"""
ShoppingCart.

Demonstrates:
    - Composition: a ShoppingCart is made of CartItem objects that have
      no meaning outside the cart -- if the cart is discarded, its items
      go with it.
    - Encapsulation: items can only be added/removed/changed through
      methods; the internal list is never handed out directly.
"""
from .product import Product


class CartItem:
    """A (product, quantity) pairing living inside a cart."""

    def __init__(self, product: Product, quantity: int = 1):
        if quantity <= 0:
            raise ValueError("Quantity must be positive.")
        self._product = product
        self._quantity = quantity

    @property
    def product(self) -> Product:
        return self._product

    @property
    def quantity(self) -> int:
        return self._quantity

    def set_quantity(self, quantity: int):
        if quantity <= 0:
            raise ValueError("Quantity must be positive.")
        self._quantity = quantity

    def line_total(self) -> float:
        # polymorphic call -- works the same for any Product subclass
        return self._product.calculate_price(self._quantity)

    def __repr__(self):
        return f"<CartItem {self._quantity}x {self._product.name}>"


class ShoppingCart:
    """Holds items for a customer before they become an Order."""

    def __init__(self, owner):
        self._owner = owner
        self.__items = {}   # product_id -> CartItem   (private!)

    @property
    def owner(self):
        return self._owner

    @property
    def items(self):
        """Read-only view; callers cannot mutate the real dict."""
        return tuple(self.__items.values())

    def add_item(self, product: Product, quantity: int = 1):
        if product.id in self.__items:
            existing = self.__items[product.id]
            existing.set_quantity(existing.quantity + quantity)
        else:
            self.__items[product.id] = CartItem(product, quantity)

    def remove_item(self, product_id: int):
        self.__items.pop(product_id, None)

    def update_quantity(self, product_id: int, quantity: int):
        if product_id not in self.__items:
            raise KeyError("Product not in cart.")
        if quantity <= 0:
            self.remove_item(product_id)
        else:
            self.__items[product_id].set_quantity(quantity)

    def clear(self):
        self.__items.clear()

    def subtotal(self) -> float:
        return round(sum(item.line_total() for item in self.__items.values()), 2)

    def is_empty(self) -> bool:
        return len(self.__items) == 0

    def __len__(self):
        return len(self.__items)

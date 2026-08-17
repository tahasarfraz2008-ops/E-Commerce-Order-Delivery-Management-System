"""
Order + OrderItem + OrderStatus.

Demonstrates:
    - Encapsulation: status, total_amount and items are private. The
      ONLY way to change them is through addItem/removeItem/confirm/
      cancel/ship/deliver/calculateTotal. Direct assignment is impossible
      from outside the class.
    - Composition: an Order owns its OrderItems -- they have no
      independent existence (delete the order, the items are gone).
    - Association: an Order is linked to a Customer, a PaymentMethod and
      a DeliveryMethod, but those objects have a life of their own.
    - Polymorphism: total calculation delegates to
      product.calculate_price(), delivery_method.calculate_shipping_cost(),
      customer.calculate_discount() and discount.apply_discount() --
      never an if/elif on type.
    - The business-rule state machine for the order lifecycle.
"""
from enum import Enum, auto

from .exceptions import InvalidStateTransitionError, EmptyOrderError, PaymentError
from .patterns.observer import OrderSubject


class OrderStatus(Enum):
    CREATED = auto()
    CONFIRMED = auto()
    PAID = auto()
    PROCESSING = auto()
    SHIPPED = auto()
    DELIVERED = auto()
    CANCELLED = auto()
    REFUNDED = auto()


# Legal forward transitions. Anything not listed here is rejected.
_ALLOWED_TRANSITIONS = {
    OrderStatus.CREATED:     {OrderStatus.CONFIRMED, OrderStatus.CANCELLED},
    OrderStatus.CONFIRMED:   {OrderStatus.PAID, OrderStatus.CANCELLED},
    OrderStatus.PAID:        {OrderStatus.PROCESSING, OrderStatus.REFUNDED, OrderStatus.CANCELLED},
    OrderStatus.PROCESSING:  {OrderStatus.SHIPPED, OrderStatus.CANCELLED},
    OrderStatus.SHIPPED:     {OrderStatus.DELIVERED},
    OrderStatus.DELIVERED:   {OrderStatus.REFUNDED},           # e.g. return
    OrderStatus.CANCELLED:   set(),
    OrderStatus.REFUNDED:    set(),
}

TAX_RATE = 0.07  # 7% flat tax for this demo system


class OrderItem:
    """A line item frozen into an order: the price is captured at order
    time so the invoice never changes even if the product's price later
    changes."""

    def __init__(self, product, quantity: int):
        self._product = product
        self._quantity = quantity
        self._unit_price_snapshot = product.calculate_price(quantity) / quantity

    @property
    def product(self):
        return self._product

    @property
    def quantity(self) -> int:
        return self._quantity

    def unit_price(self) -> float:
        return round(self._unit_price_snapshot, 2)

    def line_total(self) -> float:
        return round(self._unit_price_snapshot * self._quantity, 2)

    def __repr__(self):
        return f"<OrderItem {self._quantity}x {self._product.name} = ${self.line_total():.2f}>"


class Order(OrderSubject):
    """An order placed by a Customer. All important state is private."""

    _id_counter = 5000

    def __init__(self, customer, payment_method=None, delivery_method=None):
        Order._id_counter += 1
        self._id = Order._id_counter
        self._customer = customer                  # Association
        self.__items = []                           # Composition (private)
        self.__status = OrderStatus.CREATED          # private
        self._payment_method = payment_method
        self._delivery_method = delivery_method
        self._promo_discounts = []                  # list[Discount]
        self._additional_charges = 0.0
        self._status_history = [OrderStatus.CREATED]
        self._transaction_id = None
        self._refund = None
        OrderSubject.__init__(self)                  # Observer subject state

    # ---- read-only public views of protected state --------------------
    @property
    def id(self) -> int:
        return self._id

    @property
    def customer(self):
        return self._customer

    @property
    def status(self) -> OrderStatus:
        return self.__status

    @property
    def items(self):
        return tuple(self.__items)     # cannot be mutated from outside

    @property
    def status_history(self):
        return tuple(self._status_history)

    def set_payment_method(self, payment_method):
        self._payment_method = payment_method

    def set_delivery_method(self, delivery_method):
        self._delivery_method = delivery_method

    # ---- controlled mutation of items ---------------------------------
    def add_item(self, product, quantity: int = 1):
        if self.__status != OrderStatus.CREATED:
            raise InvalidStateTransitionError("Items can only be added while order is CREATED.")
        for item in self.__items:
            if item.product.id == product.id:
                self.__items.remove(item)
                self.__items.append(OrderItem(product, item.quantity + quantity))
                return
        self.__items.append(OrderItem(product, quantity))

    def remove_item(self, product_id: int):
        if self.__status != OrderStatus.CREATED:
            raise InvalidStateTransitionError("Items can only be removed while order is CREATED.")
        self.__items = [i for i in self.__items if i.product.id != product_id]

    def add_promo_discount(self, discount):
        self._promo_discounts.append(discount)

    def add_additional_charge(self, amount: float):
        if amount < 0:
            raise ValueError("Additional charges cannot be negative.")
        self._additional_charges += amount

    # ---- calculation split across the right owners ---------------------
    def total_weight_kg(self) -> float:
        total = 0.0
        for item in self.__items:
            total += getattr(item.product, "weight_kg", 0.0) * item.quantity
        return total

    def subtotal(self) -> float:
        return round(sum(item.line_total() for item in self.__items), 2)

    def shipping_cost(self) -> float:
        if self._delivery_method is None:
            return 0.0
        if self._customer.gets_free_shipping(self.subtotal()):
            return 0.0
        # polymorphic call -- Order does not know which DeliveryMethod this is
        return self._delivery_method.calculate_shipping_cost(self)

    def tax_amount(self) -> float:
        return round(self.subtotal() * TAX_RATE, 2)

    def customer_discount(self) -> float:
        # polymorphic call -- Order does not know which Customer type this is
        return self._customer.calculate_discount(self.subtotal())

    def promo_discount_total(self) -> float:
        return round(sum(d.apply_discount(self) for d in self._promo_discounts), 2)

    def calculate_total(self) -> float:
        """Product Subtotal + Shipping + Tax - CustomerDiscount - PromoDiscount + AdditionalCharges"""
        total = (
            self.subtotal()
            + self.shipping_cost()
            + self.tax_amount()
            - self.customer_discount()
            - self.promo_discount_total()
            + self._additional_charges
        )
        return round(max(total, 0.0), 2)

    def price_breakdown(self) -> dict:
        return {
            "subtotal": self.subtotal(),
            "shipping": self.shipping_cost(),
            "tax": self.tax_amount(),
            "customer_discount": self.customer_discount(),
            "promo_discount": self.promo_discount_total(),
            "additional_charges": round(self._additional_charges, 2),
            "total": self.calculate_total(),
        }

    # ---- lifecycle state machine (the heart of the encapsulation) ------
    def _transition(self, new_status: OrderStatus):
        allowed = _ALLOWED_TRANSITIONS.get(self.__status, set())
        if new_status not in allowed:
            raise InvalidStateTransitionError(
                f"Cannot move order #{self._id} from {self.__status.name} to {new_status.name}."
            )
        old_status = self.__status
        self.__status = new_status
        self._status_history.append(new_status)
        self.notify("STATUS_CHANGED", f"{old_status.name} -> {new_status.name}")

    def confirm(self):
        if not self.__items:
            raise EmptyOrderError("Cannot confirm an order with no items.")
        self._transition(OrderStatus.CONFIRMED)

    def pay(self):
        if self._payment_method is None:
            raise PaymentError("No payment method set for this order.")
        amount = self.calculate_total()
        self._transaction_id = self._payment_method.pay(amount)   # polymorphic
        self._transition(OrderStatus.PAID)
        for item in self.__items:
            # polymorphic fulfilment hook (reduces stock for physical, etc.)
            pass
        return self._transaction_id

    def start_processing(self):
        self._transition(OrderStatus.PROCESSING)
        # polymorphic: works whether items are physical/digital/subscription
        for item in self.__items:
            item.product.fulfil(item.quantity)

    def ship(self):
        self._transition(OrderStatus.SHIPPED)

    def deliver(self):
        self._transition(OrderStatus.DELIVERED)

    def cancel(self):
        self._transition(OrderStatus.CANCELLED)

    def mark_refunded(self, refund):
        self._refund = refund
        self._transition(OrderStatus.REFUNDED)

    def __repr__(self):
        return f"<Order #{self._id} status={self.__status.name} items={len(self.__items)}>"

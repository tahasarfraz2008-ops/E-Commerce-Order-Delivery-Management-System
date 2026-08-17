"""
Builder pattern.

Order has a lot of moving parts to assemble (customer, items, payment
method, delivery method, promo codes) before it's ready to confirm.
OrderBuilder lets client code (the GUI's checkout flow) assemble an
order step by step, fluently, without Order itself needing a giant
constructor with a dozen optional parameters:

    order = (OrderBuilder(customer)
             .add_item(product, 2)
             .with_delivery(ExpressDelivery())
             .with_payment(CreditCard(...))
             .with_promo(PercentageDiscount("SAVE10", 10))
             .build())
"""
# NOTE: Order is imported lazily inside __init__ (not at module level).
# Order depends on this package (models.patterns.observer) at import
# time, so importing Order eagerly here would create a circular import.


class OrderBuilder:
    def __init__(self, customer):
        from ..order import Order
        self._order = Order(customer)

    def add_item(self, product, quantity: int = 1) -> "OrderBuilder":
        self._order.add_item(product, quantity)
        return self

    def with_delivery(self, delivery_method) -> "OrderBuilder":
        self._order.set_delivery_method(delivery_method)
        return self

    def with_payment(self, payment_method) -> "OrderBuilder":
        self._order.set_payment_method(payment_method)
        return self

    def with_promo(self, discount) -> "OrderBuilder":
        self._order.add_promo_discount(discount)
        return self

    def with_additional_charge(self, amount: float) -> "OrderBuilder":
        self._order.add_additional_charge(amount)
        return self

    def build(self):
        """Return the assembled (still CREATED-state) order. Confirming
        and paying stay explicit, separate steps -- the builder's job
        ends at assembly."""
        return self._order

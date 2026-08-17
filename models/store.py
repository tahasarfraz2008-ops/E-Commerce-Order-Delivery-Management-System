"""
Store.

Demonstrates:
    - Aggregation: a Store manages Products, but a Product is a
      meaningful, independent object (it could be handed to an Order,
      logged, cataloged elsewhere, etc.) -- it is not destroyed if the
      Store object goes away, unlike OrderItems inside an Order
      (composition).
    - Singleton (see patterns/singleton.py): a running application has
      exactly one authoritative Store. Store(...) always returns the
      same instance once created; call Store.reset_instance() (test-only)
      to start fresh.
"""
from .patterns.singleton import SingletonMeta


class Store(metaclass=SingletonMeta):
    def __init__(self, name: str):
        self._name = name
        self._products = []          # aggregation, not ownership
        self._customers = []
        self._orders = []

    @property
    def name(self):
        return self._name

    @property
    def products(self):
        return tuple(self._products)

    @property
    def orders(self):
        return tuple(self._orders)

    @property
    def customers(self):
        return tuple(self._customers)

    def add_product(self, product):
        self._products.append(product)
        return product

    def remove_product(self, product_id: int):
        self._products = [p for p in self._products if p.id != product_id]

    def find_product(self, product_id: int):
        for p in self._products:
            if p.id == product_id:
                return p
        return None

    def register_customer(self, customer):
        self._customers.append(customer)
        return customer

    def register_order(self, order):
        self._orders.append(order)
        order.customer.record_order(order)
        return order

    def products_by_category(self, category: str):
        return tuple(p for p in self._products if p.category == category)

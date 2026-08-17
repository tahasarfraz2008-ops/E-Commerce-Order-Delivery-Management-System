"""
Repository pattern.

Domain classes (Product, Customer, Store...) should not know or care
HOW they get saved -- to a JSON file, a database, cloud storage, etc.
StoreRepository is the single place that knows how to turn the
in-memory object graph into plain data and back again, so that
concern never leaks into product.py / customer.py / store.py.

Scope of this demo repository: it persists the PRODUCT CATALOG and
the CUSTOMER list (the two things a shop owner would actually want to
back up and reload between sessions). Orders are exported for audit
purposes (order_history_export) but are intentionally NOT
reconstructed as live Order objects on load -- an Order is a
point-in-time transaction tied to a specific PaymentMethod instance,
so "restoring" one is a business decision (e.g. a proper event-sourced
ledger), not just a deserialization detail. Keeping that boundary
explicit is itself a design choice worth documenting.
"""
import json
from datetime import datetime

from ..product import PhysicalProduct, DigitalProduct, SubscriptionProduct
from .factory import ProductFactory, CustomerFactory


def _product_to_dict(p):
    base = {
        "name": p.name, "description": p.description,
        "base_price": p.base_price, "category": p.category,
    }
    if isinstance(p, PhysicalProduct):
        return {"kind": "physical", "stock": p.stock, "weight_kg": p.weight_kg, **base}
    if isinstance(p, DigitalProduct):
        return {"kind": "digital", **base}
    if isinstance(p, SubscriptionProduct):
        return {"kind": "subscription", "duration_months": p._duration_months,
                "auto_renew": p.auto_renew, **base}
    raise TypeError(f"Unknown product type: {type(p)}")


def _product_from_dict(d):
    d = dict(d)
    kind = d.pop("kind")
    return ProductFactory.create(kind, **d)


def _customer_to_dict(c):
    from ..customer import BusinessCustomer
    d = {
        "kind": c.membership_tier().lower(),
        "name": c.name, "email": c.email,
        "password": "********",   # never round-trip the real secret
    }
    if isinstance(c, BusinessCustomer):
        d["company_name"] = c.company_name
    return d


def _customer_from_dict(d):
    d = dict(d)
    kind = d.pop("kind")
    d["password"] = "restored-account"
    return CustomerFactory.create(kind, **d)


class StoreRepository:
    """Knows how to save/load a Store's catalog + customers to JSON."""

    def __init__(self, filepath: str):
        self._filepath = filepath

    def save(self, store) -> str:
        payload = {
            "saved_at": datetime.now().isoformat(timespec="seconds"),
            "store_name": store.name,
            "products": [_product_to_dict(p) for p in store.products],
            "customers": [_customer_to_dict(c) for c in store.customers],
            "order_history_export": [
                {"order_id": o.id, "customer": o.customer.name,
                 "status": o.status.name, "total": o.calculate_total()}
                for o in store.orders
            ],
        }
        with open(self._filepath, "w", encoding="utf-8") as f:
            json.dump(payload, f, indent=2)
        return self._filepath

    def load_into(self, store):
        """Reconstructs products & customers via the Factory pattern and
        registers them into `store`. Returns the raw order-history export
        (read-only audit data) for display purposes."""
        with open(self._filepath, "r", encoding="utf-8") as f:
            payload = json.load(f)
        for pd in payload.get("products", []):
            store.add_product(_product_from_dict(pd))
        for cd in payload.get("customers", []):
            store.register_customer(_customer_from_dict(cd))
        return payload.get("order_history_export", []), payload.get("saved_at")

"""
Invoice.

Demonstrates:
    - Association: an Invoice references an Order but is a distinct
      object with its own identity and its own responsibility
      (formatting a bill), keeping Order from turning into a "God
      class" that also knows how to print itself.
"""
from datetime import datetime
import itertools


class Invoice:
    _id_counter = itertools.count(9000)

    def __init__(self, order):
        self._id = next(Invoice._id_counter)
        self._order = order
        self._issued_at = datetime.now()
        self._breakdown = order.price_breakdown()

    @property
    def id(self):
        return self._id

    @property
    def order(self):
        return self._order

    def as_text(self) -> str:
        b = self._breakdown
        c = self._order.customer
        lines = [
            f"INVOICE #{self._id}  (Order #{self._order.id})",
            f"Date: {self._issued_at.strftime('%Y-%m-%d %H:%M')}",
            f"Bill To: {c.name} ({c.membership_tier()} customer)",
            "-" * 40,
        ]
        for item in self._order.items:
            lines.append(f"{item.quantity:>3} x {item.product.name:<20} ${item.line_total():>8.2f}")
        lines.append("-" * 40)
        lines.append(f"{'Subtotal':<25}${b['subtotal']:>8.2f}")
        lines.append(f"{'Shipping':<25}${b['shipping']:>8.2f}")
        lines.append(f"{'Tax':<25}${b['tax']:>8.2f}")
        lines.append(f"{'Customer Discount':<25}-${b['customer_discount']:>7.2f}")
        lines.append(f"{'Promo Discount':<25}-${b['promo_discount']:>7.2f}")
        lines.append(f"{'Additional Charges':<25}${b['additional_charges']:>8.2f}")
        lines.append("=" * 40)
        lines.append(f"{'TOTAL':<25}${b['total']:>8.2f}")
        return "\n".join(lines)

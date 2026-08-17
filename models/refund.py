"""
Refund.

Demonstrates:
    - Encapsulation: a Refund starts PENDING and can only move to
      APPROVED or REJECTED once, through approve()/reject() -- and the
      actual money movement is delegated back to the order's
      PaymentMethod (polymorphic .refund() call), so Refund never needs
      to know if it's refunding a card, a bank transfer or a wallet.
"""
from enum import Enum, auto
import itertools

from .exceptions import AlreadyRefundedError


class RefundStatus(Enum):
    PENDING = auto()
    APPROVED = auto()
    REJECTED = auto()


class Refund:
    _id_counter = itertools.count(7000)

    def __init__(self, order, reason: str, amount: float = None):
        self._id = next(Refund._id_counter)
        self._order = order
        self._reason = reason
        self._amount = amount if amount is not None else order.calculate_total()
        self._status = RefundStatus.PENDING
        self._transaction_id = None

    @property
    def id(self):
        return self._id

    @property
    def status(self) -> RefundStatus:
        return self._status

    @property
    def amount(self) -> float:
        return self._amount

    def approve(self):
        if self._status != RefundStatus.PENDING:
            raise AlreadyRefundedError("This refund has already been processed.")
        payment_method = self._order._payment_method  # only Refund is trusted with this
        self._transaction_id = payment_method.refund(self._amount)  # polymorphic
        self._status = RefundStatus.APPROVED
        self._order.mark_refunded(self)
        return self._transaction_id

    def reject(self):
        if self._status != RefundStatus.PENDING:
            raise AlreadyRefundedError("This refund has already been processed.")
        self._status = RefundStatus.REJECTED

    def __repr__(self):
        return f"<Refund #{self._id} order=#{self._order.id} status={self._status.name} amount=${self._amount:.2f}>"

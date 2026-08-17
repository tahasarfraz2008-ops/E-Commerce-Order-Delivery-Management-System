"""
PaymentMethod hierarchy.

    PaymentMethod (abstract)
    ├── CreditCard
    ├── BankTransfer
    └── DigitalWallet

Demonstrates:
    - Abstraction: PaymentMethod declares pay()/refund() as the contract;
      it says nothing about *how* money actually moves.
    - Polymorphism: Order.pay() calls self._payment_method.pay(amount)
      and never checks "if isinstance(payment, CreditCard)".
    - Encapsulation: each concrete method tracks its own
      "has this transaction already been refunded" state internally.
"""
from abc import ABC, abstractmethod
import itertools
import random

from .exceptions import PaymentError, AlreadyRefundedError


class PaymentMethod(ABC):
    """Abstract base for any way a customer can pay."""

    _txn_counter = itertools.count(1000)

    def __init__(self):
        self._last_transaction_id = None
        self._paid_amount = 0.0
        self._refunded = False

    @property
    def refunded(self) -> bool:
        return self._refunded

    @abstractmethod
    def pay(self, amount: float) -> str:
        """Attempt to charge `amount`. Returns a transaction id or raises
        PaymentError. Every subclass implements this differently."""
        raise NotImplementedError

    @abstractmethod
    def refund(self, amount: float) -> str:
        raise NotImplementedError

    def _new_transaction_id(self, prefix: str) -> str:
        self._last_transaction_id = f"{prefix}-{next(PaymentMethod._txn_counter)}"
        return self._last_transaction_id

    def _guard_double_refund(self):
        if self._refunded:
            raise AlreadyRefundedError("This payment has already been refunded.")


class CreditCard(PaymentMethod):
    def __init__(self, card_number: str, expiry: str, cvv: str):
        super().__init__()
        # only the last 4 digits are ever exposed publicly
        self.__card_number = card_number
        self._expiry = expiry
        self.__cvv = cvv

    @property
    def masked_number(self) -> str:
        return "**** **** **** " + self.__card_number[-4:]

    def pay(self, amount: float) -> str:
        if amount <= 0:
            raise PaymentError("Amount must be positive.")
        # simulate a card processor call
        if random.random() < 0.02:
            raise PaymentError("Card declined by issuer.")
        self._paid_amount = amount
        return self._new_transaction_id("CARD")

    def refund(self, amount: float) -> str:
        self._guard_double_refund()
        self._refunded = True
        return self._new_transaction_id("CARD-REFUND")


class BankTransfer(PaymentMethod):
    def __init__(self, account_number: str, bank_name: str):
        self.__account_number = account_number
        self._bank_name = bank_name
        super().__init__()

    @property
    def masked_account(self) -> str:
        return "***" + self.__account_number[-4:]

    def pay(self, amount: float) -> str:
        if amount <= 0:
            raise PaymentError("Amount must be positive.")
        # bank transfers are modelled as always eventually clearing
        self._paid_amount = amount
        return self._new_transaction_id("BANK")

    def refund(self, amount: float) -> str:
        self._guard_double_refund()
        self._refunded = True
        return self._new_transaction_id("BANK-REFUND")


class DigitalWallet(PaymentMethod):
    def __init__(self, wallet_id: str, provider: str = "PayPal"):
        super().__init__()
        self._wallet_id = wallet_id
        self._provider = provider

    def pay(self, amount: float) -> str:
        if amount <= 0:
            raise PaymentError("Amount must be positive.")
        self._paid_amount = amount
        return self._new_transaction_id(self._provider.upper()[:4])

    def refund(self, amount: float) -> str:
        self._guard_double_refund()
        self._refunded = True
        return self._new_transaction_id(f"{self._provider.upper()[:4]}-REFUND")

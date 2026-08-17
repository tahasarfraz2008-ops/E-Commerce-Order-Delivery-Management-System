"""
Custom exceptions used to enforce business rules.

Using dedicated exception classes (instead of generic ValueError everywhere)
is itself a small example of OOP: each exception is a *specialised* type
that callers can catch selectively (another flavour of polymorphism / an
inheritance hierarchy of error types).
"""


class ECommerceError(Exception):
    """Base class for every domain-specific error in this system."""
    pass


class InvalidStateTransitionError(ECommerceError):
    """Raised when an Order tries to move into an illegal lifecycle state."""
    pass


class InsufficientStockError(ECommerceError):
    """Raised when a PhysicalProduct does not have enough stock."""
    pass


class EmptyOrderError(ECommerceError):
    """Raised when trying to confirm/pay an order that has no items."""
    pass


class PaymentError(ECommerceError):
    """Raised when a payment cannot be processed."""
    pass


class AlreadyRefundedError(ECommerceError):
    """Raised when trying to refund a payment that was already refunded."""
    pass


class InvalidDiscountError(ECommerceError):
    """Raised when applying a discount would break a business rule
    (e.g. making the order total negative)."""
    pass

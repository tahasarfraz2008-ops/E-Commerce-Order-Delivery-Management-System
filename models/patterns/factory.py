"""
Factory Method pattern.

Instead of scattering `PhysicalProduct(...)` / `PremiumCustomer(...)`
constructor calls (and the if/elif needed to pick which one) across the
GUI and other client code, every family gets ONE factory with a
`create(kind, ...)` method. Client code becomes:

    product = ProductFactory.create("physical", name=..., stock=...)

and adding a brand new product type later means touching the factory
in one place, not every call site that ever created a product.

This also gives us a single place to *register* new kinds at runtime
(see `register()`), which is the extensibility hook classic
if/elif-based construction can't offer.
"""
from ..product import PhysicalProduct, DigitalProduct, SubscriptionProduct
from ..customer import RegularCustomer, PremiumCustomer, BusinessCustomer
from ..payment import CreditCard, BankTransfer, DigitalWallet
from ..delivery import StandardDelivery, ExpressDelivery, SameDayDelivery
from ..discount import PercentageDiscount, FixedAmountDiscount, BuyOneGetOneDiscount, SeasonalDiscount


class _RegistryFactory:
    """Generic base: maps a string key -> a callable that builds the object.
    Concrete factories below just pre-populate `_registry`."""

    _registry = {}

    @classmethod
    def register(cls, kind: str, builder):
        cls._registry[kind.lower()] = builder

    @classmethod
    def create(cls, kind: str, *args, **kwargs):
        key = kind.lower()
        if key not in cls._registry:
            raise ValueError(f"Unknown kind '{kind}'. Available: {sorted(cls._registry)}")
        return cls._registry[key](*args, **kwargs)

    @classmethod
    def available_kinds(cls):
        return sorted(cls._registry.keys())


class ProductFactory(_RegistryFactory):
    _registry = {
        "physical": PhysicalProduct,
        "digital": DigitalProduct,
        "subscription": SubscriptionProduct,
    }


class CustomerFactory(_RegistryFactory):
    _registry = {
        "regular": RegularCustomer,
        "premium": PremiumCustomer,
        "business": BusinessCustomer,
    }


class PaymentFactory(_RegistryFactory):
    _registry = {
        "credit_card": CreditCard,
        "bank_transfer": BankTransfer,
        "digital_wallet": DigitalWallet,
    }


class DeliveryFactory(_RegistryFactory):
    _registry = {
        "standard": StandardDelivery,
        "express": ExpressDelivery,
        "same_day": SameDayDelivery,
    }


class DiscountFactory(_RegistryFactory):
    _registry = {
        "percentage": PercentageDiscount,
        "fixed": FixedAmountDiscount,
        "bogo": BuyOneGetOneDiscount,
        "seasonal": SeasonalDiscount,
    }

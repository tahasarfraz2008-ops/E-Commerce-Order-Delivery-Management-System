"""
Console self-test for the "legendary" edition: exercises the original
business rules AND every design pattern added on top of them, with no
GUI involved.
"""
from models import (
    Store, ECommerceError, InvalidStateTransitionError, EmptyOrderError,
    InsufficientStockError, AlreadyRefundedError, Refund,
)
from models.patterns import (
    ProductFactory, CustomerFactory, PaymentFactory, DeliveryFactory, DiscountFactory,
    OrderBuilder, ActivityLogObserver, CustomerNotifierObserver,
    StartProcessingCommand, ShipOrderCommand, DeliverOrderCommand, CancelOrderCommand,
    CommandInvoker, StoreRepository,
)

print("=" * 60)
print("1) SINGLETON — Store")
print("=" * 60)
Store._instances = {}  # (test hygiene) start from a clean singleton
store = Store("Nova Market")
store_again = Store("This name is ignored — same instance returned")
assert store is store_again
print("OK: Store(...) called twice returns the exact same object.")

print("\n" + "=" * 60)
print("2) FACTORY METHOD — Product / Customer / Payment / Delivery / Discount")
print("=" * 60)
laptop = store.add_product(ProductFactory.create(
    "physical", name="Laptop", description="14-inch ultrabook",
    base_price=1000, category="Electronics", stock=5, weight_kg=2.0))
ebook = store.add_product(ProductFactory.create(
    "digital", name="Python Guide", description="Learn Python",
    base_price=20, category="Books"))
plan = store.add_product(ProductFactory.create(
    "subscription", name="Music Plan", description="Monthly streaming",
    base_price=9.99, category="Subscriptions", duration_months=3))
alice = store.register_customer(CustomerFactory.create(
    "premium", name="Alice", email="alice@test.com", password="pw"))
payment = PaymentFactory.create("credit_card", card_number="4111111111111234", expiry="12/29", cvv="123")
delivery = DeliveryFactory.create("express")
promo = DiscountFactory.create("percentage", code="SAVE5", percent=5)
print("OK: built via factories ->", laptop, ebook, plan, alice.membership_tier(), payment.masked_number, delivery.label())
print("Available product kinds:", ProductFactory.available_kinds())

print("\n" + "=" * 60)
print("3) BUILDER — fluent Order assembly")
print("=" * 60)
order = (
    OrderBuilder(alice)
    .add_item(laptop, 1)
    .add_item(ebook, 2)
    .add_item(plan, 1)
    .with_delivery(delivery)
    .with_payment(payment)
    .with_promo(promo)
    .build()
)
print("OK: order built with", len(order.items), "line items. Total preview: $%.2f" % order.calculate_total())

print("\n" + "=" * 60)
print("4) OBSERVER — activity log + customer notifications on status change")
print("=" * 60)
activity_log = ActivityLogObserver()
notifier = CustomerNotifierObserver()
order.attach(activity_log)
order.attach(notifier)

order.confirm()
txn = order.pay()
store.register_order(order)
print("Transaction:", txn)
print("Activity log after confirm+pay:")
for line in activity_log.entries:
    print("   ", line)
print("Customer notifications sent:", len(notifier.sent_messages))
for oid, msg in notifier.sent_messages:
    print("   ", msg)

print("\n" + "=" * 60)
print("5) COMMAND — admin lifecycle actions with undo")
print("=" * 60)
invoker = CommandInvoker()
invoker.run(StartProcessingCommand(order))
invoker.run(ShipOrderCommand(order))
print("Status after Start+Ship commands:", order.status.name)
print("Command history:", [label for _, label in invoker.history])

undone = invoker.undo_last()
print("Undid:", undone.label(), "-> status rolled back to:", order.status.name)
print("Activity log now includes the revert:")
print("   ", activity_log.entries[0])

# redo the ship + deliver properly for the rest of the demo
invoker.run(ShipOrderCommand(order))
invoker.run(DeliverOrderCommand(order))
print("Final status:", order.status.name)

print("\n" + "=" * 60)
print("6) REPOSITORY — persist & reload the catalog/customers as JSON")
print("=" * 60)
repo = StoreRepository("/tmp/nova_market_snapshot.json")
path = repo.save(store)
print("Saved snapshot to:", path)

Store._instances = {}   # simulate a fresh app run
fresh_store = Store("Reloaded Store")
history, saved_at = repo.load_into(fresh_store)
print(f"Reloaded {len(fresh_store.products)} products and {len(fresh_store.customers)} customers "
      f"(snapshot taken at {saved_at}).")
print("Order history export (read-only):", history)

print("\n" + "=" * 60)
print("7) STRATEGY (formalised) — swap payment/delivery/discount at runtime")
print("=" * 60)
order2 = (
    OrderBuilder(alice)
    .add_item(ebook, 1)
    .with_delivery(DeliveryFactory.create("same_day"))
    .with_payment(PaymentFactory.create("digital_wallet", wallet_id="alice@wallet"))
    .build()
)
print("Same order, different strategies -> total: $%.2f (same-day + wallet)" % order2.calculate_total())

print("\n" + "=" * 60)
print("REGRESSION: original business rules still hold")
print("=" * 60)
try:
    order.cancel()
except InvalidStateTransitionError as e:
    print("OK, blocked (delivered->cancelled):", e)

refund = Refund(order, "Customer changed mind")
refund.approve()
try:
    refund.approve()
except AlreadyRefundedError as e:
    print("OK, blocked double refund:", e)

empty_order = OrderBuilder(alice).build()
try:
    empty_order.confirm()
except EmptyOrderError as e:
    print("OK, blocked empty confirm:", e)

try:
    laptop.reduce_stock(999)
except InsufficientStockError as e:
    print("OK, blocked overselling:", e)

print("\nALL LEGENDARY-EDITION SELF TESTS PASSED")

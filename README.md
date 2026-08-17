# Nova Market — Legendary Edition

E-Commerce Order & Delivery Management System — Python OOP + 7 design
patterns + a sidebar dashboard GUI (Tkinter + embedded matplotlib charts).

## Run it

```
pip install matplotlib --break-system-packages   # if not already installed
python3 gui.py
```

Requires Python 3.9+, tkinter (bundled with most installs; on
Debian/Ubuntu: `sudo apt install python3-tk`), and matplotlib.

## Run the console self-test (no GUI)

```
python3 selftest.py
```

Exercises every business rule AND every design pattern end-to-end.

## What's new vs. the base edition

| Pattern | Where | What it buys you |
|---|---|---|
| Singleton | `models/patterns/singleton.py`, used by `Store` | One authoritative catalog/order registry per running app |
| Factory Method | `models/patterns/factory.py` | `ProductFactory.create("physical", ...)` instead of scattered constructor calls |
| Builder | `models/patterns/builder.py` | Fluent `OrderBuilder(customer).add_item(...).with_delivery(...).build()` |
| Observer | `models/patterns/observer.py` | Order status changes notify an admin activity feed + a customer notifier, with zero coupling in `Order` |
| Command | `models/patterns/command.py` | Admin lifecycle actions (`Ship`, `Deliver`, ...) run through a `CommandInvoker` with real **Undo** |
| Repository | `models/patterns/repository.py` | JSON persistence for the catalog & customers, fully decoupled from the domain classes |
| Strategy | `PaymentMethod` / `DeliveryMethod` / `Discount` (formalised) | Interchangeable algorithms selected at runtime, built via their factories |

## GUI

`gui.py` is a sidebar-navigated dashboard (not a plain tab strip):
Dashboard (KPI cards + live matplotlib chart), Customers, Catalog,
Cart & Checkout, Orders/Admin (with Undo), Live Activity feed, and a
Data page for save/load. Toast notifications replace blocking popups.

## Project layout

```
ecommerce_oop_project/
├── gui.py
├── selftest.py
└── models/
    ├── user.py, customer.py, product.py, payment.py, delivery.py,
    │   discount.py, cart.py, order.py, invoice.py, refund.py, store.py,
    │   exceptions.py            # original OOP domain layer
    └── patterns/
        ├── singleton.py, factory.py, builder.py, observer.py,
        └── command.py, repository.py
```

See the accompanying PDF report for the full design writeup.

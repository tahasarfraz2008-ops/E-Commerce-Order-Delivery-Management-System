"""
Observer pattern.

An Order's lifecycle matters to more than just the Order itself: the
customer wants a notification, an admin dashboard wants an activity
feed entry, and (in a real system) a shipping partner might want a
webhook. Rather than hard-coding all of that inside Order, Order only
knows about the abstract OrderObserver interface -- it announces
"my status changed" and lets each observer decide what to do with
that.

This keeps Order closed for modification (you never edit Order to add
a new kind of notification) but open for extension (you just attach a
new observer instance).
"""
from abc import ABC, abstractmethod
from datetime import datetime


class OrderObserver(ABC):
    """Anything that wants to react to an order's lifecycle events."""

    @abstractmethod
    def on_order_event(self, order, event: str, detail: str = ""):
        """`event` is a short machine-readable tag, e.g. 'STATUS_CHANGED'."""
        raise NotImplementedError


class OrderSubject:
    """Mixin providing the subscribe/notify machinery. Order inherits this
    (composition of behaviour via mixin -- a lightweight alternative to
    deep inheritance chains)."""

    def __init__(self):
        self._observers = []

    def attach(self, observer: OrderObserver):
        if observer not in self._observers:
            self._observers.append(observer)

    def detach(self, observer: OrderObserver):
        if observer in self._observers:
            self._observers.remove(observer)

    def notify(self, event: str, detail: str = ""):
        for observer in list(self._observers):
            observer.on_order_event(self, event, detail)


class ActivityLogObserver(OrderObserver):
    """A simple in-memory admin activity feed -- powers the GUI's
    'Live Activity' panel."""

    def __init__(self, capacity: int = 200):
        self._capacity = capacity
        self._entries = []

    def on_order_event(self, order, event: str, detail: str = ""):
        line = f"[{datetime.now().strftime('%H:%M:%S')}] Order #{order.id} — {event}"
        if detail:
            line += f" ({detail})"
        self._entries.append(line)
        if len(self._entries) > self._capacity:
            self._entries.pop(0)

    @property
    def entries(self):
        return tuple(reversed(self._entries))   # most recent first


class CustomerNotifierObserver(OrderObserver):
    """Simulates emailing/SMS-ing the customer. In this demo it just
    stores the message so the GUI can display "notifications sent" --
    a real deployment would swap this implementation for one that
    calls an email/SMS API, with ZERO changes to Order."""

    def __init__(self):
        self._sent = []

    def on_order_event(self, order, event: str, detail: str = ""):
        message = f"Hi {order.customer.name}, your order #{order.id} is now {order.status.name}."
        self._sent.append((order.id, message))

    @property
    def sent_messages(self):
        return tuple(self._sent)

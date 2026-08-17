"""
Command pattern.

Every admin action on an order (start processing, ship, deliver,
cancel) is wrapped as a Command object with execute()/undo(). The GUI
never calls order.ship() directly -- it builds a ShipOrderCommand and
hands it to a CommandInvoker, which keeps a history stack. That one
extra layer of indirection buys us:

    - a generic "Undo Last Action" button in the GUI that works for
      any command, without the GUI knowing what it's undoing
    - a full audit trail of admin actions (invoker.history)

Undo here means "reverse the STATUS change", which is only possible
because the underlying Order transition table (see order.py) still
allows the reverse hop for the actions we chose to make undoable.
"""
from abc import ABC, abstractmethod
from datetime import datetime

# NOTE: OrderStatus is imported lazily (inside each __init__ below) rather
# than at module level, because Order depends on this package (patterns)
# at import time -- an eager `from ..order import OrderStatus` here would
# create a circular import.


class Command(ABC):
    @abstractmethod
    def execute(self):
        raise NotImplementedError

    @abstractmethod
    def undo(self):
        raise NotImplementedError

    @abstractmethod
    def label(self) -> str:
        raise NotImplementedError


class _OrderStatusCommand(Command):
    """Shared plumbing for the four concrete order-status commands below."""

    def __init__(self, order, forward_method: str, previous_status):
        self._order = order
        self._forward_method = forward_method
        self._previous_status = previous_status

    def execute(self):
        getattr(self._order, self._forward_method)()

    def undo(self):
        # Undo is implemented as a direct, explicit rollback of the
        # private status field -- deliberately narrow and only exposed
        # through this trusted Command, never as a public Order method,
        # so ordinary code still cannot set order.status arbitrarily.
        current = self._order.status
        self._order._Order__status = self._previous_status
        self._order._status_history.append(self._previous_status)
        self._order.notify("STATUS_REVERTED", f"{current.name} -> {self._previous_status.name}")

    def label(self) -> str:
        return f"{self._forward_method}() on Order #{self._order.id}"


class StartProcessingCommand(_OrderStatusCommand):
    def __init__(self, order):
        from ..order import OrderStatus
        super().__init__(order, "start_processing", OrderStatus.PAID)


class ShipOrderCommand(_OrderStatusCommand):
    def __init__(self, order):
        from ..order import OrderStatus
        super().__init__(order, "ship", OrderStatus.PROCESSING)


class DeliverOrderCommand(_OrderStatusCommand):
    def __init__(self, order):
        from ..order import OrderStatus
        super().__init__(order, "deliver", OrderStatus.SHIPPED)


class CancelOrderCommand(_OrderStatusCommand):
    def __init__(self, order):
        self._status_before_cancel = order.status
        super().__init__(order, "cancel", self._status_before_cancel)


class CommandInvoker:
    """Executes commands and remembers them so the last one can be undone."""

    def __init__(self):
        self._history = []

    def run(self, command: Command):
        command.execute()
        self._history.append((datetime.now(), command))

    def undo_last(self):
        if not self._history:
            return None
        _, command = self._history.pop()
        command.undo()
        return command

    @property
    def history(self):
        return tuple((ts, cmd.label()) for ts, cmd in self._history)

    def can_undo(self) -> bool:
        return len(self._history) > 0

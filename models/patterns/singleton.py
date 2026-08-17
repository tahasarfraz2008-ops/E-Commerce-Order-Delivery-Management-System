"""
Singleton pattern.

Used by Store: a running application has exactly one authoritative
catalog/order registry. SingletonMeta is a metaclass so ANY class can
opt into the pattern just by declaring `class X(metaclass=SingletonMeta)`
-- the pattern itself is fully reusable, not copy-pasted per class.
"""
import threading


class SingletonMeta(type):
    """Metaclass that turns a class into a thread-safe singleton.

    The first call to ClassName(...) constructs the instance; every
    call after that (with any arguments) returns the SAME object.
    """
    _instances = {}
    _lock = threading.Lock()

    def __call__(cls, *args, **kwargs):
        if cls not in cls._instances:
            with cls._lock:
                if cls not in cls._instances:      # double-checked locking
                    cls._instances[cls] = super().__call__(*args, **kwargs)
        return cls._instances[cls]

    def reset_instance(cls):
        """Testing/utility hook: forget the cached instance so the next
        call builds a fresh one. Not part of the classic pattern, but
        useful so unit tests don't leak state between runs."""
        with cls._lock:
            cls._instances.pop(cls, None)

"""Cooperative cancellation scoped to the calling worker thread."""
import threading

_state = threading.local()


def install(event):
    _state.event = event


def check():
    event = getattr(_state, 'event', None)
    if event is not None and event.is_set():
        raise RuntimeError('Run cancelled')

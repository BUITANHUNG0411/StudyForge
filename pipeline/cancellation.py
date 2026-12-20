"""Cooperative cancellation scoped to the calling worker thread."""
import threading

_state = threading.local()


def install(event):
    _state.event = event


def current():
    return getattr(_state, 'event', None)


def check():
    event = current()
    if event is not None and event.is_set():
        raise RuntimeError('Run cancelled')

import pytest

from signalbus import AsyncSignal, Signal, create_signal


def test_create_signal_returns_matching_class():
    @create_signal
    def sync_signal():
        emit = yield
        emit()

    @create_signal
    async def async_signal():
        emit = yield
        await emit()

    assert isinstance(sync_signal, Signal)
    assert isinstance(async_signal, AsyncSignal)


def test_create_signal_keeps_name_and_docstring():
    @create_signal
    def documented():
        """Signal docs."""
        emit = yield
        emit()

    assert documented.__name__ == "documented"
    assert documented.__doc__ == "Signal docs."


def test_create_signal_rejects_non_generator():
    with pytest.raises(TypeError, match="generator function"):
        create_signal(lambda: None)


def test_signal_constructor_rejects_non_generator():
    with pytest.raises(TypeError, match="generator function"):
        Signal(lambda: None)

    with pytest.raises(TypeError, match="generator function"):
        AsyncSignal(lambda: None)


def test_signals_reject_unknown_attributes():
    """Empty __slots__ in the subclasses keeps `__dict__` off the instances."""

    @create_signal
    def sync_signal():
        emit = yield
        emit()

    @create_signal
    async def async_signal():
        emit = yield
        await emit()

    for signal in (sync_signal, async_signal):
        with pytest.raises(AttributeError):
            signal.callbacks = []  # type: ignore[attr-defined]  # typo for _callbacks

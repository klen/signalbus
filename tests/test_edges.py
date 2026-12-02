import pytest

from signalbus import create_signal


def test_signal_skipped_before_yield():
    @create_signal
    def skipped(source: str, *, number: int):
        if not number:
            return
        emit = yield
        return emit(source, number=number)

    calls = []
    skipped.register(lambda source, *, number: calls.append(source))

    assert skipped("user", number=0) is None
    assert calls == []


async def test_async_signal_skipped_before_yield():
    @create_signal
    async def skipped(source: str, *, number: int):
        if not number:
            return
        emit = yield
        await emit(source, number=number)

    calls = []

    @skipped.register
    async def cb(source: str, *, number: int):
        calls.append(source)

    assert await skipped("user", number=0) is None
    assert calls == []


def test_receiver_error_propagates(sig):
    @sig.register
    def cb(source: str, number: int):
        raise ValueError("boom")

    with pytest.raises(ValueError, match="boom"):
        sig("user", number=42)


async def test_async_receiver_error_propagates(asig):
    @asig.register
    async def cb(source: str, number: int):
        raise ValueError("boom")

    with pytest.raises(ValueError, match="boom"):
        await asig("user", number=42)


def test_second_yield_is_invalid():
    @create_signal
    def invalid():
        emit = yield
        emit()
        yield

    invalid.register(lambda: None)

    with pytest.raises(RuntimeError, match="Invalid signal function"):
        invalid()


def test_register_during_emit_applies_to_next_emission():
    @create_signal
    def signal():
        emit = yield
        emit()

    calls = []

    @signal.register
    def first():
        calls.append("first")
        if len(calls) == 1:
            signal.register(lambda: calls.append("second"))

    signal()
    assert calls == ["first"]

    signal()
    assert calls == ["first", "first", "second"]

import pytest

from signalbus import create_signal


@pytest.fixture
def sig():
    """A fresh sync signal, called as `sig(source, number=...)`."""

    @create_signal
    def signal(source: str, *, number: int):
        emit = yield
        return emit(source, number=number)

    return signal


@pytest.fixture
def asig():
    """A fresh async signal, called as `await asig(source, number=...)`."""

    @create_signal
    async def signal(source: str, *, number: int):
        emit = yield
        await emit(source, number=number)

    return signal

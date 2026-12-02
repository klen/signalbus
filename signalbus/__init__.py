from __future__ import annotations

from inspect import isasyncgenfunction, isgeneratorfunction
from logging import getLogger
from typing import TYPE_CHECKING, Any, Generic, ParamSpec, TypeVar, overload

if TYPE_CHECKING:
    from collections.abc import AsyncGenerator, AsyncIterator, Callable, Generator, Iterator

logger = getLogger("signalbus")

P = ParamSpec("P")
R = TypeVar("R")


class BaseSignal(Generic[P]):
    __slots__ = ("__name__", "_callbacks", "_genfn")

    def __init__(self, genfn: Callable[P, Any]) -> None:
        self.__name__ = genfn.__name__
        self._genfn = genfn
        self._callbacks: list[tuple[Callable[P, Any], tuple[Any, ...]]] = []

    @property
    def __doc__(self) -> str | None:  # type: ignore[override]
        return self._genfn.__doc__

    def __init_subclass__(cls, **kwargs: Any) -> None:
        super().__init_subclass__(**kwargs)
        # `type()` resets __doc__ to None in subclasses, so restore the property
        setattr(cls, "__doc__", BaseSignal.__doc__)  # noqa: B010 - assignment to __doc__ is a mypy error

    # Filters are `Any`: a callable in filter position matches both overloads, so a
    # wrong receiver signature is only reported for the `@sig.register(...)` form
    @overload
    def register(self, callback: Callable[P, R], *filters: Any) -> Callable[P, R]: ...

    @overload
    def register(self, *filters: Any) -> Callable[[Callable[P, R]], Callable[P, R]]: ...

    def register(self, *args: Any, **kwargs: Any) -> Any:
        if args and callable(args[0]):
            self._callbacks.append((args[0], args[1:]))
            return args[0]

        def wrapper(callback: Callable[P, Any]) -> Callable[P, Any]:
            self._callbacks.append((callback, args))
            return callback

        return wrapper

    def unregister(self, callback: Callable[P, Any]) -> None:
        self._callbacks = [(cb, args) for cb, args in self._callbacks if cb != callback]

    def __filter__(self, *call_args: Any) -> Iterator[Callable[P, Any]]:
        # Snapshot: receivers may register or unregister while the signal is emitted
        for cb, cb_args in list(self._callbacks):
            if not cb_args or cb_args == call_args[: len(cb_args)]:
                yield cb


class Signal(BaseSignal[P]):  # pyright: ignore[reportIncompatibleMethodOverride]
    __slots__ = ()

    def __init__(self, genfn: Callable[P, Generator[Any, Any, Any]]) -> None:
        if not isgeneratorfunction(genfn):
            raise TypeError("Signal must be a generator function")
        super().__init__(genfn)

    def __emit__(self, *args: P.args, **kwargs: P.kwargs) -> list[Any]:
        logger.debug("Emitting signal '%s' with args %r", self.__name__, args)
        return [cb(*args, **kwargs) for cb in self.__filter__(*args)]

    def __call__(self, *args: P.args, **kwargs: P.kwargs) -> Any:
        gen: Generator[Any, Any, Any] = self._genfn(*args, **kwargs)
        try:
            gen.send(None)
        except StopIteration:  # the signal was skipped before it yielded
            return None
        try:
            gen.send(self.__emit__)
        except StopIteration as exc:
            return exc.value
        finally:
            gen.close()

        raise RuntimeError("Invalid signal function")


class AsyncSignal(BaseSignal[P]):  # pyright: ignore[reportIncompatibleMethodOverride]
    __slots__ = ()

    def __init__(self, genfn: Callable[P, AsyncIterator[Any]]) -> None:
        if not isasyncgenfunction(genfn):
            raise TypeError("Signal must be a generator function")
        super().__init__(genfn)

    async def __emit__(self, *args: P.args, **kwargs: P.kwargs) -> list[Any]:
        logger.debug("Emitting signal '%s' with args %r", self.__name__, args)
        return [await cb(*args, **kwargs) for cb in self.__filter__(*args)]

    async def __call__(self, *args: P.args, **kwargs: P.kwargs) -> None:
        gen: AsyncGenerator[Any, Any] = self._genfn(*args, **kwargs)
        try:
            await gen.asend(None)
        except StopAsyncIteration:  # the signal was skipped before it yielded
            return
        try:
            await gen.asend(self.__emit__)
        except StopAsyncIteration:
            return
        finally:
            await gen.aclose()

        raise RuntimeError("Invalid signal function")


@overload
def create_signal(fn: Callable[P, Generator[Any, Any, Any]]) -> Signal[P]: ...


@overload
def create_signal(fn: Callable[P, AsyncIterator[Any]]) -> AsyncSignal[P]: ...


def create_signal(fn: Callable[P, Any]) -> Signal[P] | AsyncSignal[P]:
    if isasyncgenfunction(fn):
        return AsyncSignal(fn)

    if isgeneratorfunction(fn):
        return Signal(fn)

    raise TypeError("Signal must be a generator function")


__all__ = ["AsyncSignal", "Signal", "create_signal"]

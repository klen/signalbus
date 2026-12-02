# Signalbus

Broadcast events inside a Python process, with full type checking. One module,
no dependencies, Python 3.11+.

[![Tests Status](https://github.com/klen/signalbus/workflows/tests/badge.svg)](https://github.com/klen/signalbus/actions/workflows/tests.yml)
[![Publish Status](https://github.com/klen/signalbus/workflows/publish/badge.svg)](https://github.com/klen/signalbus/actions/workflows/publish.yml)

A signal is a generator function; receivers are plain functions with the same
parameters. Calling the signal runs the receivers and hands their results back to
the signal function, so it can do work before and after the broadcast.

## Install

    pip install signalbus

## Usage

```python
from signalbus import create_signal


@create_signal
def order_changed(order_status: str, *, order_id: int):
    """
    The signal body. It runs on every call, around the receivers.
    """
    # Everything before this line runs before the broadcast
    emit = yield

    # `emit` calls the receivers and returns their results
    results: list = emit(order_status, order_id=order_id)

    # Everything after this line runs when the receivers are done


@order_changed.register
def notify_user(order_status: str, *, order_id: int): ...


@order_changed.register
def update_stats(order_status: str, *, order_id: int): ...


# Call the signal like a function, with the same arguments
order_changed("done", order_id=42)
```

The generator protocol does the bookkeeping: `emit = yield` is where the signal
pauses and receives the emitter. The call runs the body up to that point, then
the receivers, then the rest of the body. What the body returns is what the call
returns:

```python
@create_signal
def order_changed(order_status: str, *, order_id: int):
    emit = yield
    return emit(order_status, order_id=order_id)


results = order_changed("done", order_id=42)  # e.g. [None, None]
```

A body that returns before reaching `emit = yield` skips the broadcast and the
call returns `None`:

```python
@create_signal
def order_changed(enabled: bool):
    if not enabled:
        return
    emit = yield
    emit(enabled)
```

### Async signals

Async signals work the same way; receivers have to be async too.

```python
from signalbus import create_signal


@create_signal
async def order_changed(order_status: str, *, order_id: int):
    emit = yield
    results: list = await emit(order_status, order_id=order_id)


@order_changed.register
async def notify_user(order_status: str, *, order_id: int): ...


await order_changed("done", order_id=42)
```

An async call waits for the receivers one after another, in registration order,
and returns `None`. The results of the receivers are only available inside the
signal body.

### Filter receivers by arguments

Extra arguments to `register` act as a filter: the receiver is called only when
the leading arguments match.

```python
@create_signal
async def order_changed(order_status: str, *, order_id: int):
    emit = yield
    await emit(order_status, order_id=order_id)


@order_changed.register("done")  # only for the "done" status
async def notify_user(order_status: str, *, order_id: int): ...


@order_changed.register  # for every call
async def update_stats(order_status: str, *, order_id: int): ...


await order_changed("done", order_id=42)  # both receivers
await order_changed("cancel", order_id=42)  # only update_stats
```

A filter compares only the positional arguments that the signal function passes
to `emit`. This example never notifies `notify_user`, because the signal passes
the status by keyword:

```python
@create_signal
async def order_changed(order_status: str, *, order_id: int):
    emit = yield
    await emit(order_status=order_status, order_id=order_id)  # keyword


@order_changed.register("done")  # never called
async def notify_user(order_status: str, *, order_id: int): ...
```

### Unregister receivers

Receivers are held with strong references. A receiver that is registered and
never removed keeps its object alive for as long as the signal exists, and
signals usually live at module level.

```python
@order_changed.register
def notify_user(order_status: str, *, order_id: int): ...


order_changed.unregister(notify_user)  # drops the function and all its filters
```

A receiver that registers or unregisters other receivers during an emission does
not change the emission in progress; a receiver added inside a handler gets the
next signal, not the current one.

### Order and errors

Receivers run one by one in registration order. If a receiver raises, the
remaining receivers are skipped, the exception reaches the caller, and
`finally` blocks in the signal body still run:

```python
@create_signal
def order_changed(order_status: str):
    try:
        emit = yield
        emit(order_status)
    finally:
        save_report()  # runs even if a receiver raises
```

The debug log of emissions goes to the `signalbus` logger.

## API

`create_signal(fn)` returns `Signal` for a generator function and `AsyncSignal`
for an async generator function; anything else raises `TypeError`. Both classes
carry the `__name__` and `__doc__` of the function they wrap.

`register(callback, *filters)` registers a receiver and returns it, so it works
as a decorator. `register(*filters)` returns a decorator and is used when a
filter is given.

`unregister(callback)` removes that receiver with all of its filters. A receiver
registered twice is removed by a single call.

Calling a signal runs the receivers: `Signal.__call__` returns what the signal
body returns, `AsyncSignal.__call__` has to be awaited and returns `None`.

## Typing

Annotate the return type of the signal function. Without the annotation mypy
treats the function as untyped, `create_signal` returns `Any`, and nothing is
checked:

```python
from collections.abc import AsyncGenerator, Generator
from typing import Any

from signalbus import create_signal


@create_signal
def sync_signal(source: str, *, number: int) -> Generator[Any, Any, Any]:
    emit = yield
    results: list[Any] = emit(source, number=number)


@create_signal
async def async_signal(source: str, *, number: int) -> AsyncGenerator[Any, Any]:
    emit = yield
    results: list[Any] = await emit(source, number=number)
```

With the annotation the signal keeps its parameters, so receivers registered
with a filter are type checked, and the receiver keeps its own signature:

```python
@sync_signal.register("cart")  # checked against (source: str, *, number: int)
def notify(source: str, *, number: int) -> None: ...


sync_signal.unregister(notify)  # only a matching callback is accepted
```

Pyright calculates the parameters of an unannotated signal function correctly.
A receiver registered as bare `@sync_signal.register`, without a filter, is not
type checked by either checker; the callable there is indistinguishable from a
filter value.

## Best practices

Signals are module-level constants. Create the signal and register its receivers
at import time. The callback list has no lock, so registering from several
threads while the application is running is not safe.

Keep receivers small and non-throwing. They run in the caller's thread or event
loop, so a slow receiver slows down the code that emitted the signal, and a
raising receiver takes the rest of them down with it. Do the fallible work after
the signal, or catch the error inside the receiver.

Unregister what belongs to a short-lived object. A bound method registered on a
module-level signal keeps its object alive forever, which is the usual source of
a slow memory leak in a long-running process.

Pass the values you filter on positionally. Filters look at the leading
positional arguments the signal body gives to `emit`, so `emit(status)` can be
filtered by `register("done")` while `emit(status=status)` cannot.

Name signals after events that already happened (`order_changed`, not
`change_order`) and keep one event per signal. A receiver that calls the same
signal again recurses without any guard.

Treat a signal as a way to notify, not as a way to collect data. Receiver
results are available inside the signal body, but the calling code gets them
only if the body returns them, and async calls return `None`.

## Limitations

- Filters compare positional arguments only, as described above.
- Async calls return `None`; the sync call returns what the body returns.
- Receivers are kept with strong references and there is no weak-reference mode.
- There is no thread safety and no guard against a signal emitting itself.
- Registration and unregistration during an emission apply to the next emission.

## Why another library?

Other signal libraries annotate their receivers loosely, so a receiver with the
wrong parameters is only found at runtime. Here the signal keeps the parameters
of its function, and the checkers reject a receiver that cannot accept them.
The one place they cannot help is the bare `@signal.register` form, because a
callable there looks exactly like a filter value.

## Development

```bash
uv sync --all-groups
uv run pytest
uv run ruff check signalbus
uv run ruff format --check .
uv run mypy
```

## Bug tracker

Suggestions, bug reports and annoyances are welcome at
https://github.com/klen/signalbus/issues

## License

Licensed under the [MIT license](https://opensource.org/license/mit/).

# AGENTS.md

Guidance for coding agents working in this repository.

## Repository overview

`signalbus` is a ~110-line typed signal/event library: a signal is a generator
function that yields an `emit` callable, callbacks register on it, calls fan out
with full type checking. Python >= 3.11, dependencies: none.
Packaged and locked with uv (`uv.lock` is committed).

- `signalbus/__init__.py` — the whole library: `BaseSignal`, `Signal`,
  `AsyncSignal`, `create_signal`. Public API; keep `__all__` sorted.
- `signalbus/py.typed` — PEP 561 marker; do not delete.
- `tests/` — pytest package, one module per context: `test_create.py`,
  `test_register.py`, `test_sync.py`, `test_async.py`, `test_edges.py`.
  `conftest.py` provides the `sig` and `asig` fixtures; both build a **fresh**
  signal per test, so tests never share callback lists.
- `pyproject.toml` — project metadata, dev dependency group, mypy/ruff/pytest
  config, `uv_build` backend.
- `Makefile` — `test`/`t`, `mypy`, `version`/`v` (prints the version from
  `pyproject.toml`), `release`/`minor`/`patch`/`major`.
- `.pre-commit-config.yaml` — pre-commit-hooks plus local `uv-lock`,
  `ruff-format`, `mypy`, `ruff`, `pytest` hooks (pre-push stage only).
- `.github/workflows/tests.yml` — ruff format/check + mypy + pytest on
  Python 3.11-3.15. It is also `workflow_call`-able.
- `.github/workflows/publish.yml` — runs on any tag push (tags are created by
  `make release`). It calls `tests.yml` as a reusable workflow and publishes only
  when those pass: `uv build && uv publish` with `PYPI_TOKEN`.

## Repo conventions

- Flat package layout (`signalbus/` at the root, no `src/`). This is why
  `[tool.uv.build-backend] module-root = ""` exists — dropping it breaks
  `uv sync`/`uv build` with "Expected a Python module at: src/signalbus".
- Signal protocol: a generator function does `emit = yield`, optionally does
  work before/after, and calls `emit(...)`. `create_signal` wraps generator
  functions in `Signal` and async generator functions in `AsyncSignal`; anything
  else raises `TypeError`. `Signal`/`AsyncSignal` check the function kind
  again in their constructors (with `raise`, not `assert`, so `-O` is safe).
- `Signal` and `AsyncSignal` both declare `__slots__ = ()`. A subclass of a
  slotted class gets `__dict__` back unless it declares an empty `__slots__`, and
  then typos like `sig.callbacks = []` are silently accepted.
- Callbacks registered on `AsyncSignal` must be async; they are awaited
  sequentially, in registration order.
- Registration filtering: `@sig.register` (no args) matches every call,
  `@sig.register("cart")` matches only calls whose leading positional args equal
  `("cart",)`. Keyword-only args are not part of the filter.
- Typing: `ParamSpec`/`Generic` come from `typing` (3.10+), so
  `typing-extensions` is not a dependency. `from __future__ import annotations`
  is present; annotation-only imports stay under `if TYPE_CHECKING`.
- `register` has two overloads: `(callback, *filters)` returns the callback,
  `(*filters)` returns a decorator that preserves the callback type. Filters
  are `Any`, so a callable in filter position matches both — a receiver
  registered as bare `@sig.register` is not parameter-checked (both mypy and
  pyright); `@sig.register("cart")` is checked.
- `create_signal` overloads: `Callable[P, Generator[Any, Any, Any]]` and
  `Callable[P, AsyncIterator[Any]]` (covers `AsyncGenerator`). Without a return
  annotation the function is untyped, so mypy gives `Any`; pyright still infers
  the parameters.
- `__doc__` is a property on `BaseSignal` (`# type: ignore[override]`) restored
  in subclasses by `__init_subclass__`, because `type()` sets `__doc__ = None`
  there. The two `# pyright: ignore` markers on the class lines are its price;
  removing them makes `uvx pyright signalbus` fail.
- Style: line length 100, formatted by `ruff format` (pre-commit hook and CI
  check it). `black` is not used.
- `ruff` has no `select`/`ignore` list, so the default rule set applies. Since
  ruff is unpinned, a lock upgrade can add rules: either fix the code or pin the
  rules explicitly in `[tool.ruff.lint]`, do not reformat unrelated code.
- mypy runs standalone (`make mypy`) with `strict = true` and checks only the
  `signalbus` package; tests are not type-checked (fixtures would need
  `NamedArg`). `--mypy` is not in `addopts`, so pytest does not type-check.
- No Changelog, no `.git-commits.yaml`, no LICENSE file in the repo.

## Safe validation

Run from the repo root; `uv run` uses the project `.venv`:

```bash
uv sync --all-groups                    # dev deps (recreates .venv if needed)
uv run ruff check signalbus             # lint (CI runs exactly this)
uv run mypy                             # type-check signalbus (strict)
uvx pyright signalbus                   # second opinion; must stay at 0 errors
uv run pytest                           # tests (testpaths = tests)
uv run pytest tests/test_register.py    # one module
uv run pytest -k unregister             # single test by keyword
uv lock --check                         # lockfile matches pyproject.toml
uv run ruff format --check              # formatting (CI runs this too)
make test
make mypy
```

- `addopts` contains `-xsvl`: the run stops at the first failure.
- Async tests are plain `async def`; `pytest-aio` runs them (only the
  `asyncio` backend is installed, so no extra marker is needed).
- Cross-version runs are only needed when changing the supported floor:
  `uv run --python 3.13 --isolated pytest`; CI covers 3.11-3.15.
- `.venv` is the Makefile marker target: touching `pyproject.toml`/`uv.lock`
  makes `make test` re-run `uv sync --all-groups`.

## High-risk commands

- `make release` / `minor` / `patch` / `major` — bump the version with
  `uv version --bump`, commit, tag, merge `develop` into `main`, and push
  branches and tags. Never run unless the user explicitly asks for a release.
- `uv publish`, or anything that triggers `publish.yml` — publishes to PyPI.
  Do not publish from a local checkout.
- `uv lock` / `uv lock --upgrade` — rewrite `uv.lock`; only when dependency
  changes require it. `poetry.lock` was removed in the uv migration; do not
  restore it.
- Do not commit, tag, push, or rewrite history unless explicitly instructed.

## Files and directories not to edit casually

- `uv.lock` — generated; change it with uv, never by hand.
- `pyproject.toml` — version, dependency groups, build backend, tool config;
  edits affect CI and packaging. Build backend is `uv_build`.
- `.pre-commit-config.yaml`, `.github/workflows/*` — hook and release behavior;
  `publish.yml` holds the PyPI token usage.
- `signalbus/py.typed` — must stay in the package.
- Generated/cache dirs: `dist/`, `.venv/`, `__pycache__/`, `.mypy_cache/`,
  `.ruff_cache/`, `.pytest_cache/`.

## Good defaults for agents

- Keep the library small: the value is a hundred readable lines. Do not add
  options, backends, or abstractions nobody asked for.
- Tests follow FIRST: fast (no I/O, no sleeps), independent (a fresh signal per
  test), repeatable (no global or module-level state), self-validating (plain
  asserts), timely (a new branch or edge case gets its test in the same change).
  Assert on observable behavior (`sig(...)` results and received calls), not on
  `_callbacks`.
- Behavior changes land in the module matching the context, or a new
  `tests/test_<context>.py`. Both sync and async paths need checking if you
  touch `BaseSignal`.
- Branch flow is `develop` -> `main`; `main` is release-only. Version bumps are
  handled by `make release`, not by editing `version` in `pyproject.toml` by
  hand.
- Update `README.md` only when the public API or user-facing behavior changes.

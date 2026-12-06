# cpg2py Implementation Notes

Paired designs: [design-storage.md](design-storage.md), [design-querier.md](design-querier.md), [design-cpg.md](design-cpg.md).

## APIs

- **[csv]** `DictReader(file, delimiter="\t")` — the first row is the header; a row shorter than the header fills the missing columns with `None`, and `row.get(column)` returns `None` for a column the header lacks.
- **[functools]** `functools.lru_cache` on a method — the cache key includes `self`, so the cache holds a reference to every instance it saw until `<Class>.<method>.cache_clear()`; ruff rule B019 flags it.
- **[json]** `json.dump(obj, file, ensure_ascii=False, indent=2)` — writes non-ASCII characters unescaped; a value that is not JSON-serializable raises `TypeError` after part of the file is written.
- **[json]** `json.load(file)` — invalid JSON raises `json.JSONDecodeError`, a subclass of `ValueError`.

## Libraries

- Runtime: Python standard library only; `requires-python = ">=3.8"`.
- Build backend: `uv_build` `>=0.9.0,<0.14`; the wheel ships `py.typed`.
- Development group: `mypy>=1.14`, `pytest>=8.3`, `pytest-cov>=5.0`, `ruff>=0.15`.

## Developer instructions

- Clone: `git clone https://github.com/samhsu-dev/cpg2py.git && cd cpg2py`.
- `uv sync` — creates `.venv` with the package and the development group.
- `uv run ruff format --check` — checks the format of Python files and of Python code blocks in `README.md` and `docs/*.md`; `uv run ruff format` rewrites them.
- `uv run ruff check` — lint rules `E`, `W`, `F`, `I`, `N`, `UP`, `B`, `C4`, `SIM`, `PLC2701`; line length 88, docstring and comment length 72.
- `uv run mypy` — strict mode over `src`.
- `uv run pytest --cov` — runs `tests/` with coverage; warnings fail a test, except `DeprecationWarning`.
- Every module starts with `from __future__ import annotations`: annotations use `X | None` and built-in generics, which Python 3.8 accepts only as strings.
- Public names are re-exported from `cpg2py/__init__.py` and listed in its `__all__`; modules and packages with a leading underscore are private.

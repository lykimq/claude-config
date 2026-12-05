---
paths:
  - "**/*.py"
  - "**/pyproject.toml"
---

# Python

Toolchain:
- uv for environments and running (`uv run`), with dependencies in `pyproject.toml` (PEP 621) and the lock file committed.
- ruff for linting and the formatter the project configures (`ruff format` if it configures none); basedpyright (or mypy --strict) for types. Configure them in `pyproject.toml`.
- pytest for tests.

Layout:
- `src/<package>/` for a library or tool (or a flat package if the project already uses one), `tests/` mirroring the package, scripts as console entry points or under `scripts/`.
- No logic at import time; scripts guard with `if __name__ == "__main__":`.

Style:
- PEP 8 as enforced by ruff; type hints on every public function and on module-level data.
- Prefer `dataclass(frozen=True)` or `NamedTuple` for records, `Enum` or `Literal` for fixed choices, `pathlib.Path` for paths, f-strings for text.
- No mutable default arguments. No bare `except`; catch the exception you expect.
- Libraries log with `logging`; only command-line entry points print.
- Docstrings follow PEP 257: one summary line, then the reason or source if not obvious. No Args/Returns blocks that repeat the signature.

Performance:
- Vectorise numeric loops with NumPy; use sets and dicts for membership and lookup; generators for large streams.
- Profile (cProfile, py-spy) before optimising.

Tests:
- Plain `assert`, fixtures only for shared setup, `pytest.mark.parametrize` for the same check over known cases, `pytest.approx` for floats with a stated tolerance.

Figure scripts (matplotlib):
- One shared style module (colours, rcParams, output folder, DPI, a `save` helper) imported by every figure script.
- Helpers for what every figure repeats: axis setup, reference lines, filtering one curve, arrows and markers.
- One function per figure, starting with its runs, panels and parameters; its docstring says what the figure shows. Captions live in the documents, not in the code.
- Render every figure before and after a refactor and compare the images pixel by pixel; the refactor is done when nothing differs.


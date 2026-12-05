---
paths:
  - "**/*.rs"
  - "**/Cargo.toml"
---

# Rust

Toolchain:
- cargo with the current stable edition; `cargo fmt`, `cargo clippy --all-targets -- -D warnings`, `cargo test`. `Cargo.lock` is committed for binaries.
- A workspace (`[workspace]` in the root `Cargo.toml`) when there is more than one crate.

Layout:
- `src/lib.rs` holds the logic, `src/main.rs` or `src/bin/` only parse arguments and call it.
- Unit tests in a `#[cfg(test)] mod tests` at the bottom of the same file; integration tests in `tests/`; benchmarks in `benches/` (criterion); examples in `examples/`.
- Modules follow the file tree (`foo.rs` with `foo/`), not `mod.rs` in new code.

Style:
- Errors are values: `Result` with a `thiserror` enum in libraries, `anyhow` in binaries. No `unwrap` or `expect` in library code unless the invariant is proven, and then `expect` says which invariant.
- Borrow before cloning; take `&str`, `&[T]` or `impl AsRef` in arguments; return owned values.
- Iterators over index loops; `match` over chains of `if let`; exhaustive matches on your own enums so new variants are caught by the compiler.
- Newtypes for units and ids. `pub` only what callers need; `pub(crate)` otherwise.
- `unsafe` only with a `// SAFETY:` comment stating why it holds.
- `///` docs on public items, with `# Errors` and `# Panics` sections where they apply. Doc examples only where they show real use.

Performance:
- Avoid allocation in hot loops; reuse buffers; `Vec::with_capacity` when the size is known.
- Measure with criterion or `cargo flamegraph` before optimising; build benchmarks in release.

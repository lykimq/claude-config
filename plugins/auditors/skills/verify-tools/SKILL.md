---
name: verify-tools
description: The one list of tools per language (Python, Rust, OCaml, Kotlin) for profiling, benchmarks, property tests, proofs, mutation testing, dead code, coverage, fuzzing and size, with the rules for using them. Use when choosing such a tool, for example when speeding up, shrinking or hardening code, or in a performance or test audit.
---

# Tools for speed, size and test strength

Used by the skills and agents that profile, shrink, test or audit code<!-- plugin-only --> (speedup, shrink, harden, verify-change, and the agents `perf-auditor`, `invariant-finder`, `code-auditor` and `test-auditor` of this plugin)<!-- /plugin-only -->. This is the one list of these tools; other files point here.

| Job | Python | Rust | OCaml | Kotlin (Android) |
| :--- | :--- | :--- | :--- | :--- |
| Profile | `py-spy record`, `cProfile` | `cargo flamegraph`, `perf` | `perf`, `landmarks` | Android Studio profiler, Perfetto trace |
| Benchmark | `pytest-benchmark`, `hyperfine` for a CLI | criterion in `benches/` | `core_bench` | Jetpack Microbenchmark, Macrobenchmark |
| Property tests | Hypothesis | proptest | QCheck | kotest-property (or jqwik on the JVM) |
| Proof or bounded check | CrossHair on functions with contracts | Kani (bounded model checking), Miri for UB | none practical; Why3 or Coq only when asked | none; property tests only |
| Mutation testing | mutmut | cargo-mutants | mutaml | Pitest (gradle-pitest-plugin) |
| Dead code | `vulture`, `ruff` F401/F841 | rustc warnings, `cargo machete` | dune warnings 26, 27, 32-39 | detekt `UnusedPrivate*`, Android lint `UnusedResources` |
| Coverage | `pytest-cov` | `cargo llvm-cov` | bisect_ppx | Kover or JaCoCo |
| Fuzzing | atheris | cargo-fuzz | crowbar | Jazzer |
| Size | `tokei`, else `git ls-files \| xargs wc -l` | same | same | same |

Use:
- A tool that is not installed is reported as a gap. Adding a tool to a project (a dev dependency, a Gradle plugin) or downloading it with `uvx` or `cargo install` needs the user's OK each time, because it adds a dependency or uses the network.
- A proof result names the tool and its bounds (Kani unwind depth, CrossHair `--per_condition_timeout`). Without a prover the result is "held for N generated cases", never "proved".
- Property tests fix their seed or use the library's database (Hypothesis `derandomize` in CI, proptest regressions file) so a failure replays.
- Benchmarks run in release mode on a realistic input size, at least 5 runs; report median and spread.
- Mutation testing runs on the critical modules only; a whole-project run can take hours.

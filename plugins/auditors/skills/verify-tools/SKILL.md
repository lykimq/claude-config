---
name: verify-tools
description: The one list of tools per language (Python, Rust, OCaml, Kotlin, TypeScript/JavaScript, Go, Java) for project checks, duplication, complexity, profiling, benchmarks, property tests, proofs, mutation testing, dead code, coverage, fuzzing and size, with the rules for using them. Use when choosing such a tool, for example when speeding up, shrinking or hardening code, or in a performance or test audit.
---

# Tools for speed, size and test strength

Used by the skills and agents that profile, shrink, test or audit code<!-- plugin-only --> (speedup, shrink, harden, verify-change, and the agents `perf-auditor`, `invariant-finder`, `code-auditor` and `test-auditor` of this plugin)<!-- /plugin-only -->. This is the one list of these tools; other files point here.

| Job | Python | Rust | OCaml | Kotlin (Android) |
| :--- | :--- | :--- | :--- | :--- |
| Format, lint, types, tests | `ruff format --check`, `ruff check`, `basedpyright` (or `mypy --strict`), `pytest -q` | `cargo fmt --check`, `cargo clippy --all-targets -- -D warnings`, `cargo test` | `dune build @fmt`, `dune build`, `dune runtest` | Gradle tasks `lintDebug testDebugUnitTest assembleDebug`; `ktlintCheck` or detekt only if the project configures them |
| Duplication | `npx jscpd <path>` | `npx jscpd <path>` | `npx jscpd <path>` | `npx jscpd <path>` |
| Complexity | `radon cc -s -n C <path>` | `cargo clippy -- -W clippy::cognitive_complexity` | none | detekt `CyclomaticComplexMethod` |
| Profile | `py-spy record`, `cProfile` | `cargo flamegraph`, `perf` | `perf`, `landmarks` | Android Studio profiler, Perfetto trace |
| Benchmark | `pytest-benchmark`, `hyperfine` for a CLI | criterion in `benches/` | `core_bench` | Jetpack Microbenchmark, Macrobenchmark |
| Property tests | Hypothesis | proptest | QCheck | kotest-property (or jqwik on the JVM) |
| Proof or bounded check | CrossHair on functions with contracts | Kani (bounded model checking), Miri for UB | none practical; Why3 or Coq only when asked | none; property tests only |
| Mutation testing | mutmut | cargo-mutants | mutaml | Pitest (gradle-pitest-plugin) |
| Dead code | `vulture`, `ruff` F401/F841 | rustc warnings, `cargo machete` | dune warnings 26, 27, 32-39 | detekt `UnusedPrivate*`, Android lint `UnusedResources` |
| Coverage | `pytest-cov` | `cargo llvm-cov` | bisect_ppx | Kover or JaCoCo |
| Fuzzing | atheris | cargo-fuzz | crowbar | Jazzer |
| Size | `tokei`, else `git ls-files \| xargs wc -l` | same | same | same |

| Job | TypeScript / JavaScript | Go | Java |
| :--- | :--- | :--- | :--- |
| Format, lint, types, tests | `prettier --check .`, `eslint .`, `tsc --noEmit`, the project's `vitest run` or `jest` | `gofmt -l .`, `go vet ./...`, `staticcheck ./...`, `go test ./...` | `spotlessCheck` (Gradle) or `mvn spotless:check`, `gradle compileJava` or `mvn compile` (with Error Prone if the build configures it), `gradle test` or `mvn test` |
| Duplication | `npx jscpd <path>` | `npx jscpd <path>`, `dupl` | `npx jscpd <path>`, PMD CPD |
| Complexity | ESLint rule `complexity` | `gocyclo`, `gocognit` | PMD rule `CyclomaticComplexity` |
| Profile | `node --cpu-prof`, `npx 0x <script>` | `go test -cpuprofile cpu.out`, then `go tool pprof` | async-profiler, JDK Flight Recorder |
| Benchmark | tinybench, `hyperfine` for a CLI | `go test -bench=.` | JMH |
| Property tests | fast-check | rapid (`pgregory.net/rapid`) | jqwik |
| Proof or bounded check | none; property tests only | none; property tests only | none; property tests only |
| Mutation testing | `npx stryker run` | `gremlins unleash` | Pitest: `mvn test-compile org.pitest:pitest-maven:mutationCoverage` or `gradle pitest` |
| Dead code | `npx knip`, `tsc --noUnusedLocals --noEmit` | `deadcode ./...`, `staticcheck` U1000 | PMD rules `UnusedPrivateMethod`, `UnusedPrivateField`, `UnusedLocalVariable` |
| Coverage | `npx c8 <test command>` or `vitest run --coverage` | `go test -cover ./...` | JaCoCo |
| Fuzzing | Jazzer.js | `go test -fuzz=<FuzzName>` | Jazzer |
| Size | as above | as above | as above |

For any other language, use the project's own commands for each job and report the rows that have none as gaps.

Use:
- A tool that is not installed is reported as a gap. Adding a tool to a project (a dev dependency, a Gradle plugin) or downloading it with `uvx`, `npx`, `go install` or `cargo install` needs the user's OK each time, because it adds a dependency or uses the network.
- A proof result names the tool and its bounds (Kani unwind depth, CrossHair `--per_condition_timeout`). Without a prover the result is "held for N generated cases", never "proved".
- Property tests fix their seed or use the library's database (Hypothesis `derandomize` in CI, proptest regressions file) so a failure replays.
- Benchmarks run in release mode on a realistic input size, at least 5 runs; report median and spread.
- Mutation testing runs on the critical modules only; a whole-project run can take hours.

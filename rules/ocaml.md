---
paths:
  - "**/*.ml"
  - "**/*.mli"
  - "**/dune"
  - "**/dune-project"
  - "**/*.opam"
---

# OCaml

Toolchain:
- opam with a project switch or lock file; dune for building; `dune-project` generates the `.opam` file.
- ocamlformat with a committed `.ocamlformat` (version pinned); `dune build @fmt` and `dune runtest` must pass.
- Warnings are errors in the dev profile.

Layout:
- `bin/` for executables, `lib/` for the library, `test/` for tests, each with its own `dune` file.
- Every module in `lib/` has an `.mli`. The interface documents the module with `(** *)` comments; the `.ml` keeps only comments on how and why.

Style:
- Abstract types in interfaces; expose constructors only when callers need to match on them.
- `result` or `option` for failures callers are expected to handle; exceptions for programming errors and truly exceptional cases.
- Exhaustive pattern matches with no wildcard on your own variants, so the compiler flags new cases.
- Use one standard library consistently (Stdlib, or Base/Core if the project uses them).
- Labelled arguments where two arguments share a type. No `Obj.magic`.
- Tail recursion or `List.rev`-based accumulation for lists that can be long; `Array` or `Bigarray` for numeric work; `Hashtbl` or `Map` chosen by whether persistence is needed.

Tests:
- Alcotest for checks against known values; ppx_expect for output-shaped results; QCheck for properties where an invariant is clearer than examples.

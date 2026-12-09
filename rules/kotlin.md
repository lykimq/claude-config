---
paths:
  - "**/*.kt"
  - "**/*.kts"
---

# Kotlin (Android)

Toolchain:
- Gradle wrapper (`./gradlew`) with dependencies in the version catalog `gradle/libs.versions.toml`.
- Checks: `./gradlew lintDebug testDebugUnitTest assembleDebug`. Run the narrowest task that proves the change first, for example `testDebugUnitTest --tests <class>`.
- Any other gradle task, such as `connectedDebugAndroidTest`: `make gradle ARGS="<tasks>"` when the project's Makefile has that target, because it sets `JAVA_HOME` and `ANDROID_HOME`; otherwise `./gradlew` with both exported.
- Use ktlint or detekt only if the project configures it. Adding one is a dependency change: ask first.

Style:
- Kotlin official coding conventions; match the file's formatting.
- `val` over `var`; `data class` for records; `sealed interface` for fixed choices, with `when` exhaustive and no `else` that hides a new case.
- No `!!`. Handle null explicitly, or fail with `requireNotNull(x) { "..." }` and `check` messages that name the value.
- Keep the package layout of the project (for example one package per layer: domain, data, ui); a new class goes in the layer it belongs to.
- KDoc is one short line, like any other docstring (see `code.md`).

Coroutines and Flow:
- Structured concurrency; no `GlobalScope`. Inject dispatchers so tests can replace them.
- A `suspend` function does not block a thread. Repositories expose `Flow`; ViewModels expose `StateFlow`.
- Catch the exception you expect; never swallow `CancellationException`.

Compose:
- A composable takes state and lambdas and holds no business logic (state hoisting). The ViewModel owns the state.
- No side effects in composition: use `LaunchedEffect` with explicit keys.

Tests:
- JUnit4 with `kotlinx-coroutines-test`, MockWebServer for HTTP, `room-testing` for Room. Test behaviour, not the implementation.
- A UI change is also checked by running the app (see the run command in the project's CLAUDE.md).

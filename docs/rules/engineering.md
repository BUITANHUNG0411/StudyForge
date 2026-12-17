# Engineering

- Extend the existing in-process pipeline. Pass plain data between stages. Keep Qt imports in the desktop layer. Preserve CLI invocation, exit semantics, run artifacts and existing readable block lists when extending an interface. Cover existing callers and older valid data with regression fixtures.
- Implement the smallest change that satisfies the task. Introduce a dependency only for an identified requirement. Document installation, supported versions and a reproducible check. Keep platform-dependent discovery at the boundary.
- Give pipeline events stable kinds and documented payloads. Include stage, attempt and run/output identity where relevant. Emit the checked master prompt immediately, retain ordered diagnostics, and emit exactly one terminal outcome. Keep console/log output usable independently of callbacks.
- Return actionable failures with stage, first cause and log location where available. Distinguish recoverable diagram degradation from invalid input or failed validation. Preserve diagnostics on exceptions and timeouts. Never silently swallow an exception.
- Use UTF-8 explicitly for lesson and generated text. Test Vietnamese including combining marks. Preserve code whitespace, allowing only the documented newline normalization.
- Allocate distinct run directories even on rapid retries. Close files, workers and subprocess trees on every exit. Publish a successful PDF only after all mandatory checks pass. Test failure followed by another run.

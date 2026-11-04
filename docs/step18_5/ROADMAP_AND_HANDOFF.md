# Step 18.5 — Next work, validation and handoff

## Latest accepted checkpoint

As of **2026-11-04**, user-reported Windows results: **123 focused passed**, **3,784 full-suite passed**, **17 skipped**, no failures reported, **15 offline journal entries / 0 unresolved**. **I3F** passed locally on Windows, including read-only lifecycle fault tests. **Its four source/test files are now committed byte-for-byte to GitHub `main` in `9254d3f`**. The user-run Windows validation and repository source-sync are distinct, completed checkpoints. All tests are offline; none independently attests Studio identity or proves an atomic crash fence.

## Immediate next engineering tasks (not automatically authorized)

1. **I3F passed local Windows tests:** preserve the deterministic, source-free lifecycle fault model and the synthetic I3E integration tests. They test simulated process interruption, not a real kill fence.
2. **I3F repository gap resolved:** four exact, previously validated I3F sources/tests were reviewed and synchronized to `main` in commit `9254d3f`, with Git blob hashes verified. A future **I3G** can produce an inert, source-free fault coverage/evidence report, but must remain a separate reviewed scope (not command delivery or a Studio writer).
3. **Do not connect commands yet:** shadow v2 remains idle-only; both the listener and Luau plugin are off by default. Any move from observation to delivery must be a **new, separately reviewed** transport protocol with no silent v1 fallback.
4. **Address the true crash-to-write race explicitly:** define what could make an editor update atomically conditional on an authority/fence at mutation time. If no Roblox platform facility can guarantee it, retain `unknown`/quarantine semantics and document the limitation, rather than claiming a solved race.
5. **Only after independent review:** consider a connection-only disposable Studio experiment with explicit approval. Do not run a writer, create a journal transaction, install a plugin or alter H2.2 in the course of ordinary offline model work.

## Reproducible Windows read-only checks

From `C:\Users\Admin\Documents\RobloxAI\server` using the configured `rpy` PowerShell helper:

```powershell
rpy -m pytest -q tests/test_scoped_v2_lifecycle_fault_model.py tests/test_scoped_v2_lifecycle_fault_injection.py tests/test_step18_5i3f_static_guard.py
rpy -m pytest -q
.\RobloxAI-Python.ps1 -Action status -Target A
.\RobloxAI-Python.ps1 -Action audit
rpy .\try_scoped_v2_shadow.py
```

Expected *behavior*, not a guaranteed count: offline tests pass, journal has no unresolved entry, no managed worker unexpectedly active, and the last command displays `DISABLED. No listening socket, queue, Studio or writes.`

**Do not** invoke `--serve-shadow` or any writer, `--queue`, recovery finalization, plugin installation, or process termination as part of routine reference verification.

I3C has also passed its dedicated Windows test run (75 focused / 3,538 full-suite). To rerun its separate gate:

```powershell
rpy -m pytest -q tests/test_scoped_v2_shadow_binding.py tests/test_step18_5i3c_static_guard.py
```

The read-only source guard pins Lua to LF-normalized SHA-256:

```text
H2.2 = 40ba47d6543fbb041fa235b88d283566c1354e95bf87978faaaeee4c50ca79c6
```

If results differ, inspect changes and preserve journal quarantine; do not silently update hashes to make tests pass.

## Rules for later GitHub documentation updates

- Record the **commit SHA** and real current code paths, not assumptions from earlier chats.
- Attribute test counts correctly: user-run Windows pytest vs CI vs local isolated candidate tests.
- Distinguish accepted offline stages from code-present/unvalidated stages, and from any future *supervised live* results.
- Update the checkpoint table in [Validation history](VALIDATION_HISTORY.md), then the current status in [README](README.md).
- Keep all personal local paths, bearer credentials, full source bodies, live transaction logs, private policy receipts and backups out of the repository.
- Do not erase the earlier limitations just because a later test passes. In particular: **the last-probe-to-`UpdateSourceAsync` race and independent Studio identity remain open**.

## Reference links (within this repository)

- [Architecture/security](SECURITY_AND_ARCHITECTURE.md)
- [Historical test and incident evidence](VALIDATION_HISTORY.md)
- [Stage index](README.md)
- [Main repository README](../../README.md)

This reference is a **snapshot**, not a substitute for the project code, Git history, or a fresh offline journal audit.

# V2 design/reference Windows acceptance

Evidence received 5 November 2026, Asia/Riyadh. Developer reported:

```text
121 passed in 1.73s
4084 passed, 18 skipped in 93.28s (0:01:33)
```

These are user-run Windows results, not CI or an assistant rerun. Total: 4,102 cases, matching the local hotfixed suite. The setup/teardown error caused by an oversized automatic test ID is resolved. Individual skipped test reasons were not supplied.

The design/reference and Windows test hotfix are accepted within their offline scope. Current GitHub baseline was checked at `37d40c1d7967bee0d5ca4c46206769408c6efa35`, including the exact hotfixed test. The previously supplied design diagnostic matched SHA-256 `42f22f7071a2fb85520e3eb495173d04df7c0dab59bd026c6cbc0feea955c191`; no new post-hotfix diagnostic output is inferred from pytest alone.

This is not acceptance of live command delivery, Studio identity, an atomic external-authority fence or the newly delivered command-free prototype. The latter has its own candidate/Windows validation gate. General/model/production mutation remains disabled and the broader Step 18 stays open.

# Command-free prototype Windows acceptance

Evidence received 5 November 2026, Asia/Riyadh. Developer-reported output:

```text
65 passed, 1 skipped in 8.99s
4149 passed, 19 skipped in 116.06s (0:01:56)
```

Focused total: 66; full total: 4,168, matching the preceding local candidate. Individual skip reasons were not supplied, so this record does not label them as verified platform-specific exclusions. The reported synthetic self-test passed three authenticated requests and observed restart quarantine. It reported a temporary synthetic journal write, no Studio connection, no command/lease/mutation authority, no independent identity and no atomic fence.

The command-free prototype is accepted in that synthetic scope. GitHub was subsequently inspected at `b7cb5a434dcaede69468f6506d9194a79707233d`, containing the expected prototype files. These are developer-run Windows results and a source inspection, not GitHub CI or independent Studio testing.

The new host-binding/correlation candidate has a separate pending acceptance gate. The broader Step 18 remains open. No fresh audit of private/legacy journals is inferred from this synthetic result.

# Host binding/correlation Windows acceptance

Evidence received 5 November 2026, Asia/Riyadh. Developer-reported commands:

```powershell
rpy -m pytest -q tests/test_v2_host_binding.py tests/test_v2_host_binding_http.py tests/test_v2_session_prototype.py tests/test_v2_session_prototype_http.py
rpy -m pytest -q
rpy .\try_v2_host_binding.py --self-test
```

Reported results: **110 passed / 1 skipped in 7.23s**, then **4,194 passed / 19 skipped in 102.62s**. Full total **4,213** matches the preceding Linux candidate. Individual skip reasons were not supplied. The self-test reports host snapshot checked, durable context correlated, disconnect revoked and restart quarantine observed. It explicitly reports a synthetic peer and host state, a temporary synthetic journal, no Studio connection, no commands, no lease, no independent attestation and no atomic crash fence.

GitHub `main` was inspected at `0d3253e006c577f5d732f78515d2d48b4c4327b6` (`RobloxAI_V2_Host_Binding_Correlation_v0.1`). All ten repository payload files match the preceding delivery. This records acceptance of that bounded synthetic scope, not native Studio acceptance or GitHub CI. No new private/legacy audit is inferred.

The next connection-only peer candidate has its own pending Windows and Studio gates. Broader Step 18 remains open.

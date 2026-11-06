# Concrete acceptance gates for the proposed v2 work

## Gate A — this delivered design and reference

Run the new focused tests and full repository regression on Windows, then the new fixed-example diagnostic and the accepted I command. Verify the original I report digest is unchanged. Review exact message shapes, public golden binding vectors, no-live flags and the fact that sources remain inert fixture strings. Record test counts, skipped reasons where relevant, source commit and report hashes.

Completion of Gate A accepts this **design/reference stage only**. No Studio setup, managed-process stop, new journal or source change is part of Gate A.

## Gate B — next bounded implementation: command-free host/session prototype

Implement a separate default-disabled transport with actual HTTP tests against synthetic peers and a dedicated private journal format/migration design. Keep it command-free and exclude source editor APIs. Port 8769 is proposed; any bind conflict must fail.

Required tests:

| Group | Concrete pass criterion |
| --- | --- |
| Handshake | Wrong/reused token or challenge, mismatched nonce/context and unknown versions rejected; rotations invalidate stale credentials |
| Request serialization | Concurrent poll/probe/result operations cannot consume duplicate/gapped sequences; at most one in-flight request per plugin session |
| Protocol isolation | v1, shadow, I3A design and proposal literals cannot reach a live delivery path; no automatic fallback |
| Framing/resource bounds | Duplicate headers/keys, wrong host/origin, query strings, encoding tricks, truncated/oversized/slow bodies and many connections remain bounded and fail closed |
| Private state | Caller cannot create a trusted capability by submitting IDs/approval booleans; contexts are resolved from host-owned records |
| Journal fault injection | Termination at every durable-intent/response boundary yields conservative restart quarantine; lock release alone cannot reopen a target |
| Correlation | Every context/offer ID/hash/sequence/challenge mismatch rejected, including result outcome/hash contradictions |
| No external effects | No Studio connection, editor mutation, model-triggered action or real managed-worker termination occurs in these fake-peer tests |

Gate B may accept actual host/session/durability behavior. It still cannot accept editor semantics or independent identity.

## Gate C — reviewed connection-only Studio candidate

Prepare a concrete separately reviewed plugin package with fingerprinted Luau and cross-language golden-vector checks. Keep mutation APIs absent. Verify clean load in a disposable place, address permission denial/revocation, context invalidation on reload/replace, simultaneous request handling and default-disabled behavior. Confirm no old scoped writer candidate is active before any later mutation candidate is considered.

Required evidence includes real Luau load outcome, plugin fingerprint, protocol version, connection-only observed behavior and explicit no-mutation status. Python tests and a generated Lua file are not substitutes for this evidence. This stage does not install or run that plugin.

## Gate D — separately reviewed disposable mutation candidate

Before preparing the actual experiment, decide whether a narrow trusted-local-machine laboratory run is acceptable with the documented identity and post-probe crash limitations. The strict production gate remains blocked. This decision must apply to a concrete reviewed implementation/test plan; it is not an additional blanket permission request in the present stage.

The future concrete plan must identify the exact A/B ModuleScript fixtures, baseline/proposed public fixture bytes and hashes, isolated place, intended plugin, actual managed worker identity, private lock/backup/journal roots, exact single transaction and a read-only recovery path. Default-deny policy must be observed before any opt-in. No arbitrary source, targets, model-controlled writes or automatic retries.

| Exercise | Expected evidence; insufficient substitutes |
| --- | --- |
| Apply and restore as separate reviewed runs | Full human plan/action/Studio review, durable backup/intent, one editor call, plugin result and separate fresh readback for each. A result hash alone is insufficient. |
| Conflict before approval and during callback retries | Newer baseline/object/context is preserved; callback denies; no silent source renewal |
| Duplicate names, moved/replaced target, wrong class | Unique exact object resolution fails; no mutation to a substitute instance |
| Disconnect, reload, epoch replacement and lease/deadline expiry | Pending UI invalidates when detected; stale approval cannot be reused; no deadline extension |
| Long probe response and Studio stall | Round-trip time is charged to the lease and original receipt deadline; a late reply cannot restart authority |
| Single approved editor call with callback retries | Each invocation rechecks conditions; callback 17 denies; no second human-approval consumption |
| Worker interruption at reviewed boundaries | Preserve uncertainty/target quarantine; record what actually happened. Do not describe the experiment as an atomic kill fence. |
| Lost result/ack and baseline readback | No automatic retry or inferred nondelivery; observation and human recovery remain separate |

Real process interruption, when a later plan calls for it, must use the existing managed-worker identity safeguards and explicit transaction-specific operator control. Do not terminate launchers, unrelated Python, Studio or Ollama by a sample PID. No interruption command is supplied here.

## Gate E — production decision

A lab success record does not satisfy independent identity, adversarial local-process trust or external atomic-fence requirements. Keep the broad Step 18 open until its actual action-policy/dependency/authorization, source-scope, durable recovery and accepted transport criteria are implemented and validated under a defensible stated trust model. Explicitly distinguish assumptions from proven behavior. Steps 19+ are not unlocked by this design report.

## Evidence template

For each future gate record: exact source commit and plugin fingerprint; platform/runtime; actual focused/full results and skip reasons; protocol literal and default mode; target scope and fixture hashes; source-free transaction correlation; whether Studio/HTTP/editor actually ran; journal uncertainty/readback interpretation; residual limitations; accepted scope. Keep raw secrets, source backups and private incident logs out of repository artifacts.

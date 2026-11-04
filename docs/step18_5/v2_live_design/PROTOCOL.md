# Proposed v2 exchange — normative design

## Status, channel and framing

The reference validates `robloxai-scoped-cas-lab-v2-proposal-1` only. It has no sockets or routes. All frames require `design_only: true` and `commands_enabled: false`. A later live version requires new implementation/review; changing those booleans cannot enable these tools.

Future channel proposal: IPv4 `127.0.0.1`, dedicated port **8769**, with explicit opt-in and no port substitution. Existing Bridge 8765, scoped v1 8767 and idle shadow 8768 stay separate. This is a proposed allocation, not a check that the port is free. A bind conflict must fail without selecting a different endpoint.

Future HTTP requirements: plugin-initiated POST only; exact Host and Content-Type; reject Origin/Referer, query strings, transfer/content encodings and duplicate framing/auth headers; no redirects, CORS or arbitrary callback URLs. Bound request body, connection/read deadlines, concurrent handlers and pending work. A frame is at most 65,536 UTF-8 bytes. Reject duplicate JSON keys, invalid UTF-8, nonfinite numbers, nested objects/arrays, missing/extra fields and unknown versions/types. Sources each fit 4,096 UTF-8 bytes and contain no NUL. Protocol failure on a session with possible delivery revokes/quarantines it rather than silently skipping a sequence.

Private pairing/session credentials belong only to dedicated headers and private memory; they are never included in the machine contract, fixtures, source-free logs or hashes described here. No HTTP authentication is implemented by the offline decoder. The exact future credential provisioning, rotation and header validation implementation needs its own review and tests.

## Context and field semantics

| Field | Meaning / validation |
| --- | --- |
| `host_epoch` | Fresh canonical UUID4 per host authority process; never restored from an old journal as a live identity |
| `read_binding` | Fresh host-owned UUID4 privately mapped to the current read snapshot; revoked on read-session change/expiry |
| `scoped_epoch` | Fresh UUID4 per accepted scoped session; no epoch wrap/reuse |
| `plugin_nonce` | Plugin-instance UUID4 fixed until reload/re-pair; an authenticated peer claim, not attestation |
| `transaction_id` | New durable transaction UUID4 |
| `request_id` | New logical single-offer request UUID4; never reused to retry an ambiguous write |
| `capability_id` | Identifier of an exact private trusted capability record; not a credential or a permission claim |
| `binding_sha256` | Fingerprint of the full offer material below; not an authenticator |
| `seq` | Exact request sequence 1..1,000,000; response echoes that request; no wrap or gaps |
| `pair_challenge` / `probe_challenge` | Fresh single-use UUID4 correlation challenges; must echo the expected current challenge, never imply identity attestation |
| `claimed_*_id` | Integer 0..2^53-1; zero is retained as unknown/unpublished, not used as a project wildcard |

The four context labels must be distinct. Transaction/request/capability UUIDs must be distinct from each other. UUIDs are lowercase canonical UUID4 strings. Sequence and duration fields are exact integers; booleans and floats are rejected. The four context labels are compared on every post-pair exchange. Future code must also compare the host's private read-snapshot mapping before offer construction and every grant. A peer cannot choose its own trusted mapping.

## Exact message catalogue

The [machine contract](protocol_contract.json) lists every field for each flat object. Common fields: `protocol`, `design_only`, `commands_enabled`, `kind`. Context means all four fields above; offer identity means transaction/request/capability IDs plus binding digest.

| Kind | Direction in future design | Fields in addition to common fields | Meaning |
| --- | --- | --- | --- |
| `hello` | Plugin → host | plugin nonce, pair challenge and three claimed IDs | Pairing request under a private one-use token |
| `paired` | Host → plugin | context and pair challenge | Echo plugin nonce and establish labels; bearer session would be in a private response header |
| `poll` | Plugin → host | context, seq | One serial request for idle/one offered change/revocation |
| `idle` | Host → plugin | context, seq | No offered action; never authorizes a write |
| `offer` | Host → plugin | context, seq, offer identity, exact target/class/source/hash/timing/review fields | One human-review proposal; durable intent must already exist |
| `receipt` | Plugin → host | context, seq, offer identity | Peer claims pending proposal received; not human approval or mutation |
| `probe` | Plugin → host | context, seq, offer identity, probe challenge | Request fresh policy/liveness check for that exact offer |
| `lease` | Host → plugin | context, seq, offer identity, echoed challenge, remaining offer duration | Bounded host grant claim under private session authentication; not a fence |
| `result` | Plugin → host | context, seq, offer identity, outcome, observed digest | Local observation report, not independently attested success |
| `revoke` | Host → plugin | context, seq, offer identity, fixed reason | Invalidate pending display/approval; remote revocation delivery itself is not guaranteed |
| `disconnect` | Plugin → host | context, seq, fixed reason | Close the session; pending uncertainty remains |
| `ack` | Host → plugin | context, seq, offer identity, acknowledged kind | Durable receipt/result recording acknowledgement only |

Synthetic vectors are independent examples with sequence 1. They are **not** a runnable ordered conversation. The reference correlator requires a caller-supplied expected sequence; it does not implement a session counter, authentication or an HTTP route.

The future host issues a fresh public pair challenge alongside its private one-use pairing credential through the reviewed local setup flow. Hello and paired must echo that expected challenge and the plugin nonce; a private host registry consumes the challenge/token once. The offline pairing correlator compares labels only and has no credential/replay registry.

Future route mapping: `/v2/pair` hello→paired; `/v2/poll` poll→idle/offer/revoke; `/v2/receipt` receipt→ack; `/v2/probe` probe→lease/revoke; `/v2/result` result→ack; `/v2/disconnect` disconnect→204/no frame. Generic transport errors use a fixed non-payload error code and are not parseable approval/lease/result frames. No model-callable `/queue`, filesystem path, URL, arbitrary execution or rollback endpoint exists in the design.

All authenticated routes share **one** per-session serialization mechanism and one contiguous sequence counter. Watchdog polls, receipt, pre-approval probe and result cannot race independent counters. Allow only one request in flight from a plugin instance; atomically validate private authentication, context, sequence and transaction state under the host's session lock. Reject replay instead of automatically retrying even if a reply was lost. At most one offer may exist per session; another attempt needs a new reviewed run and fresh session after recovery gates.

## Exact offer and capability binding

Only `scoped_cas` on an exact, uniquely resolved A/B `ModuleScript` is proposed. The fixture header is a scope marker, not a sandbox or a claim that arbitrary text is safe to execute. No fixture is required/executed by the diagnostic.

The host resolves action/plan/preview/policy fingerprints, exact human authorization, project scope, bounded run budget, current read receipt and private backup/journal/lock records from trusted registries. It never accepts `approved: true`, policy receipts or target expansion from the peer/model. Hold the target lock from fresh preflight/backup through readback or durable uncertainty. Revalidate policy/stop/revocation on offer and every probe. If any trusted mapping changes, revoke; no transparent preview or authority renewal after offer intent.

Fingerprint material is the exact ordered list in `binding_fields` of the machine contract. Prefix bytes are ASCII `ROBLOXAI V2 PROPOSAL BINDING V1` followed by NUL. For each named field, append its ASCII field name, NUL, ASCII decimal length of its UTF-8 value, colon, then that value's UTF-8 bytes. Integers use canonical unsigned decimal text. There are no separators beyond those specified and no newline normalization. SHA-256 of all bytes is `binding_sha256`.

The fingerprint includes context, transaction/request/capability labels, exact before/after source strings and digests, target/class/operation, fixed timing/callback bounds and full human confirmation text. It excludes kind/seq because later messages bind the same offer at new request sequences. Synthetic golden fingerprint: `b54cd4e44592169b55534ad31c56e4e8c5836f0934d2a3b7c759b6a5ca1bff97`. A future Luau implementation must pass these same vectors, including UTF-8 byte lengths; neither Python tests nor JSON key order proves that parity.

Before/after digests are lowercase SHA-256 of the exact UTF-8 source; they must differ. Human confirmation is `WRITE ` followed by the first 12 proposed digest characters in uppercase. A matching typed phrase expresses local intent only; the full trusted source/target/fingerprint still must match. Never transmit typed human approval as a boolean authority shortcut.

## Receipt, leases, approval and callback timing

Host durably records offer intent **before writing any response bytes**. The plugin pins the proposal, starts its immutable 150,000 ms local receipt deadline, sends one receipt and waits for its durable acknowledgement. The host separately retains its original offer deadline; neither may be extended by repeated polls or receipt delivery.

Every probe echoes a fresh challenge and exact offer binding. The host checks current authority, lock, journal, read mapping, scope, stop state and unexpired original deadline. It returns a remaining duration, never an absolute timestamp from the host clock. The plugin uses one validated local monotonic clock with suspend/backward/nonfinite behavior explicitly tested in the future implementation.

Let `r` be first local offer receipt time, `s` local probe send, `a` local response receipt, `n` local callback time and `h` the host's remaining offer duration in the grant. Require `r ≤ s ≤ a ≤ n` and:

`n < min(r + 150000, s + 2000, s + h)`.

Equality at expiry is denied. A delayed reply does not start a new lease at arrival. All timestamps in that equation are from the plugin's one local clock; host and plugin clock offsets are never compared. Positive host durations assume correctly functioning clocks, not a platform fence or suspend guarantee.

Show full source/target/hash context and require exact human confirmation once. Make a fresh pre-approval probe and consume that approval before the single editor call. Disable/clear the pending UI immediately on uncertainty. The editor may invoke the callback repeatedly for that one call; each invocation rechecks exact object identity, unique ancestry/name/class, baseline bytes/hash, context, local revocation, original deadline, conservative lease and callback count ≤16. A later callback cannot obtain new human authority or silently renew the deadline.

A callback must not yield; all its checks are local. It returns nil when any check fails. No HTTP call, persistence, retry queue or external-lock round trip belongs inside it. The last local check still precedes editor completion: no atomic host-crash claim is made. All result/receipt/cancellation observations preserve that distinction.

# Studio workflow panel implementation plan

19 November 2026. This is a design checkpoint, not completion evidence.

The panel is a separate local plugin. The accepted conditional source editor
keeps its current source/package; the panel never edits Studio source directly.
It sends a bounded user request, exact current review decisions and stop requests
to an explicitly started loopback-only host. Registered test bodies, executable
paths, model configuration, target scope and operation enablement stay in the
operator's host configuration.

The authenticated panel session binds to the existing editor host epoch,
read session and plugin nonce. Requests use monotonic sequence numbers and strict
JSON framing. A web page cannot use the control listener: no browser Origin,
CORS, GET mutations or public bind address. A lost panel connection requests a
durable stop; the UI distinguishes that request from confirmed worker cleanup.

The visible flow is connection and selected scope, a user request, the fixed
dependency plan, progress, current source diffs and any policy-required review.
Proposed source is labelled proposed; execution requires the existing genuine
plan/action authorization services, backup, conditional source update and fresh
readback. A native test pass has separate case evidence and worker cleanup.
Model text never supplies approvals or success badges. Necessary model questions
go through the current decision inbox and remain untrusted data afterward.

Per-project controls may lower job resource limits within operator-supplied caps
while idle. They cannot enable a new operation/project, weaken review policy,
change tests or reset an existing job's cumulative budget. The UI shows those
fixed policy choices read-only. A new job retires the old execution graph only
after it is idle and has no unresolved edit; retired previews stay unusable.

Acceptance requires strict transport/replay tests, review/stop and graph-retirement
races, deterministic packaging, a native Studio panel demonstration, a complete
local regression pass and exact-head hosted CI. No production game is in scope
for the disposable native demonstration.

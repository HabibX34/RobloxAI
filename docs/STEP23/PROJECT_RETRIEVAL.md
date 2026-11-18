# Step 23 — Source-aware project retrieval

Implemented 18 November 2026. Chat and planning can use bounded current
references with real source IDs, original-text SHA-256 digests and line
ranges. Source observations remain data, not permission to change Studio.

## Knowledge and saved context

```text
/project RelayRacer
/knowledge add C:\Projects\RelayRacer\architecture.md
/knowledge list
/retrieve checkpoints
/plan Inspect the checkpoint architecture
```

Register each absolute local file explicitly. The registry persists only its
project, ID, path and registration time. It does not copy source text into
an index or call an embedding/model service. `/knowledge remove ID` removes
the registration; the file remains an independent source on disk.

Supported files are UTF-8 Markdown, text, Luau/Lua, JSON, TOML and YAML.
Each is limited to 64 KiB. Sensitive filenames, `.env`, unsupported formats,
symlinks, junction/reparse paths and hard-linked files are excluded. A file
changed during a read is refused. No directory is crawled automatically.

Search also reads the selected project's saved memory and a bounded window
of that conversation's project-tagged messages. User/assistant message
origins are distinguished. Other projects, conversations and unassigned
history are not silently mixed in. Planning now uses scoped history and the
valid conversation summary, alongside retrieved references.

## Read-only Studio connection

Use a disposable place for development acceptance and the installed
`RobloxAI_Bridge.lua` plugin:

```text
/project DisposableTest
/studio start
```

Pair the Bridge widget at the displayed port (default 8765), using the
temporary token shown only in your local console. Keep the token local.
Then explicitly select at most three read targets:

```text
/studio hierarchy Workspace 1
/studio script ServerScriptService/RaceService
/studio status
/retrieve spawn
/studio stop
```

Target paths use `/` between segments. Hierarchy depth defaults to one.
Replacing the same target updates its selected depth. No targets are selected
by model output. Switching projects cannot move an existing Studio session
or expand its scope; stop and explicitly start a session for the other project.
Exit closes the owned listener and drops its in-memory pairing state.

Studio sources use fresh, correlated existing Bridge requests, with one
three-second total read deadline. Disconnection, timeout, wrong target/type
or source-digest mismatch yields unavailable data; old source text is never
reused. The existing authenticated read-only handler is retained. A separate
socket adapter disables address/port reuse on Windows and sets exclusive
binding before bind. Linux enables address reuse for closed TCP connections
while keeping port sharing disabled. An active occupied listener is refused
on both platforms.
[Microsoft's socket-option reference](https://learn.microsoft.com/en-us/windows/win32/winsock/so-exclusiveaddruse)
describes the required Windows behavior.
[Linux's socket reference](https://man7.org/linux/man-pages/man7/socket.7.html)
distinguishes address reuse from sharing an active listening port.

The adapter obtains the unchanged handler from an immediately closed,
unserved ephemeral loopback server before creating the exclusive listener.
It does not patch global server classes or alter the ten reviewed connection
source pins. Its private `_httpd` compatibility assumption is covered by
authenticated-route, port-conflict, stop and restart tests.

## Pointers, freshness and limits

Each excerpt supplies a source ID, origin, locator, original-text digest and
line range. File/script digests cover exact UTF-8 text, including original
line endings. Excerpt line endings are normalized. Hierarchy references use
lines in the rendered hierarchy observation; they are not script line numbers.
Peer-reported truncation is retained in that observation.

Every search re-reads its selected sources. In-memory manifests retain only
hashes, for at most 32 project/conversation namespaces. Changed, missing and
unavailable sources are reported. Missing from a bounded snapshot does not
prove deletion or absence from a game. Restart begins with a fresh manifest,
not a persistent text index.

Defaults: 24 registered files, 32 recent message sources, four hits and a
6,000-character rendered context cap. Files/database references are limited
to 64 KiB each. Queries use at most their first 2,000 characters and 16 terms;
the user's actual chat/planning request stays intact. Excerpts use a small
line window and at most 1,200 characters, with clipping reported. These
limits can be reduced through `[retrieval]` settings. ContextManager may omit
the entire retrieval section when higher-priority context consumes its budget.

Common credential assignments, bearer/API tokens and private-key blocks are
redacted before excerpts or new summaries retain them. Original source hashes
still describe original data; a redaction flag distinguishes the excerpt.
This deterministic filter cannot recognize every possible secret. Select
knowledge files accordingly. Original user messages are not rewritten, and
old stored views are not silently migrated into new assertions.

## Trust boundary

Studio observations are labelled `paired_studio_plugin_unverified`.
Pairing does not independently prove a place/process, a durable save, or an
atomic editor authorization fence. No source result enables a writer, grants
approval, resolves an unknown journal, or runs Luau. Model answers can still
misinterpret valid source data; the host supplies the actual reference list
separately, and users can review it directly with `/retrieve`.

The [release trust decision](../STEP18/RELEASE_TRUST_DECISION.md) remains
separate from this read-only feature.

## Validation

Combined retrieval/memory/chat/planning acceptance passed **175 tests** with
ResourceWarning and pytest unraisable-exception warnings treated as errors.
Real socket tests detected and then verified the Windows exclusive-bind fix.
An initially sandboxed hard-link fixture was denied by Windows; the same
test passed with the native filesystem/network test permissions, without
adding a skip.

The [native retrieval/model demonstration](../evidence/2026-11-18/native-retrieval-smoke.json)
passed in the new unsaved local Place1. The installed Bridge returned a fresh
Workspace hierarchy; local `ministral-3:14b` identified `SpawnLocation` and
cited the supplied full source ID and lines 3–6. Estimated total context was
2,145 tokens. Registered-file changes were detected and removed registrations
were not reused. The listener closed afterward. This used public setup
fixtures and is not canonical native-gate acceptance. No game was edited or
published. Full regression and hosted results are retained in the dated
evidence folder and development log.

Final complete Windows regression passed **4,699 tests**, **20 skips** and
**214 subtests in 223.84s** on CPython 3.14.4. The 20 platform/capability
skips match the pre-existing local suite. Hosted matrix results are separate
from this local acceptance and are linked in the dated evidence.

A later repeated hosted run caught a Linux port-restart defect. The adapter
now permits closed-address reuse on Linux and keeps Windows exclusive
binding; active-port sharing remains disabled. The corrected complete local
run passed **4,700 tests / 20 skips / 214 subtests in 224.08s**, including a
new real-kernel socket-policy check. See the dated follow-up evidence for
the original pass, later failure, exact source revision and corrected matrix.

Corrected hosted [run 44339318115](https://github.com/HabibX34/RobloxAI/actions/runs/44339318115)
passed all four Windows/Ubuntu Python 3.11/3.14 jobs: Windows **4,720 passed**,
Ubuntu **4,718 passed / 2 skipped**, and **214 subtests** per job. PR #30 is
merged and Step 23 issue #24 is closed. The release trust choice remains a
separate requirement for the remaining editing/recovery/release work.

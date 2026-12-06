# v0.1.0 release acceptance

**Accepted and published on 20 November 2026.** The user answered **Validate
and publish v0.1.0** to the exact documented scope and publication question.
[Validation record](../evidence/2026-11-20/user-release-validation.json).

[GitHub release v0.1.0](https://github.com/HabibX34/RobloxAI/releases/tag/v0.1.0)
was published at **13:33:19 Asia/Riyadh** (10:33:19 UTC), release ID 452556358.
Annotated tag object `e9128a71c05fd6aa8722891f5f112adb671c1ebc` peels to
the validated commit **`c006a2fc4fa0ce367494de29aa9e7b7b67b545fb`**.
The tag was created without force and was independently read from the remote.
Subsequent acceptance-record changes are documentation only; this release tag
stays on the user-validated candidate.

## Candidate verification

The release's server/plugin/checkout-rule Git objects match fully tested
implementation `3928aeda18f3eb531be322dd736d7b6587b14b31`. The final local
Windows suite passed **4,893 tests / 21 skips / 214 subtests in 274.95s**.
The final 19-file source/package freeze, ten historical pins and accepted editor
package matched afterward. Native evidence covers both approval modes, actual
local-model failed-case repair, installed panel current reviews, second-job Stop,
independent source/UI readback and real source-free audit export.

Both [implementation PR #34](../evidence/2026-11-19/github-panel-audit-hardening-ci.json)
and [documentation PR #35](../evidence/2026-11-20/github-release-documentation-ci.json)
passed all four exact-head hosted jobs. Windows 3.11/3.14 each passed **4,913
tests / 1 skip / 214 subtests**; Ubuntu 3.11/3.14 each passed **4,906 / 8 skips /
214 subtests**. Platform skip reasons and original correction/failure records
remain in the evidence. Fresh hosted runners and fresh native fixture sessions
are separate evidence; no fresh Windows OS installation is claimed.

## Published assets

| Asset | Bytes | SHA-256 |
| --- | ---: | --- |
| RobloxAI_Trusted_Local_Editor.rbxmx | 24,834 | `9ecebc2a087b462623a8587c527e66a0f747362c90ea2bafe9b9abb863a4ab8d` |
| RobloxAI_Workflow_Panel.rbxmx | 19,724 | `e932cc7d284a94f4c1134c65344777bf2f98c339e2f8291ded6f94f47d9b4019` |
| RELEASE_MANIFEST.json | 1,479 | `1e52c5777b9005aa8b6ee761d8a4fe7d4bbe12349e0c15dc41183f912bec3a8b` |
| SHA256SUMS.txt | 289 | `ae68ee4301e6944627e7341c147a46461c5104d32fb086bf4cb6112a737438f0` |

The release was prepared as a draft; GitHub's stored digest and size matched
every asset before publication. After publication, every asset was independently
downloaded and hashed again. [Publication/download receipt](../evidence/2026-11-20/release-publication.json).
At publication on 20 November 2026, the repository was **private**.
It is public as of 6 December 2026. The initial anonymous download correctly
returned 404; authenticated asset downloads then verified all four files.
Credentials were used only in memory for the fixed GitHub API, with a separate
credential-free session for signed GitHub CDN redirects. No credential or signed
download URL was saved in the repository or printed. The publication procedure
did not change visibility; this paragraph records that historical procedure.

Install from the release assets and [the reproducible setup/demo](RELEASE_CANDIDATE.md).
The backend uses a checkout of tag `v0.1.0`; there is no wheel or standalone
executable distribution. Download the actual release assets before applying
their checksum file. The documentation's package-manifest JSON is a structured
snapshot; the released asset bytes and their hashes are authoritative.

## Accepted scope and completion

The accepted v0.1.0 scope includes local chat, memory, summaries/deletion and
source-aware retrieval, plus reviewed edit/test/repair for one selected existing
ModuleScript and operator-registered server cases. Choice A trusts the local
operator, PC, plugins, backend and model server. The source editor's wider
three-script-class boundary retains its separate acceptance evidence.

Bulk scene editing, production publishing, a public backend and player/visual
gameplay QA are outside this release. Independent Studio attestation, an OS
security sandbox, atomic revocation of an already-authorized callback, model
weight attestation and exact billed-token accounting are not claimed. Diagnostic
retention preserves immutable job history and recovery backups; platform logs
and AutoRecovery remain separately managed. These are the limits the user
explicitly validated, not new release-time restrictions.

The [accepted checklist](RELEASE_CANDIDATE.md#acceptance-checklist-and-evidence)
maps all 28 steps to source and observed evidence. Publication and user validation
complete Step 28; the final GitHub closure snapshot is in
[the 20 November evidence index](../evidence/2026-11-20/README.md).

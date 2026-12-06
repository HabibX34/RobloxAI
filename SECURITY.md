# Security policy

## Reporting a vulnerability

Do not put credentials, pairing codes, private game source, conversation data,
databases, recovery backups, or unredacted logs in public issues or pull requests.

Use GitHub's **Report a vulnerability** option in this repository's Security tab
if it is available. If private reporting is unavailable, open an issue asking
the maintainer to arrange a private reporting channel, without technical exploit
details or sensitive attachments. This document does not assert that GitHub
private vulnerability reporting is enabled and does not promise a response time.

Include the affected commit or release, platform and Python version, a minimal
synthetic reproduction, expected and observed behavior, and a redacted impact
description. Reproduce on current `main` or the latest tagged release where
possible. Do not test against another person's Roblox place or data.

## Supported security boundary

RobloxAI v0.1.0 is a local workflow that trusts the operator, PC, installed Studio
plugins, Python backend and local model server. It is not an OS security sandbox
or a public backend. See the [accepted trust decision](docs/STEP18/RELEASE_TRUST_DECISION.md)
and [hardening guide](docs/STEP27/SECURITY_AND_HARDENING.md).

Keep listeners on loopback. Preserve explicit scope, current approvals,
backup-first edits, resource limits and uncertainty/recovery controls. Do not
bypass a blocked or unknown result by deleting journals or starting a replacement
job. Studio identity attestation and atomic revocation of an in-flight edit are
outside the accepted boundary.

## Private data and repository hygiene

Use an absolute private data directory outside Git checkouts. Keep runtime
databases, raw model conversations, private project files, tokens, source backups,
native test records and local AI session data there. Review staged changes before
committing: ignore rules do not remove previously committed data or Git history.

The automated regression suite uses synthetic fixtures. Studio/model acceptance
and dependency vulnerability review are separate checks. Passing tests alone is
not a claim that the repository or its history is free of sensitive information.

# Changelog

## Unreleased

- Update the pinned certifi trust store to 2026.10.19 for
  GHSA-6q48-6c7w-9gw2; application logic and approval controls are unchanged.
- Add security reporting and contribution guidance, with explicit pending license
  status.
- Update setup documentation for public GitHub access and portable example paths.
- Expand ignore rules for private project data, test caches and local AI sessions.
- Stop tracking an empty environment file and generated Python bytecode.
- Sanitize personal home-directory prefixes in selected historical transcripts;
  their test results and original run dates are retained.

## 0.1.0 — 2026-11-20

First integrated release, tagged at
`c006a2fc4fa0ce367494de29aa9e7b7b67b545fb`.

- Persistent local chat, project memory, bounded context and structured proposals.
- Optional local conversation summaries, explicit message deletion and scoped
  source retrieval.
- Authenticated Studio integration and a reviewed edit/test/repair workflow for
  one selected existing ModuleScript with registered server tests.
- Durable approvals, budgets, Stop/recovery controls, source backups and audit
  export under the accepted local trust model.
- Deterministic Local Editor and Workflow panel `.rbxmx` release packages.

See the [original release notes](docs/STEP28/RELEASE_NOTES_v0.1.0.md) and
[acceptance record](docs/STEP28/RELEASE_ACCEPTANCE.md) for capabilities, validation
and limitations. Dated evidence remains a record of those original runs.

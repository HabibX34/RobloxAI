# Local Studio packages

Normal module-workflow setup uses `RobloxAI_Trusted_Local_Editor.rbxmx` and
`RobloxAI_Workflow_Panel.rbxmx`. Copy the packages to the local Roblox Studio
plugin folder and start a fresh Studio window. Compare package SHA-256 values
with the current candidate manifest before use. They start disconnected, with
editing disarmed. The source `.lua` files are maintained alongside deterministic
packaged assets.

The [panel guide](../docs/STEP25/WORKFLOW_PANEL.md) and
[reproducible release demo](../docs/STEP28/RELEASE_CANDIDATE.md) explain explicit
host startup, separate temporary pairing codes, exact selected-scope arming,
current plan/write/test decisions, stop and supported limits. The panel sends
requests to the host; only the trusted editor performs conditional source edits.

`RobloxAI_Bridge.lua` remains the separate read-only chat/retrieval plugin.
Historical CAS/V2/shadow/lab plugins in this folder are development evidence and
are not required for the normal setup. Their ports and protocols can conflict
with a running workflow host. No plugin publishes or saves a production game.

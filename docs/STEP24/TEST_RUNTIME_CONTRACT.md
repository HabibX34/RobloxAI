# Bounded native test runtime — development

19 November 2026. Steps 19, 20 and 24 remain open. This record describes the
next implementation; it does not accept an automatic tester.

## Native findings

Roblox's unit-test skill was consulted before developing ModuleScript tests.
No Jest-Lua, TestEZ, spec or UnitTest framework was found in the disposable
acceptance place. Actual unit tests must run in a server test DataModel;
script-source compilation and simulated API guards are separate evidence.

[Finite watchdog probes](../evidence/2026-11-19/native-test-watchdog-probes.json)
used a separate initially empty unsaved Place1, Studio ID
`2a61c28e-3021-490b-a99e-fc820d1d0e1b`, place/universe 0/0. Every busy loop
had a three-second fallback, so no unbounded loop was attempted.

- A one-second ScriptContext timeout did not interrupt the MCP tool thread.
- Configuring the Server DataModel's timeout interrupted a normal server
  Script. It recorded a false normal-return flag, then the console reported
  `Script timeout: exhausted allowed execution time` at its next operation.
- Configuring the Edit DataModel's timeout before a new Play session did not
  interrupt that session's normal Script; it completed after three seconds.

The probe Script is disabled and the place returned to Edit. The original
cloud game and the four source-editor acceptance fixtures were not used.
These observations do not prove a general plugin test hard stop or apply
automatically to every Studio version or test launch API.

## Platform semantics checked

The [ScriptContext reference](https://create.roblox.com/docs/reference/engine/classes/ScriptContext.md)
describes a PluginSecurity watchdog with a budget between thread resumptions.
Presence or successful invocation of the method does not establish enforcement
in a different DataModel; the native results above show that distinction.

[StudioTestService](https://create.roblox.com/docs/reference/engine/classes/StudioTestService.md)
lets a plugin launch a Run test and receive the server's EndTest result.
That result remains untrusted unless bound to the exact selected code/tests,
current request and trusted runner. An early or missing result cannot pass.

[TestService](https://create.roblox.com/docs/reference/engine/classes/TestService.md)
provides registered test results during playtesting. Its per-test timeout can
stop a yielding callback, while a non-yielding callback is classified when it
finishes; spawned threads can continue. A separate enforceable execution
boundary is therefore needed for the project's general hard-stop criterion.

The official [Studio CLI](https://create.roblox.com/docs/studio/cli) supports
RunScript, a local place file, an output file and optional exit after execution.
Without a place argument it uses an empty baseplate. Bootstrap code has command
bar permissions, so model output must never become that bootstrap script.

## Next worker implementation

Use a controller-owned disposable Studio process for selected ModuleScript
tests. The trusted fixed bootstrap owns setup and result correlation; model
code runs as ordinary game code in the disposable test DataModel. Scope the
module and operator-registered tests by exact source fingerprints. No cloud
place, network API, publish/save action or arbitrary executable is selected
by model JSON.

Establish ownership before execution. On Windows, place the newly created
process in its own kill-on-close Job Object before resuming it. Enforce wall
deadline, cancellation and resource/output limits against that owned job;
never terminate an existing user Studio process. First verify a harmless CLI
bootstrap and ownership before enabling test code or automatic quitting.

Keep scripts, copied source and raw output private outside Git. Accept only
strict bounded results with current request proof, exact code/test hashes,
expected case identities and meaningful pass/fail counts. A model printout,
zero tests, missing/late result, timeout, cancellation or early EndTest cannot
be promoted to success. Recheck the selected editor source before releasing
dependent workflow work. Record exact native evidence separately from fake
processes/peers used in regression tests.

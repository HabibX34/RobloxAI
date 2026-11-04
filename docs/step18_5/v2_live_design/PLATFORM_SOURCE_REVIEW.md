# Official Roblox API review — 5 November 2026

These are source-backed facts from official Roblox documentation and its official source repository. Design conclusions are explicitly labeled as inferences. No SDK/Luau compilation or live Studio experiment was performed in this stage.

| Source | Fact relevant to this design |
| --- | --- |
| [Official ScriptEditorService source](https://github.com/Roblox/creator-docs/blob/main/content/en-us/reference/engine/classes/ScriptEditorService.yaml), `UpdateSourceAsync` | The callback receives current source; editor conflicts can invoke it again; it cannot yield; returning nil cancels the operation. The enclosing call waits for completion/cancellation. |
| [ScriptEditorService reference](https://create.roblox.com/docs/reference/engine/classes/ScriptEditorService) | Exposes editor source access and update methods under plugin security. |
| [HttpService reference](https://create.roblox.com/docs/reference/engine/classes/HttpService) | RequestAsync communicates with a URL using request metadata and returns response data; requests can fail. This design does not replace HTTP failure with proof of nondelivery. |
| [HTTP use in plugins](https://create.roblox.com/docs/cloud-services/http-service#use-in-plugins) | Plugins can contact localhost/127.0.0.1; users control plugin address permissions. Such permission is distinct from source-change authorization. |
| [StudioService GetUserId](https://create.roblox.com/docs/reference/engine/classes/StudioService#GetUserId) | Provides the Studio user's account ID to a plugin. An account value forwarded by a peer remains a peer claim for the Python host. |

**Design inference about callbacks:** a fresh external HTTP round trip cannot be placed inside a callback required not to yield. Rechecking a previously obtained local lease does not make remote authority and editor mutation one atomic transaction. The reviewed API evidence supplies no established external-process fence for this design; this is not a universal claim that no Roblox mechanism could ever exist.

**Design inference about identity:** localhost reachability, a user ID value, matching place/universe labels and challenge echo are insufficient here to independently attest a particular Studio process/place to the host. They remain useful consistency checks under an explicitly trusted local laboratory assumption.

**Validation consequence:** the first future integration may demonstrate protocol continuity and bounded failure behavior. It must not claim independent Studio identity or strict crash-safe atomic execution from those observations. Any product requirement change or supervised residual-risk laboratory decision remains distinct from API reference testing.

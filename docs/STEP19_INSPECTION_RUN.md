# Step 19 inspection run

The read-only run executes registered inspection actions in the proposal's dependency order. It uses the existing trusted executor for each operation and the same manifest checks for step completion. The result contains step evidence references, the stop reason and budget usage. Source and plugin response bodies stay in the executor's in-memory receipts.

A run stops at an open question, an unsupported step, a refused draft or review, a failed read, cancellation or budget exhaustion. A dependent step needs current evidence for its prerequisites. Reads with matching successful receipts can count in the same executor session. Failed actions remain failed for that session. The runner caps each read wait by the remaining run time and checks cancellation after the read returns. Ctrl+C in the demo ends the session and closes the Bridge. The runner uses registered drafts and makes zero model calls. Step 19's model budgeting, grounded replanning, trusted write and test integration, and live acceptance remain open. Step 20 will add durable job state and revalidation on resume.

## Run on Windows

From `server`, start the existing read-only demo.

```powershell
rpy .\try_read_only_executor.py
```

Pair the existing RobloxAI read-only Bridge on port 8765 using the temporary local token. Enter the following in the `trusted-read>` prompt, substituting an existing script's exact path.

```text
run ServerScriptService ServerScriptService/Checkpoint
```

A valid read pair reports `Run status: completed`, `Completed steps: S1, S2` and two reserved actions. If the selected script is missing, the run reports failure at S2 and retains the completed S1 inspection. Use `progress` to inspect completion and `exit` to close the demo. Run the V2 connection lab and this demo separately when both use port 8765.

## Delivery batches for Steps 19–28

| Batch | Deliverable | Gate |
| --- | --- | --- |
| 19 and 20 | Bounded execution, then SQLite job checkpoints using the same step evidence | Keep Step 18 native acceptance on its own track. Connect mutation only after its prerequisites. |
| 21 and 22 | Summary coverage and single-message deletion with invalidation in one storage transaction | Verify restart behavior and prompt exclusion of deleted content together. |
| 23 | Project-isolated retrieval using source pointers and freshness checks | Use the established read and memory boundaries. |
| 24, 25 and 26 | Studio test results, progress and decisions, and audit events using the same run identifiers | Validate each capability with a real end-to-end scenario where available. |
| 27 and 28 | Integrated fault testing, Windows installation and first release acceptance | Close stages against their issue criteria and verify the release candidate as a whole. |

Use focused checks while iterating and a full regression at each delivery boundary. Bundle interdependent files together for one Windows handoff. Keep production behavior gated by the relevant issue criteria. See the [master roadmap](https://github.com/HabibX34/RobloxAI/issues/3), [Step 19](https://github.com/HabibX34/RobloxAI/issues/22) and [Step 20](https://github.com/HabibX34/RobloxAI/issues/23).

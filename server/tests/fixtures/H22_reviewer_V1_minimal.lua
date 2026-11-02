-- ============================================================================
-- ROBLOXAI | SCOPED SOURCE CAS STUDIO LAB - STEP 18.5C PHASE 1
-- File: studio_plugin/RobloxAI_Scoped_CAS_Lab.lua
-- Version: 0.1.0
local PROTOCOL = "robloxai-scoped-cas-lab-v1"
local PORT = 8767
local LOCAL_TIMEOUT = 150
local MAX_SOURCE_BYTES = 4096
local ALLOWED = { RobloxAI_Scoped_Test_A = true, RobloxAI_Scoped_Test_B = true }
local RunService = game:GetService("RunService")
local function safeMode() return not RunService:IsRunning() end
local toggle = toolbar:CreateButton("Scoped CAS Lab", "Show separate disposable scoped source lab", "")
"RobloxAIScopedCASLabV1",
widget.Title = "RobloxAI | Scoped CAS Lab (TEST ONLY)"
local completedSession = false
local function disconnect(message)
    pending = nil
    renderSource("(no pending source)")
end
local function nextSeq()
    seq += 1
    return seq
end
local function guardedUpdate(cmd)
    local conflict = false
    ScriptEditorService:UpdateSourceAsync(target, function(currentSource)
            if not safeMode() or findTarget(cmd.target) ~= target
                or not validSource(currentSource)
                or currentSource ~= cmd.expected_source
                or sha256(currentSource) ~= cmd.expected_sha256 then
                return nil
            end
            return cmd.proposed_source
    end)
    local digest = sha256(after)
    if not conflict and after == cmd.proposed_source then
        return "succeeded", "written", digest
    end
end
approve.MouseButton1Click:Connect(function()
    if busy or pending == nil then return end
    local cmd = pending
    if confirm.Text ~= cmd.studio_confirmation then
        status("BLOCKED: type exact WRITE fingerprint shown above.", true)
        return
    end
    confirm.Text = ""
    pending = nil
    renderSource("(consumed; no pending source)")
    busy = true
    local outcome, code, digest
    if os.clock() - pendingAt > LOCAL_TIMEOUT then
        outcome, code, digest = "blocked", "timeout", nil
    elseif not validCommand(cmd) then
        outcome, code, digest = "blocked", "rejected", nil
    else
        outcome, code, digest = guardedUpdate(cmd)
    end
    report(cmd, outcome, code, digest)
    busy = false
end)

toggle.Click:Connect(function()
end)
task.spawn(function()
    while running do
        task.wait(0.75)
        if connectedSession and pending == nil and not busy and not everReceived then
            local value = post("/poll", { seq = nextSeq() }, false)
                    pending = value
                    pendingAt = os.clock()
                    status("PENDING — NO WRITE YET. Read full source then explicitly approve.", true)
        end
    end
end)

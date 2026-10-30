-- ============================================================================
-- ROBLOXAI | AUTHENTICATED SANDBOX CAS TRANSPORT LAB
-- File: studio_plugin/RobloxAI_CAS_Transport_Lab.lua
-- Version: 0.1.1 (Step 18.3 session-repair hotfix)
-- Purpose: Test a separately paired, authenticated localhost WRITE command
--          on ONE disposable ModuleScript with two fixed source fixtures.
-- WARNING: THIS PLUGIN CAN CHANGE THE FIXED SANDBOX AFTER TWO HUMAN CONSENTS.
--          Install only in a throwaway place. Never replace the read bridge.
-- Safety: no arbitrary source/path, no LLM, no dynamic Lua, no HTTP listener,
--         no automatic retries or rollback, and no saving secrets to disk.
-- ============================================================================

local HttpService = game:GetService("HttpService")
local ScriptEditorService = game:GetService("ScriptEditorService")
local RunService = game:GetService("RunService")

local PROTOCOL = "robloxai-sandbox-cas-v1"
local TARGET = "ServerStorage/RobloxAI_CAS_Sandbox"
local SCRIPT_NAME = "RobloxAI_CAS_Sandbox"
local ORIGINAL_SOURCE = "-- ROBLOXAI CAS LAB TEST ONLY\nreturn { value = 1 }"
local PROPOSED_SOURCE = "-- ROBLOXAI CAS LAB TEST ONLY\nreturn { value = 2 }"
local ORIGINAL_HASH_LITERAL = "5c31b349d24a4f001ee12d64a58e051ec3099a681bd2bcf8977867a55010c362"
local PROPOSED_HASH_LITERAL = "3526537520c51e6ca2f558b21b73633908fa84e75c387d235bfe97c79437b418"
local MAX_SOURCE_BYTES = 65536
local MAX_LOCAL_PENDING_SECONDS = 150
local SERVER_DELIVERED_TTL_SECONDS = 180

-- The old read-only Bridge uses port 8765. This is a DIFFERENT opt-in lab.
local toolbar = plugin:CreateToolbar("RobloxAI CAS Transport Lab")
local toggle = toolbar:CreateButton("Network CAS Lab", "Show the isolated sandbox writer lab", "")
local widgetInfo = DockWidgetPluginGuiInfo.new(Enum.InitialDockState.Right, false, false, 465, 530, 420, 430)
local widget = plugin:CreateDockWidgetPluginGui("RobloxAICASNetworkLabV1", widgetInfo)
widget.Title = "RobloxAI | Authenticated Sandbox CAS Lab"
widget.Enabled = false

local BG = Color3.fromRGB(25, 29, 37)
local TEXT = Color3.fromRGB(240, 245, 252)
local MUTED = Color3.fromRGB(195, 207, 225)
local INPUT = Color3.fromRGB(46, 56, 72)
local BUTTON = Color3.fromRGB(55, 73, 99)
local GREEN = Color3.fromRGB(148, 236, 182)
local AMBER = Color3.fromRGB(255, 192, 122)
local frame = Instance.new("Frame")
frame.Name = "Surface"
frame.Size = UDim2.fromScale(1, 1)
frame.BorderSizePixel = 0
frame.BackgroundColor3 = BG
frame.Parent = widget

local function makeLabel(name, caption, y, h, color)
    local v = Instance.new("TextLabel")
    v.Name = name
    v.BackgroundTransparency = 1
    v.TextColor3 = color or TEXT
    v.TextXAlignment = Enum.TextXAlignment.Left
    v.TextYAlignment = Enum.TextYAlignment.Top
    v.TextWrapped = true
    v.TextSize = 14
    v.Font = Enum.Font.Gotham
    v.Text = caption
    v.Position = UDim2.fromOffset(12, y)
    v.Size = UDim2.new(1, -24, 0, h)
    v.Parent = frame
    return v
end

local function makeTextBox(name, hint, y, h)
    local v = Instance.new("TextBox")
    v.Name = name
    v.BackgroundColor3 = INPUT
    v.BorderSizePixel = 0
    v.TextColor3 = TEXT
    v.PlaceholderColor3 = MUTED
    v.TextXAlignment = Enum.TextXAlignment.Left
    v.TextSize = 15
    v.Font = Enum.Font.Gotham
    v.ClearTextOnFocus = false
    v.Text = ""
    v.PlaceholderText = hint
    v.Size = UDim2.new(1, -24, 0, h)
    v.Position = UDim2.fromOffset(12, y)
    v.Parent = frame
    return v
end

local function makeButton(name, caption, left, y, span)
    local v = Instance.new("TextButton")
    v.Name = name
    v.BackgroundColor3 = BUTTON
    v.TextColor3 = TEXT
    v.BorderSizePixel = 0
    v.TextSize = 15
    v.Font = Enum.Font.Gotham
    v.Text = caption
    v.Size = UDim2.new(span, -15, 0, 36)
    v.Position = UDim2.new(left, 8, 0, y)
    v.Parent = frame
    return v
end

makeLabel("Safety", "DISPOSABLE TEST PLACE ONLY. FIXED TARGET: " .. TARGET .. ".\nSeparate port 8766. One manually approved action per server session.", 8, 56, AMBER)
local portBox = makeTextBox("Port", "Local CAS lab port (8766)", 74, 34)
portBox.Text = "8766"
local tokenBox = makeTextBox("Token", "Temporary pairing token from PowerShell", 114, 34)
local connectButton = makeButton("Connect", "Pair lab plugin", 0, 158, 0.52)
local inspectButton = makeButton("Inspect", "Inspect sandbox", 0.52, 158, 0.48)
makeLabel("ConfirmInstructions", "After a command arrives, type APPLY SANDBOX or RESTORE SANDBOX and click Approve pending. Nothing applies automatically.", 207, 58, MUTED)
local confirmation = makeTextBox("Confirmation", "Exact command confirmation phrase", 267, 36)
local approveButton = makeButton("ApprovePending", "Approve pending (one use)", 0, 312, 0.7)
local disconnectButton = makeButton("Disconnect", "Disconnect", 0.7, 312, 0.3)
local statusLabel = makeLabel("Status", "Idle. Start Python server, then pair. Source is never printed.", 361, 155, MUTED)
statusLabel.Size = UDim2.new(1, -24, 1, -371)

local function status(message, isWarning)
    statusLabel.Text = message
    statusLabel.TextColor3 = if isWarning then AMBER else GREEN
end

local SHA_K = {
    0x428a2f98,0x71374491,0xb5c0fbcf,0xe9b5dba5,0x3956c25b,0x59f111f1,0x923f82a4,0xab1c5ed5,
    0xd807aa98,0x12835b01,0x243185be,0x550c7dc3,0x72be5d74,0x80deb1fe,0x9bdc06a7,0xc19bf174,
    0xe49b69c1,0xefbe4786,0x0fc19dc6,0x240ca1cc,0x2de92c6f,0x4a7484aa,0x5cb0a9dc,0x76f988da,
    0x983e5152,0xa831c66d,0xb00327c8,0xbf597fc7,0xc6e00bf3,0xd5a79147,0x06ca6351,0x14292967,
    0x27b70a85,0x2e1b2138,0x4d2c6dfc,0x53380d13,0x650a7354,0x766a0abb,0x81c2c92e,0x92722c85,
    0xa2bfe8a1,0xa81a664b,0xc24b8b70,0xc76c51a3,0xd192e819,0xd6990624,0xf40e3585,0x106aa070,
    0x19a4c116,0x1e376c08,0x2748774c,0x34b0bcb5,0x391c0cb3,0x4ed8aa4a,0x5b9cca4f,0x682e6ff3,
    0x748f82ee,0x78a5636f,0x84c87814,0x8cc70208,0x90befffa,0xa4506ceb,0xbef9a3f7,0xc67178f2,
}
local MOD32 = 4294967296
local function sha256(value)
    -- Small, conventional SHA-256 implementation for at most 64 KiB.
    -- No dynamic module downloads or model-generated Luau are evaluated.
    local bytes = {}
    for index = 1, #value do bytes[index] = string.byte(value, index) end
    local bitLength = #value * 8
    bytes[#bytes + 1] = 128
    while #bytes % 64 ~= 56 do bytes[#bytes + 1] = 0 end
    for power = 7, 0, -1 do
        bytes[#bytes + 1] = math.floor(bitLength / (256 ^ power)) % 256
    end
    local H = {
        0x6a09e667,0xbb67ae85,0x3c6ef372,0xa54ff53a,
        0x510e527f,0x9b05688c,0x1f83d9ab,0x5be0cd19,
    }
    for chunk = 1, #bytes, 64 do
        local w = {}
        for i = 0, 15 do
            local p = chunk + i * 4
            w[i + 1] = bytes[p] * 16777216 + bytes[p + 1] * 65536
                + bytes[p + 2] * 256 + bytes[p + 3]
        end
        for i = 17, 64 do
            local a, b = w[i - 15], w[i - 2]
            local s0 = bit32.bxor(bit32.rrotate(a, 7), bit32.rrotate(a, 18), bit32.rshift(a, 3))
            local s1 = bit32.bxor(bit32.rrotate(b, 17), bit32.rrotate(b, 19), bit32.rshift(b, 10))
            w[i] = (w[i - 16] + s0 + w[i - 7] + s1) % MOD32
        end
        local a,b,c,d,e,f,g,h = table.unpack(H)
        for i = 1, 64 do
            local big1 = bit32.bxor(bit32.rrotate(e, 6), bit32.rrotate(e, 11), bit32.rrotate(e, 25))
            local choose = bit32.bxor(bit32.band(e, f), bit32.band(bit32.bnot(e), g))
            local t1 = (h + big1 + choose + SHA_K[i] + w[i]) % MOD32
            local big0 = bit32.bxor(bit32.rrotate(a, 2), bit32.rrotate(a, 13), bit32.rrotate(a, 22))
            local majority = bit32.bxor(bit32.band(a, b), bit32.band(a, c), bit32.band(b, c))
            local t2 = (big0 + majority) % MOD32
            h,g,f,e,d,c,b,a = g,f,e,(d + t1) % MOD32,c,b,a,(t1 + t2) % MOD32
        end
        local working = {a,b,c,d,e,f,g,h}
        for i = 1, 8 do H[i] = (H[i] + working[i]) % MOD32 end
    end
    local digest = {}
    for i = 1, 8 do digest[i] = string.format("%08x", H[i]) end
    return table.concat(digest)
end


local HASH_SELF_TEST_OK =
    sha256("") == "e3b0c44298fc1c149afbf4c8996fb92427ae41e4649b934ca495991b7852b855"
    and sha256("abc") == "ba7816bf8f01cfea414140de5dae2223b00361a396177a9cb410ff61f20015ad"
    and sha256(ORIGINAL_SOURCE) == ORIGINAL_HASH_LITERAL
    and sha256(PROPOSED_SOURCE) == PROPOSED_HASH_LITERAL

local function uniqueChild(parent, name)
    local found = nil
    for _, child in ipairs(parent:GetChildren()) do
        if child.Name == name then
            if found ~= nil then return nil, "ambiguous_name" end
            found = child
        end
    end
    if found == nil then return nil, "target_missing" end
    return found, nil
end

local function findSandbox()
    local storage, err = uniqueChild(game, "ServerStorage")
    if storage == nil or storage.ClassName ~= "ServerStorage" then
        return nil, err or "invalid_service"
    end
    local script, secondError = uniqueChild(storage, SCRIPT_NAME)
    if script == nil or script.ClassName ~= "ModuleScript" then
        return nil, secondError or "wrong_class"
    end
    if script.Parent ~= storage then return nil, "target_moved" end
    return script, nil
end

local function editorSource(script)
    local ok, result = pcall(function()
        return ScriptEditorService:GetEditorSource(script)
    end)
    if not ok or type(result) ~= "string" then return nil, "read_error" end
    if #result > MAX_SOURCE_BYTES or utf8.len(result) == nil then
        return nil, "invalid_source"
    end
    return result, nil
end

local function safeMode()
    return HASH_SELF_TEST_OK and not RunService:IsRunning()
end

local connectedSession = nil
local pairToken = nil
local activePort = 8766
local sequence = 0
local busy = false
local pending = nil
local pendingSince = 0
local running = true
local everReceived = false
-- The *installed plugin* can outlive multiple Python server processes. A
-- server session still accepts at most ONE command. Only a definitive
-- acknowledged /result (finished) permits a fresh, separately paired session.
-- An unknown, unacknowledged, or pending write must never be reset by a
-- disconnect/reconnect button click; investigate it instead.
local completedSession = false

local function disconnect(reason)
    connectedSession = nil
    pairToken = nil
    tokenBox.Text = ""
    pending = nil
    confirmation.Text = ""
    if reason then status(reason, true) end
end

local function post(path, data, pairing)
    -- The only URL target is loopback + a validated human-selected TCP port.
    local headers = { ["Content-Type"] = "application/json" }
    if pairing then
        headers["X-RobloxAI-Token"] = pairToken
    else
        if not connectedSession then return nil, "no_session" end
        headers["X-RobloxAI-Session"] = connectedSession
    end
    local request = {
        Url = "http://127.0.0.1:" .. tostring(activePort) .. path,
        Method = "POST",
        Headers = headers,
        Body = HttpService:JSONEncode(data),
    }
    local ok, response = pcall(function()
        return HttpService:RequestAsync(request)
    end)
    if not ok or type(response) ~= "table" then return nil, "http_unavailable" end
    if not response.Success or response.StatusCode ~= 200 then
        return nil, "http_" .. tostring(response.StatusCode)
    end
    local decodedOk, decoded = pcall(function()
        return HttpService:JSONDecode(response.Body)
    end)
    if not decodedOk or type(decoded) ~= "table" then return nil, "invalid_json_response" end
    return decoded, nil
end

local function nextSeq()
    sequence += 1
    return sequence
end

local function inspect()
    if not HASH_SELF_TEST_OK then
        status("BLOCKED: SHA-256 self-test failed.", true)
        return
    end
    local target, err = findSandbox()
    if target == nil then status("BLOCKED: " .. tostring(err), true) return end
    local source, sourceError = editorSource(target)
    if source == nil then status("BLOCKED: " .. tostring(sourceError), true) return end
    local hash = sha256(source)
    local kind = "UNRECOGNIZED — no mutation permitted"
    if source == ORIGINAL_SOURCE and hash == ORIGINAL_HASH_LITERAL then
        kind = "ORIGINAL fixture"
    elseif source == PROPOSED_SOURCE and hash == PROPOSED_HASH_LITERAL then
        kind = "PROPOSED fixture"
    end
    status("Sandbox " .. kind .. "\nSHA-256: " .. hash .. "\nSource not printed.", kind == "UNRECOGNIZED — no mutation permitted")
end

local function validateCommand(cmd)
    if type(cmd) ~= "table" or cmd.type ~= "command" or cmd.protocol ~= PROTOCOL then
        return false
    end
    if type(cmd.request_id) ~= "string" or #cmd.request_id ~= 36 then
        return false
    end
    if cmd.target ~= TARGET or cmd.confirmation_required_in_studio ~= true then
        return false
    end
    if cmd.expires_after_delivery_seconds ~= SERVER_DELIVERED_TTL_SECONDS then
        return false
    end
    if cmd.operation == "apply" then
        return cmd.expected_sha256 == ORIGINAL_HASH_LITERAL and cmd.proposed_sha256 == PROPOSED_HASH_LITERAL
    elseif cmd.operation == "restore" then
        return cmd.expected_sha256 == PROPOSED_HASH_LITERAL and cmd.proposed_sha256 == ORIGINAL_HASH_LITERAL
    end
    return false
end

local function report(cmd, outcome, code, hash)
    if not connectedSession then
        status("UNKNOWN: session lost before reporting. Inspect Studio manually.", true)
        return
    end
    local reply, err = post("/result", {
        seq = nextSeq(), request_id = cmd.request_id,
        outcome = outcome, code = code,
        observed_sha256 = hash or "",
    }, false)
    -- Empty digest means no readable source. Python treats it as absent.
    if reply == nil or reply.type ~= "acknowledged" then
        disconnect("UNKNOWN RESULT DELIVERY: " .. tostring(err) .. ". Inspect; never retry.")
        return
    end
    if reply.result ~= "finished" then
        status("UNKNOWN: Python did not confirm a finished transaction.\n" ..
            "Server state: " .. tostring(reply.result) .. ". Inspect manually; no retry.", true)
        return
    end
    -- A server-confirmed terminal report releases only the *plugin-lifetime*
    -- latch for a FUTURE fresh pairing. It does not make this server reusable,
    -- authorize a new request, or prove independent source verification.
    completedSession = true
    status("Plugin-reported " .. outcome .. " (" .. code .. ").\n" ..
        "Python acknowledgement: " .. tostring(reply.result) ..
        "\nYou may Disconnect and pair a NEW server session. " ..
        "Inspect Studio and the journal first; no automatic retry.", outcome ~= "succeeded")
end

local function guardedUpdate(cmd)
    -- Run after a local human clicks Approve. Only two exact FIXED sources.
    local expected = if cmd.operation == "apply" then ORIGINAL_SOURCE else PROPOSED_SOURCE
    local desired = if cmd.operation == "apply" then PROPOSED_SOURCE else ORIGINAL_SOURCE
    local expectedHash = if cmd.operation == "apply" then ORIGINAL_HASH_LITERAL else PROPOSED_HASH_LITERAL
    local desiredHash = if cmd.operation == "apply" then PROPOSED_HASH_LITERAL else ORIGINAL_HASH_LITERAL
    if not safeMode() then return "blocked", "rejected", nil end
    local script, lookupError = findSandbox()
    if script == nil then return "blocked", "rejected", nil end
    local before, readError = editorSource(script)
    if before == nil then return "failed", "read_error", nil end
    if before ~= expected or sha256(before) ~= expectedHash then
        return "conflict", "conflict", sha256(before)
    end
    local conflictSeen = false
    local updateOk = pcall(function()
        ScriptEditorService:UpdateSourceAsync(script, function(currentSource)
            -- Studio may retry the callback. Revalidate on EVERY invocation.
            local exactObject = findSandbox()
            if not safeMode() or exactObject ~= script
                or type(currentSource) ~= "string" or #currentSource > MAX_SOURCE_BYTES
                or utf8.len(currentSource) == nil or currentSource ~= expected
                or sha256(currentSource) ~= expectedHash then
                conflictSeen = true
                return nil
            end
            return desired
        end)
    end)
    local postObject = findSandbox()
    local current, postError = editorSource(script)
    if postObject ~= script or current == nil then
        return "unknown", "uncertain", nil
    end
    local currentHash = sha256(current)
    if not conflictSeen and current == desired and currentHash == desiredHash then
        return "succeeded", (if cmd.operation == "apply" then "applied" else "restored"), currentHash
    end
    if conflictSeen and current == expected then
        return "conflict", "conflict", currentHash
    end
    if not updateOk and current == expected then
        return "failed", "update_error", currentHash
    end
    -- A callback failure can still have partially unknown editor behavior;
    -- an unrelated third-party change must NEVER be overwritten automatically.
    return "unknown", "uncertain", currentHash
end

connectButton.MouseButton1Click:Connect(function()
    if busy or connectedSession then return end
    -- Disconnect must NOT clear this guard. Reuse without restarting the
    -- place is permitted only after the prior command got a final server ACK.
    if everReceived and not completedSession then
        status("BLOCKED: previous command has no confirmed final acknowledgement. " ..
            "Inspect the sandbox and journal; do not re-pair or retry blindly.", true)
        return
    end
    local number = tonumber(portBox.Text)
    if number == nil or number % 1 ~= 0 or number < 1 or number > 65535 then
        status("BLOCKED: port must be an integer between 1 and 65535.", true)
        return
    end
    if not safeMode() then
        status("BLOCKED: this lab requires edit mode and passing SHA self-tests.", true)
        return
    end
    if not string.match(tokenBox.Text, "^[%w_%-]+$") or #tokenBox.Text < 30 or #tokenBox.Text > 160 then
        status("BLOCKED: enter the fresh private token from the Python CAS server.", true)
        return
    end
    activePort = number
    pairToken = tokenBox.Text
    busy = true
    local result, err = post("/pair", { protocol = PROTOCOL }, true)
    busy = false
    if result == nil or result.type ~= "paired" or result.protocol ~= PROTOCOL
        or type(result.session) ~= "string" or #result.session < 30 then
        disconnect("PAIRING FAILED: " .. tostring(err or "invalid_pair_reply"))
        return
    end
    connectedSession = result.session
    pairToken = nil
    tokenBox.Text = ""
    sequence = 0
    -- This is a BRAND-NEW authenticated server session with a fresh secret.
    -- Reset one-command tracking only here, not on disconnect or error.
    everReceived = false
    completedSession = false
    pending = nil
    pendingSince = 0
    status("PAIRED on loopback port " .. tostring(activePort) .. ".\n" ..
        "Nothing can be written without a separate command and your local confirmation.")
end)

inspectButton.MouseButton1Click:Connect(function()
    if busy then return end
    inspect()
end)

approveButton.MouseButton1Click:Connect(function()
    if busy then return end
    local cmd = pending
    if cmd == nil then status("No pending lab request. Queue it from Python first.", true) return end
    local phrase = if cmd.operation == "apply" then "APPLY SANDBOX" else "RESTORE SANDBOX"
    if confirmation.Text ~= phrase then
        status("BLOCKED: type exactly " .. phrase .. " then click again.", true)
        return
    end
    confirmation.Text = ""  -- Consume human confirmation before any yield.
    pending = nil -- A request can be processed at most once per pairing.
    busy = true
    local outcome, code, hash
    if os.clock() - pendingSince > MAX_LOCAL_PENDING_SECONDS then
        outcome, code, hash = "blocked", "timeout", nil
    elseif not validateCommand(cmd) then
        outcome, code, hash = "blocked", "rejected", nil
    else
        outcome, code, hash = guardedUpdate(cmd)
    end
    report(cmd, outcome, code, hash)
    busy = false
end)

disconnectButton.MouseButton1Click:Connect(function()
    disconnect("Disconnected locally; undelivered/uncertain actions are not retried.")
end)

toggle.Click:Connect(function()
    widget.Enabled = not widget.Enabled
end)

-- This loop only POLLS. Receiving a command does not mutate anything.
-- Never poll while awaiting a user decision. Never retry a failed poll.
task.spawn(function()
    while running do
        task.wait(0.75)
        if connectedSession ~= nil and pending == nil and not busy then
            busy = true
            local value, err = post("/poll", { seq = nextSeq() }, false)
            busy = false
            if value == nil then
                disconnect("POLL FAILED: " .. tostring(err) .. ". No automatic retry.")
            elseif value.type == "command" then
                if everReceived or not validateCommand(value) then
                    disconnect("BLOCKED: unexpected command or protocol mismatch.")
                else
                    everReceived = true
                    pending = value
                    pendingSince = os.clock()
                    local phrase = if value.operation == "apply" then "APPLY SANDBOX" else "RESTORE SANDBOX"
                    status("PENDING FIXED SANDBOX " .. string.upper(value.operation) ..
                        "\nConfirm locally by typing " .. phrase .. " and clicking Approve pending.\n" ..
                        "Studio mutation has NOT happened yet.", true)
                end
            elseif value.type ~= "idle" then
                disconnect("BLOCKED: unexpected server response.")
            end
        end
    end
end)

plugin.Unloading:Connect(function()
    running = false
    disconnect(nil)
end)

if not HASH_SELF_TEST_OK then
    status("BLOCKED: SHA-256 known vectors failed. No writes possible.", true)
end

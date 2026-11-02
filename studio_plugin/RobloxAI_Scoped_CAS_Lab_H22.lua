-- ============================================================================
-- ROBLOXAI | SCOPED SOURCE CAS STUDIO LAB - STEP 18.5C PHASE 1
-- File: studio_plugin/RobloxAI_Scoped_CAS_Lab_H22.lua
-- Version: 0.2.2 (Step 18.5H2.2 offline timing candidate, legacy HTTP protocol)
-- Purpose: Bounded dynamic Luau source CAS for exactly TWO disposable test
--          ModuleScripts, from a separate authenticated localhost session.
-- WARNING: CAN EDIT DISPOSABLE SOURCES. NEVER USE IN PRODUCTION PLACES.
-- Security: no remote /queue, no general target; full source displayed before
--          a typed Studio confirmation; one operation per paired session;
--          source/hash/object identity verified in every editor CAS callback.
-- ============================================================================

local HttpService = game:GetService("HttpService")
local ScriptEditorService = game:GetService("ScriptEditorService")
local RunService = game:GetService("RunService")

local PROTOCOL = "robloxai-scoped-cas-lab-v1"
local PORT = 8767
local MAX_SOURCE_BYTES = 4096
local HEADER = "-- ROBLOXAI SCOPED LAB TEST ONLY\n"
local LOCAL_TIMEOUT = 150
-- ROBLOXAI H2 LEASE WATCHDOG: bounded freshness, not platform attestation
local APPROVAL_LEASE_SECONDS = 2.0
-- ROBLOXAI H2.1 DEADLINE FENCE: expire AT the original delivery deadline.
-- ROBLOXAI H2.2 SOURCE-FREE WATCHDOG TIMING: offline reviewed diagnostic.
local SERVER_DELIVERY_TIMEOUT = 180
local ALLOWED = { RobloxAI_Scoped_Test_A = true, RobloxAI_Scoped_Test_B = true }

local toolbar = plugin:CreateToolbar("RobloxAI Scoped CAS Lab")
local toggle = toolbar:CreateButton("Scoped CAS Lab H2.2", "Show timed diagnostic disposable scoped source lab", "")
local widget = plugin:CreateDockWidgetPluginGui("RobloxAIScopedCASLabH22",
    DockWidgetPluginGuiInfo.new(Enum.InitialDockState.Right, false, false, 610, 720, 500, 600))
widget.Title = "RobloxAI | Scoped CAS Lab H2.2 (TEST ONLY)"
widget.Enabled = false

local BG = Color3.fromRGB(25, 29, 37)
local INPUT = Color3.fromRGB(46, 56, 72)
local BUTTON = Color3.fromRGB(55, 73, 99)
local TEXT = Color3.fromRGB(240, 245, 252)
local MUTED = Color3.fromRGB(195, 207, 225)
local AMBER = Color3.fromRGB(255, 192, 122)
local GREEN = Color3.fromRGB(148, 236, 182)
local surface = Instance.new("Frame")
surface.Name = "Surface"
surface.Size = UDim2.fromScale(1, 1)
surface.BackgroundColor3 = BG
surface.BorderSizePixel = 0
surface.Parent = widget

local function label(name, text, y, h, color)
    local v = Instance.new("TextLabel")
    v.Name = name
    v.Text = text
    v.TextColor3 = color or TEXT
    v.Font = Enum.Font.Code
    v.TextSize = 14
    v.TextWrapped = true
    v.TextXAlignment = Enum.TextXAlignment.Left
    v.TextYAlignment = Enum.TextYAlignment.Top
    v.BackgroundTransparency = 1
    v.Position = UDim2.fromOffset(12, y)
    v.Size = UDim2.new(1, -24, 0, h)
    v.Parent = surface
    return v
end
local function field(name, hint, y)
    local v = Instance.new("TextBox")
    v.Name = name
    v.PlaceholderText = hint
    v.PlaceholderColor3 = MUTED
    v.TextColor3 = TEXT
    v.BackgroundColor3 = INPUT
    v.BorderSizePixel = 0
    v.Font = Enum.Font.Code
    v.TextSize = 14
    v.Text = ""
    v.ClearTextOnFocus = false
    v.Position = UDim2.fromOffset(12, y)
    v.Size = UDim2.new(1, -24, 0, 35)
    v.Parent = surface
    return v
end
local function button(name, caption, x, y, w)
    local v = Instance.new("TextButton")
    v.Name = name
    v.Text = caption
    v.TextColor3 = TEXT
    v.BackgroundColor3 = BUTTON
    v.BorderSizePixel = 0
    v.Font = Enum.Font.Gotham
    v.TextSize = 14
    v.Position = UDim2.new(x, 8, 0, y)
    v.Size = UDim2.new(w, -16, 0, 35)
    v.Parent = surface
    return v
end
label("Safety", "DISPOSABLE PLACE ONLY. ModuleScripts ServerStorage/RobloxAI_Scoped_Test_A or _B.\nSeparate localhost port 8767. NEVER install in an important place.", 8, 48, AMBER)
local placeBox = field("TestPlaceAcknowledgement", "Type TEST PLACE to acknowledge disposable place", 62)
local tokenBox = field("PairingToken", "Private one-session token from Python", 104)
local pairButton = button("Pair", "Pair scoped lab", 0, 146, 0.60)
local disconnectButton = button("Disconnect", "Disconnect", 0.60, 146, 0.40)
local info = label("PendingInformation", "No pending scoped change. Nothing applies automatically.", 190, 92, MUTED)
label("FullSourceTitle", "FULL PROPOSED LUAU SOURCE — READ BEFORE APPROVING", 286, 20, AMBER)
local scroll = Instance.new("ScrollingFrame")
scroll.Name = "ProposedSourceScroll"
scroll.BackgroundColor3 = INPUT
scroll.BorderSizePixel = 0
scroll.Position = UDim2.fromOffset(12, 312)
scroll.Size = UDim2.new(1, -24, 0, 210)
scroll.ScrollBarThickness = 8
scroll.ScrollingDirection = Enum.ScrollingDirection.Y
scroll.CanvasSize = UDim2.fromOffset(0, 210)
scroll.Parent = surface
local sourceLabel = Instance.new("TextLabel")
sourceLabel.Name = "FullProposedSource"
sourceLabel.Text = "(no pending source)"
sourceLabel.TextColor3 = TEXT
sourceLabel.TextSize = 14
sourceLabel.TextWrapped = true
sourceLabel.TextXAlignment = Enum.TextXAlignment.Left
sourceLabel.TextYAlignment = Enum.TextYAlignment.Top
sourceLabel.Font = Enum.Font.Code
sourceLabel.AutomaticSize = Enum.AutomaticSize.Y
sourceLabel.BackgroundTransparency = 1
sourceLabel.Size = UDim2.new(1, -18, 0, 205)
sourceLabel.Parent = scroll
local function renderSource(content)
    sourceLabel.Text = content
    task.defer(function()
        scroll.CanvasSize = UDim2.fromOffset(0, math.max(210, sourceLabel.TextBounds.Y + 32))
    end)
end
local confirm = field("StudioConfirmation", "Type WRITE <12 hex chars shown above>", 538)
local approve = button("Approve", "Approve pending source change (ONE USE)", 0, 582, 1)
local statusLabel = label("Status", "Not paired. Exact source requires your approval.", 630, 74, MUTED)
statusLabel.Size = UDim2.new(1, -24, 1, -637)
local function status(message, warning)
    statusLabel.Text = message
    statusLabel.TextColor3 = if warning then AMBER else GREEN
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


local HASH_SELF_TEST_OK = sha256("") == "e3b0c44298fc1c149afbf4c8996fb92427ae41e4649b934ca495991b7852b855"
    and sha256("abc") == "ba7816bf8f01cfea414140de5dae2223b00361a396177a9cb410ff61f20015ad"

local function validSource(source)
    return type(source) == "string" and #source > #HEADER and #source <= MAX_SOURCE_BYTES
        and string.sub(source, 1, #HEADER) == HEADER
        and utf8.len(source) ~= nil and string.find(source, "\0", 1, true) == nil
end
local function uniqueChild(parent, name)
    local child = nil
    for _, candidate in ipairs(parent:GetChildren()) do
        if candidate.Name == name then
            if child ~= nil then return nil end
            child = candidate
        end
    end
    return child
end
local function findTarget(path)
    if type(path) ~= "string" then return nil end
    local prefix = "ServerStorage/"
    if string.sub(path, 1, #prefix) ~= prefix then return nil end
    local name = string.sub(path, #prefix + 1)
    if ALLOWED[name] ~= true then return nil end
    local storage = uniqueChild(game, "ServerStorage")
    if storage == nil or storage.ClassName ~= "ServerStorage" then return nil end
    local target = uniqueChild(storage, name)
    if target == nil or target.ClassName ~= "ModuleScript" or target.Parent ~= storage then return nil end
    return target
end
local function safeMode()
    return HASH_SELF_TEST_OK and not RunService:IsRunning()
end
local function editorSource(script)
    local ok, source = pcall(function() return ScriptEditorService:GetEditorSource(script) end)
    if not ok or type(source) ~= "string" or #source > MAX_SOURCE_BYTES or utf8.len(source) == nil then
        return nil
    end
    return source
end
local connectedSession = nil
local pairingToken = nil
local seq = 0
local busy = false
local running = true
local pending = nil
local pendingAt = 0
local everReceived = false
local completedSession = false
local pendingSession = nil
local lastLeaseAt = 0
local pendingDeadline = nil
-- ROBLOXAI H2.2 SOURCE-FREE WATCHDOG TIMING: Studio Output only.
-- No source, hash, target, token, session or request ID is logged.
local TIMING_EVENTS = {
    pending_received = true,
    expired_before_probe = true,
    expired_during_probe = true,
    pending_session_invalid = true,
    pending_probe_failed = true,
}
local function watchdogTiming(event)
    if TIMING_EVENTS[event] ~= true then return end
    -- Evidence generation must never interfere with revocation or source CAS.
    pcall(function()
        local now = os.clock()
        local ageMs = -1
        local remainingMs = -1
        if pendingDeadline ~= nil and pendingAt ~= nil then
            ageMs = math.floor(math.max(0, now - pendingAt) * 1000)
            remainingMs = math.floor(math.max(0, pendingDeadline - now) * 1000)
        end
        local utc = DateTime.now():ToIsoDate()
        warn(string.format(
            "ROBLOXAI_H22_TIMING event=%s utc=%s pending_age_ms=%d remaining_ms=%d",
            event, utc, ageMs, remainingMs))
    end)
end


local function disconnect(message)
    connectedSession = nil
    pairingToken = nil
    tokenBox.Text = ""
    confirm.Text = ""
    pending = nil
    pendingSession = nil
    lastLeaseAt = 0
    pendingDeadline = nil
    info.Text = "No pending command. Disconnect invalidated prior approval."
    renderSource("(no pending source)")
    if message then status(message, true) end
end
local function post(path, data, pairing)
    local headers = { ["Content-Type"] = "application/json" }
    if pairing then
        headers["X-RobloxAI-Token"] = pairingToken
    else
        if not connectedSession then return nil, "not_paired" end
        headers["X-RobloxAI-Session"] = connectedSession
    end
    local ok, result = pcall(function()
        return HttpService:RequestAsync({
            Url = "http://127.0.0.1:" .. tostring(PORT) .. path,
            Method = "POST", Headers = headers, Body = HttpService:JSONEncode(data),
        })
    end)
    if not ok or type(result) ~= "table" then return nil, "http_unavailable" end
    if not result.Success or result.StatusCode ~= 200 then return nil, "http_failed" end
    local decodedOk, decoded = pcall(function() return HttpService:JSONDecode(result.Body) end)
    if not decodedOk or type(decoded) ~= "table" then return nil, "invalid_json" end
    return decoded
end
local function nextSeq()
    seq += 1
    return seq
end

-- The legacy V1 coordinator already authenticates and orders /poll requests.
-- H2 uses one fresh response while pending as an ephemeral liveness check.
-- No HTTP write, queue, cancel or automatic retry endpoint is added.
local function validatePendingLease()
    if not running or connectedSession == nil or pending == nil
        or pendingSession ~= connectedSession then
        watchdogTiming("pending_session_invalid")
        disconnect("STALE: no matching live pending session. Approval invalidated.")
        return false
    end
    if pendingDeadline == nil or os.clock() >= pendingDeadline then
        watchdogTiming("expired_before_probe")
        disconnect("EXPIRED: old pending command invalidated.")
        return false
    end
    local sessionBefore = connectedSession
    local value = post("/poll", { seq = nextSeq() }, false)
    if connectedSession ~= sessionBefore or pendingSession ~= sessionBefore
        or value == nil or value.type ~= "idle" then
        watchdogTiming("pending_probe_failed")
        disconnect("STALE: pending lease probe failed. Approval invalidated.")
        return false
    end
    if pendingDeadline == nil or os.clock() >= pendingDeadline then
        watchdogTiming("expired_during_probe")
        disconnect("EXPIRED: pending deadline reached during lease probe.")
        return false
    end
    lastLeaseAt = os.clock()
    return true
end
local function validCommand(cmd)
    if type(cmd) ~= "table" or cmd.type ~= "command" or cmd.protocol ~= PROTOCOL
        or cmd.operation ~= "scoped_cas" or cmd.script_class ~= "ModuleScript"
        or cmd.confirmation_required_in_studio ~= true
        or cmd.expires_after_delivery_seconds ~= SERVER_DELIVERY_TIMEOUT
        or type(cmd.request_id) ~= "string" or #cmd.request_id ~= 36
        or findTarget(cmd.target) == nil
        or not validSource(cmd.expected_source) or not validSource(cmd.proposed_source)
        or type(cmd.expected_sha256) ~= "string" or type(cmd.proposed_sha256) ~= "string"
        or #cmd.expected_sha256 ~= 64 or #cmd.proposed_sha256 ~= 64
        or sha256(cmd.expected_source) ~= cmd.expected_sha256
        or sha256(cmd.proposed_source) ~= cmd.proposed_sha256
        or cmd.expected_sha256 == cmd.proposed_sha256
    then return false end
    return type(cmd.studio_confirmation) == "string"
        and cmd.studio_confirmation == "WRITE " .. string.upper(string.sub(cmd.proposed_sha256, 1, 12))
end
local function report(cmd, outcome, code, digest)
    if not connectedSession then
        status("UNKNOWN: lost pairing before result. Inspect manually; no retry.", true)
        return
    end
    local value, err = post("/result", {
        seq = nextSeq(), request_id = cmd.request_id,
        outcome = outcome, code = code, observed_sha256 = digest or ""
    }, false)
    if value == nil or value.type ~= "acknowledged" or value.result ~= "finished" then
        disconnect("UNKNOWN: result not acknowledged. Inspect Studio and journal before recovery.")
        return
    end
    completedSession = true
    status("Plugin-reported " .. outcome .. " / " .. code .. ".\n" ..
           "Report ACK received. Disconnect and pair a NEW server session only after journal review.",
           outcome ~= "succeeded")
end
local function guardedUpdate(cmd, boundSession, boundDeadline)
    if type(boundDeadline) ~= "number" or os.clock() >= boundDeadline then
        return "blocked", "timeout", nil
    end
    if not running or boundSession == nil or connectedSession ~= boundSession
        or os.clock() - lastLeaseAt > APPROVAL_LEASE_SECONDS then
        return "blocked", "rejected", nil
    end
    if not validCommand(cmd) or not safeMode() then return "blocked", "rejected", nil end
    local target = findTarget(cmd.target)
    if target == nil then return "blocked", "rejected", nil end
    local before = editorSource(target)
    if before == nil then return "failed", "read_error", nil end
    if before ~= cmd.expected_source or sha256(before) ~= cmd.expected_sha256 then
        return "conflict", "conflict", sha256(before)
    end
    local conflict = false
    local expiredDuringUpdate = false
    local ok = pcall(function()
        ScriptEditorService:UpdateSourceAsync(target, function(currentSource)
            -- Roblox Studio MAY invoke the callback multiple times.
            -- Recheck identity, exact source and hashes on EVERY invocation.
            if type(boundDeadline) ~= "number" or os.clock() >= boundDeadline then
                expiredDuringUpdate = true
                conflict = true
                return nil
            end
            if not running or boundSession == nil or connectedSession ~= boundSession
                or os.clock() - lastLeaseAt > APPROVAL_LEASE_SECONDS
                or not safeMode() or findTarget(cmd.target) ~= target
                or not validSource(currentSource)
                or currentSource ~= cmd.expected_source
                or sha256(currentSource) ~= cmd.expected_sha256 then
                conflict = true
                return nil
            end
            return cmd.proposed_source
        end)
    end)
    if findTarget(cmd.target) ~= target then return "unknown", "uncertain", nil end
    local after = editorSource(target)
    if after == nil then return "unknown", "uncertain", nil end
    local digest = sha256(after)
    if expiredDuringUpdate and after == cmd.expected_source
        and digest == cmd.expected_sha256 then
        return "blocked", "timeout", digest
    end
    if not conflict and after == cmd.proposed_source and digest == cmd.proposed_sha256 then
        return "succeeded", "written", digest
    end
    if conflict and after == cmd.expected_source then return "conflict", "conflict", digest end
    if not ok and after == cmd.expected_source then return "failed", "update_error", digest end
    return "unknown", "uncertain", digest
end

pairButton.MouseButton1Click:Connect(function()
    if busy or connectedSession then return end
    if everReceived and not completedSession then
        status("BLOCKED: previous request unacknowledged; read-only recovery required.", true)
        return
    end
    if not safeMode() or placeBox.Text ~= "TEST PLACE" then
        status("BLOCKED: edit mode required and TEST PLACE acknowledgement missing.", true)
        return
    end
    if type(tokenBox.Text) ~= "string" or #tokenBox.Text < 30 or #tokenBox.Text > 160
        or not string.match(tokenBox.Text, "^[%w_%-]+$") then
        status("BLOCKED: enter the current private pairing token.", true)
        return
    end
    busy = true
    pairingToken = tokenBox.Text
    local value, err = post("/pair", { protocol = PROTOCOL }, true)
    busy = false
    if value == nil or value.type ~= "paired" or value.protocol ~= PROTOCOL
        or type(value.session) ~= "string" or #value.session < 30 then
        disconnect("Pair failed: " .. tostring(err or "invalid_response"))
        return
    end
    connectedSession = value.session
    pairingToken = nil
    tokenBox.Text = ""
    seq = 0
    everReceived = false
    completedSession = false
    status("Paired with localhost scoped lab. Awaiting human-reviewed command.")
end)

disconnectButton.MouseButton1Click:Connect(function()
    disconnect("Disconnected. Unknown commands are never retried.")
end)

approve.MouseButton1Click:Connect(function()
    if busy or pending == nil then return end
    -- Set busy BEFORE yielding to the live session probe: a double click
    -- must not initiate concurrent approvals while HTTP is in flight.
    busy = true
    local cmd = pending
    if confirm.Text ~= cmd.studio_confirmation then
        busy = false
        status("BLOCKED: type exact WRITE fingerprint shown above.", true)
        return
    end
    if not validatePendingLease() or pending ~= cmd then
        busy = false
        return
    end
    local boundSession = connectedSession
    local boundDeadline = pendingDeadline
    confirm.Text = ""
    pending = nil
    pendingSession = nil
    pendingDeadline = nil
    renderSource("(consumed; no pending source)")
    local outcome, code, digest
    if type(boundDeadline) ~= "number" or os.clock() >= boundDeadline then
        outcome, code, digest = "blocked", "timeout", nil
    elseif not validCommand(cmd) then
        outcome, code, digest = "blocked", "rejected", nil
    else
        -- The editor callback checks the same short-lived lease again.
        -- This cannot rule out a crash during the final lease interval.
        outcome, code, digest = guardedUpdate(cmd, boundSession, boundDeadline)
    end
    report(cmd, outcome, code, digest)
    busy = false
end)

toggle.Click:Connect(function()
    widget.Enabled = not widget.Enabled
end)

task.spawn(function()
    while running do
        task.wait(0.75)
        if connectedSession and pending ~= nil and not busy then
            busy = true
            -- Any failed probe destroys old approval before user can click.
            validatePendingLease()
            busy = false
        end
        if connectedSession and pending == nil and not busy and not everReceived then
            busy = true
            local value, err = post("/poll", { seq = nextSeq() }, false)
            busy = false
            if value == nil then
                disconnect("POLL FAILED: " .. tostring(err) .. " (no retry)")
            elseif value.type == "command" then
                if not validCommand(value) then
                    -- Unexpected commands are consumed and never executed.
                    everReceived = true
                    disconnect("BLOCKED: wrong scope, source or protocol. No mutation.")
                else
                    everReceived = true
                    pending = value
                    pendingSession = connectedSession
                    pendingAt = os.clock()
                    pendingDeadline = pendingAt + LOCAL_TIMEOUT
                    watchdogTiming("pending_received")
                    lastLeaseAt = 0
                    info.Text = "PENDING exact target: " .. value.target .. "\nExpected SHA256: " .. value.expected_sha256 ..
                        "\nProposed SHA256: " .. value.proposed_sha256 ..
                        "\nType " .. value.studio_confirmation .. " after reading FULL source below."
                    renderSource(value.proposed_source)
                    status("PENDING — NO WRITE YET. Session lease required before approval.", true)
                end
            elseif value.type ~= "idle" then
                disconnect("Unexpected scoped server response")
            end
        end
    end
end)
plugin.Unloading:Connect(function()
    running = false
    disconnect(nil)
end)
if not HASH_SELF_TEST_OK then
    status("BLOCKED: SHA256 self tests failed. No mutation possible.", true)
end

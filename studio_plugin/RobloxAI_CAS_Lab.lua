-- ============================================================================
-- ROBLOXAI | ISOLATED STUDIO SOURCE CAS LAB
-- File: studio_plugin/RobloxAI_CAS_Lab.lua
-- Version: 0.1.1 (Step 18.1, high-contrast Studio UI hotfix)
-- Purpose: Test Studio's editor-aware compare-and-swap callback on ONE
--          manually created ModuleScript in ServerStorage, then restore it.
-- WARNING: THIS IS AN OPT-IN STUDIO WRITER. Install only in a TEST PLACE.
-- Scope: Fixed path + two fixed source strings; typed confirmation required.
--        No HTTP, model input, filesystem, settings, arbitrary paths or shell.
--        Does not replace or authorize the existing read-only RobloxAI bridge.
-- ============================================================================

-- This is a STUDIO PLUGIN script, not a normal Script or ModuleScript.
local ScriptEditorService = game:GetService("ScriptEditorService")
local RunService = game:GetService("RunService")

-- This exact object must be CREATED MANUALLY in a disposable test place.
-- Choosing ServerStorage avoids the usual ServerScriptService execution path.
local SERVICE_NAME = "ServerStorage"
local SCRIPT_NAME = "RobloxAI_CAS_Sandbox"
local ORIGINAL_SOURCE = "-- ROBLOXAI CAS LAB TEST ONLY\nreturn { value = 1 }"
local PROPOSED_SOURCE = "-- ROBLOXAI CAS LAB TEST ONLY\nreturn { value = 2 }"
local MAX_SOURCE_BYTES = 65536

-- No capability tokens or pairing secrets are accepted here. A human must
-- type the appropriate phrase for EACH individual test mutation.
local APPLY_CONFIRMATION = "APPLY SANDBOX"
local RESTORE_CONFIRMATION = "RESTORE SANDBOX"

local toolbar = plugin:CreateToolbar("RobloxAI CAS Test Lab")
local toggle = toolbar:CreateButton("CAS Lab", "Open isolated source-update test lab", "")
local info = DockWidgetPluginGuiInfo.new(
    Enum.InitialDockState.Right, false, false, 410, 360, 350, 300
)
local widget = plugin:CreateDockWidgetPluginGui("RobloxAIIsolatedCASTestLabV1", info)
widget.Title = "RobloxAI | Disposable CAS Lab"
widget.Enabled = false

-- Roblox Studio can run in dark or light theme. Default TextLabel colors in a
-- PluginGui are not guaranteed to contrast with the dock widget background.
-- Use explicit, theme-independent high-contrast colors for EVERY text control.
-- These are presentation values only; no CAS authorization logic changes.
local BACKGROUND = Color3.fromRGB(25, 29, 37)
local TEXT = Color3.fromRGB(239, 244, 251)
local MUTED_TEXT = Color3.fromRGB(199, 212, 230)
local INPUT_BACKGROUND = Color3.fromRGB(46, 56, 72)
local BUTTON_BACKGROUND = Color3.fromRGB(57, 75, 98)
local STATUS_OK = Color3.fromRGB(151, 235, 186)
local STATUS_WARNING = Color3.fromRGB(255, 194, 122)

local frame = Instance.new("Frame")
frame.BackgroundTransparency = 0
frame.BackgroundColor3 = BACKGROUND
frame.BorderSizePixel = 0
frame.Size = UDim2.fromScale(1, 1)
frame.Parent = widget

local function label(name, text, y, height)
    local control = Instance.new("TextLabel")
    control.Name = name
    control.BackgroundTransparency = 1
    control.TextColor3 = TEXT
    control.TextXAlignment = Enum.TextXAlignment.Left
    control.TextYAlignment = Enum.TextYAlignment.Top
    control.TextWrapped = true
    control.TextSize = 14
    control.Font = Enum.Font.Gotham
    control.Text = text
    control.Size = UDim2.new(1, -20, 0, height)
    control.Position = UDim2.fromOffset(10, y)
    control.Parent = frame
    return control
end

local safetyLabel = label("Safety", "TEST PLACE ONLY. Fixed target: ServerStorage/RobloxAI_CAS_Sandbox. No network.", 8, 44)
safetyLabel.TextColor3 = STATUS_WARNING
local confirmLabel = label("ConfirmLabel", "Type APPLY SANDBOX or RESTORE SANDBOX before each click:", 58, 35)
confirmLabel.TextColor3 = MUTED_TEXT

-- The confirmation box must visibly look editable in both Studio themes.
local confirmation = Instance.new("TextBox")
confirmation.Name = "ExplicitHumanConfirmation"
confirmation.ClearTextOnFocus = false
confirmation.Text = ""
confirmation.PlaceholderText = "Exact confirmation phrase"
confirmation.BackgroundColor3 = INPUT_BACKGROUND
confirmation.BorderSizePixel = 0
confirmation.TextColor3 = TEXT
confirmation.PlaceholderColor3 = MUTED_TEXT
confirmation.TextXAlignment = Enum.TextXAlignment.Left
confirmation.TextSize = 16
confirmation.Font = Enum.Font.Gotham
confirmation.Size = UDim2.new(1, -20, 0, 36)
confirmation.Position = UDim2.fromOffset(10, 95)
confirmation.Parent = frame

local function button(name, text, x, width)
    local b = Instance.new("TextButton")
    b.Name = name
    b.Text = text
    b.BackgroundColor3 = BUTTON_BACKGROUND
    b.BorderSizePixel = 0
    b.TextColor3 = TEXT
    b.TextSize = 15
    b.Font = Enum.Font.Gotham
    b.AutoButtonColor = true
    b.Size = UDim2.new(width, -12, 0, 38)
    b.Position = UDim2.new(x, 7, 0, 145)
    b.Parent = frame
    return b
end

local inspectButton = button("Inspect", "Inspect", 0, 1/3)
local applyButton = button("ApplyFixedFixture", "Apply fixture", 1/3, 1/3)
local restoreButton = button("RestoreFixedFixture", "Restore fixture", 2/3, 1/3)
local statusLabel = label("Status", "Idle. Create the sandbox ModuleScript first.", 195, 155)
-- Expand the status area when the window is resized taller.
statusLabel.Size = UDim2.new(1, -20, 1, -205)
statusLabel.TextColor3 = MUTED_TEXT
local function status(text)
    statusLabel.Text = text
    -- Clear visual feedback. Status text remains a READ-ONLY output label.
    if string.find(text, "BLOCKED", 1, true) or string.find(text, "CONFLICT", 1, true)
        or string.find(text, "UNKNOWN", 1, true) or string.find(text, "REJECTED", 1, true) then
        statusLabel.TextColor3 = STATUS_WARNING
    elseif string.find(text, "ORIGINAL", 1, true) or string.find(text, "PROPOSED", 1, true)
        or string.find(text, "MATCHING POST-UPDATE", 1, true) then
        statusLabel.TextColor3 = STATUS_OK
    else
        statusLabel.TextColor3 = TEXT
    end
end

-- SHA-256 of exact UTF-8 bytes, copied from the verified read-only bridge.
-- This must pass known vectors before either a mutation or a hash claim.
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

local ORIGINAL_SHA256 = sha256(ORIGINAL_SOURCE)
local PROPOSED_SHA256 = sha256(PROPOSED_SOURCE)

local function uniqueChild(parent, name)
    -- Never select an ambiguous sibling by name: check ALL children.
    local selected = nil
    for _, child in ipairs(parent:GetChildren()) do
        if child.Name == name then
            if selected ~= nil then return nil, "ambiguous_name" end
            selected = child
        end
    end
    if selected == nil then return nil, "target_missing" end
    return selected, nil
end

local function findSandbox()
    -- The fixed class+path is intentionally NOT configurable from the UI.
    local storage, firstError = uniqueChild(game, SERVICE_NAME)
    if storage == nil or not storage:IsA("ServerStorage") then
        return nil, firstError or "incorrect_service"
    end
    local target, secondError = uniqueChild(storage, SCRIPT_NAME)
    if target == nil or target.ClassName ~= "ModuleScript" then
        return nil, secondError or "incorrect_class"
    end
    if target.Parent ~= storage then return nil, "target_moved" end
    return target, nil
end

local function editorSource(target)
    -- GetEditorSource sees the current unsaved editor text, if any.
    local success, source = pcall(function()
        return ScriptEditorService:GetEditorSource(target)
    end)
    if not success or type(source) ~= "string" then
        return nil, "read_failed"
    end
    if #source > MAX_SOURCE_BYTES or utf8.len(source) == nil then
        return nil, "invalid_source"
    end
    return source, nil
end

local function safeToMutate()
    -- Never mutate during Play/Run. This lab is intended for edit mode only.
    return HASH_SELF_TEST_OK and not RunService:IsRunning()
end

local busy = false
local function inspect()
    if not HASH_SELF_TEST_OK then
        status("BLOCKED: SHA-256 self-test failed in this Luau runtime.")
        return
    end
    local target, err = findSandbox()
    if not target then status("BLOCKED: " .. tostring(err)) return end
    local current, readError = editorSource(target)
    if not current then status("BLOCKED: " .. tostring(readError)) return end
    local digest = sha256(current)
    local state = "UNRECOGNIZED: WILL NOT MODIFY"
    if current == ORIGINAL_SOURCE and digest == ORIGINAL_SHA256 then
        state = "ORIGINAL fixture; eligible for explicit apply"
    elseif current == PROPOSED_SOURCE and digest == PROPOSED_SHA256 then
        state = "PROPOSED fixture; eligible for explicit restore"
    end
    status(state .. "\nEditor source SHA-256:\n" .. digest ..
        "\nNo write occurred. The source is NOT printed.")
end

local function guardedUpdate(restore)
    -- One human click = at most one UpdateSourceAsync() invocation.
    -- The editor can invoke the callback multiple times if its text changes;
    -- EACH callback invocation independently checks the live old source.
    if busy then status("Another mutation is running; no concurrent lab action.") return end
    local expectedPhrase = if restore then RESTORE_CONFIRMATION else APPLY_CONFIRMATION
    if confirmation.Text ~= expectedPhrase then
        status("BLOCKED: type exactly " .. expectedPhrase .. " and click again.")
        return
    end
    confirmation.Text = ""  -- Never let one typed phrase approve a second click.
    if not safeToMutate() then
        status("BLOCKED: require edit mode and a passing SHA-256 self-test.")
        return
    end
    local target, lookupError = findSandbox()
    if not target then status("BLOCKED: " .. tostring(lookupError)) return end
    local expectedSource = if restore then PROPOSED_SOURCE else ORIGINAL_SOURCE
    local desiredSource = if restore then ORIGINAL_SOURCE else PROPOSED_SOURCE
    local expectedDigest = if restore then PROPOSED_SHA256 else ORIGINAL_SHA256
    local desiredDigest = if restore then ORIGINAL_SHA256 else PROPOSED_SHA256
    local before, errorCode = editorSource(target)
    if not before then status("BLOCKED: " .. tostring(errorCode)) return end
    if before ~= expectedSource or sha256(before) ~= expectedDigest then
        status("CONFLICT: source is not the exact expected fixture. No write.")
        return
    end

    busy = true
    local callbackInvocations = 0
    local conflictSeen = false
    local updateOk, updateError = pcall(function()
        ScriptEditorService:UpdateSourceAsync(target, function(currentSource)
            -- This callback MUST NOT yield. The fresh string provided by
            -- Studio is the final optimistic-concurrency precondition.
            callbackInvocations += 1
            local stillAtPath = findSandbox()
            if not safeToMutate() or stillAtPath ~= target then
                -- Abort if renamed, moved, replaced, or rendered ambiguous.
                conflictSeen = true
                return nil
            end
            if currentSource ~= expectedSource
                or sha256(currentSource) ~= expectedDigest then
                conflictSeen = true
                return nil -- Roblox's documented cancellation mechanism.
            end
            return desiredSource
        end)
    end)
    -- Re-read AFTER the potentially yielding editor update. Do not infer
    -- success from a return value alone; editor may have rejected the edit.
    local observed, postError = editorSource(target)
    local stillExact, exactError = findSandbox()
    busy = false
    if not stillExact or stillExact ~= target then
        status("UNKNOWN: target moved/vanished. Inspect manually; do not retry.")
        return
    end
    if observed ~= nil and observed == desiredSource
        and sha256(observed) == desiredDigest then
        status("MATCHING POST-UPDATE: " .. (if restore then "restored" else "applied") ..
            " fixture. Callback invocations: " .. tostring(callbackInvocations) ..
            "\nSource SHA-256: " .. desiredDigest ..
            "\nNo source text logged. Verify in Studio before saving place.")
        return
    end
    if observed == expectedSource and sha256(observed) == expectedDigest then
        if conflictSeen then
            status("CONFLICT/CANCELLED: the expected source changed during callback. No matching update observed.")
        elseif updateOk then
            status("NOT APPLIED: Studio did not show the desired fixture. No automatic retry.")
        else
            status("UPDATE REJECTED: existing source still matches. No automatic retry.")
        end
        return
    end
    -- A plugin error, a changed third-party source or a missing post-read
    -- can all imply an uncertain outcome. Never automatically retry/restore.
    status("UNKNOWN OUTCOME: " .. tostring(postError or updateError or exactError or "unexpected source") ..
        ". Inspect Studio manually. Automatic retry and rollback are disabled.")
end

inspectButton.MouseButton1Click:Connect(function()
    if busy then return end
    inspect()
end)
applyButton.MouseButton1Click:Connect(function()
    guardedUpdate(false)
end)
restoreButton.MouseButton1Click:Connect(function()
    guardedUpdate(true)
end)
toggle.Click:Connect(function()
    widget.Enabled = not widget.Enabled
end)
if not HASH_SELF_TEST_OK then
    status("BLOCKED: SHA-256 known vectors failed. Never apply or restore.")
end

-- ============================================================================
-- ROBLOXAI | STEP 18.5I3B DISABLED VERSIONED SHADOW PLUGIN
-- File: studio_plugin/RobloxAI_Scoped_V2_Shadow_Disabled.lua
-- Version: 0.1.0
-- Purpose: Optional human-reviewed connection-only v2 shadow experiment.
-- Security: OFF by default. NEVER reads, changes, executes, or stores source.
--           NO editor callbacks, CAS, queue, approvals or source write API.
--           Pairing does NOT attest genuine Roblox Studio identity.
-- ============================================================================

local ENABLE_SHADOW_TRANSPORT = false -- Requires separate code review to change.
local PROTOCOL = "robloxai-scoped-cas-lab-v2-shadow"
local PORT = 8768
local HttpService = game:GetService("HttpService")

local toolbar = plugin:CreateToolbar("RobloxAI V2 Shadow (NO WRITES)")
local button = toolbar:CreateButton("V2 Shadow Disabled", "Connection-only diagnostic; NO SOURCE WRITES", "")
local widget = plugin:CreateDockWidgetPluginGui(
    "RobloxAIV2ShadowDisabled",
    DockWidgetPluginGuiInfo.new(Enum.InitialDockState.Float, false, false, 420, 250, 300, 200)
)
widget.Title = "RobloxAI | V2 Shadow (NO WRITES)"

local function makeText(parent, name, height, placeholder)
    local field = Instance.new("TextBox")
    field.Name = name
    field.Size = UDim2.new(1, -20, 0, height)
    field.BackgroundColor3 = Color3.fromRGB(35, 38, 46)
    field.TextColor3 = Color3.fromRGB(238, 238, 238)
    field.TextWrapped = true
    field.ClearTextOnFocus = false
    field.PlaceholderText = placeholder
    field.Text = ""
    field.Parent = parent
    return field
end

local root = Instance.new("Frame")
root.Size = UDim2.new(1, 0, 1, 0)
root.BackgroundColor3 = Color3.fromRGB(22, 24, 28)
root.Parent = widget
local layout = Instance.new("UIListLayout")
layout.Padding = UDim.new(0, 6)
layout.HorizontalAlignment = Enum.HorizontalAlignment.Center
layout.Parent = root

local headline = Instance.new("TextLabel")
headline.BackgroundTransparency = 1
headline.TextColor3 = Color3.fromRGB(230, 230, 230)
headline.TextWrapped = true
headline.Size = UDim2.new(1, -20, 0, 50)
headline.Text = "V2 SHADOW ONLY. Disabled by default. No source access or write capability."
headline.Parent = root
local tokenInput = makeText(root, "PrivateLocalPairingToken", 34, "Private token (only for reviewed shadow experiment)")
local feedback = Instance.new("TextLabel")
feedback.BackgroundTransparency = 1
feedback.TextColor3 = Color3.fromRGB(255, 208, 140)
feedback.TextWrapped = true
feedback.Size = UDim2.new(1, -20, 0, 64)
feedback.Text = "DISABLED: do not enable before independent review."
feedback.Parent = root

local connectedSession = nil
local generation = nil
local sequence = 0
local running = true
local busy = false
local function clearSession(message)
    connectedSession = nil
    generation = nil
    sequence = 0
    tokenInput.Text = ""
    feedback.Text = message or "Disconnected. No commands were received."
end

local function send(path, body, credentialName, credentialValue)
    local headers = { ["Content-Type"] = "application/json" }
    headers[credentialName] = credentialValue
    local ok, response = pcall(function()
        return HttpService:RequestAsync({
            Url = "http://127.0.0.1:" .. tostring(PORT) .. path,
            Method = "POST",
            Headers = headers,
            Body = HttpService:JSONEncode(body),
        })
    end)
    if not ok or type(response) ~= "table" or not response.Success or response.StatusCode ~= 200 then
        return nil
    end
    local decodedOk, decoded = pcall(function()
        return HttpService:JSONDecode(response.Body)
    end)
    if decodedOk and type(decoded) == "table" then return decoded end
    return nil
end

local pairButton = Instance.new("TextButton")
pairButton.Text = "Pair shadow diagnostic (NO WRITES)"
pairButton.Size = UDim2.new(1, -20, 0, 34)
pairButton.Parent = root
pairButton.MouseButton1Click:Connect(function()
    if not ENABLE_SHADOW_TRANSPORT then
        clearSession("DISABLED by source configuration. No connection made.")
        return
    end
    if busy or connectedSession ~= nil then return end
    if type(tokenInput.Text) ~= "string" or #tokenInput.Text < 30 then
        feedback.Text = "Enter the reviewed local pairing token; do not share it."
        return
    end
    busy = true
    local result = send("/pair", {type="pair", protocol=PROTOCOL}, "X-RobloxAI-Token", tokenInput.Text)
    busy = false
    tokenInput.Text = ""
    if result == nil or result.type ~= "paired" or result.protocol ~= PROTOCOL
        or result.commands_enabled ~= false or type(result.session) ~= "string"
        or type(result.scoped_generation) ~= "number" then
        clearSession("Pairing refused. No write was possible.")
        return
    end
    connectedSession = result.session
    generation = result.scoped_generation
    sequence = 0
    feedback.Text = "V2 shadow paired: idle-only connection. No commands supported."
end)

local disconnectButton = Instance.new("TextButton")
disconnectButton.Text = "Disconnect shadow session"
disconnectButton.Size = UDim2.new(1, -20, 0, 34)
disconnectButton.Parent = root
disconnectButton.MouseButton1Click:Connect(function()
    if connectedSession and generation and ENABLE_SHADOW_TRANSPORT then
        sequence += 1
        send("/disconnect", {type="disconnect", seq=sequence, scoped_generation=generation},
            "X-RobloxAI-Session", connectedSession)
    end
    clearSession("Disconnected. Shadow does not queue or edit anything.")
end)

button.Click:Connect(function()
    widget.Enabled = not widget.Enabled
end)

-- The shadow endpoint can only return an idle event. Any other response causes
-- disconnection. No source operations exist anywhere in this plugin.
if ENABLE_SHADOW_TRANSPORT then
task.spawn(function()
    while running do
        task.wait(1.0)
        if ENABLE_SHADOW_TRANSPORT and connectedSession and not busy then
            busy = true
            sequence += 1
            local result = send("/poll", {type="poll", seq=sequence,
                scoped_generation=generation}, "X-RobloxAI-Session", connectedSession)
            busy = false
            if result == nil or result.type ~= "idle" or result.protocol ~= PROTOCOL
                or result.scoped_generation ~= generation or result.commands_enabled ~= false then
                clearSession("Session stale or unexpected response: disconnected.")
            end
        end
    end
end)
end

plugin.Unloading:Connect(function()
    running = false
    clearSession("Unloaded; no source operation was available.")
end)

-- -----------------============================-----------------
-- ROBLOXAI | LOCAL STUDIO BRIDGE PLUGIN
-- File: roblox_plugin/RobloxAI_Bridge.lua
-- Version: 0.1.0  (development Step 13)
-- Description: Pairs Roblox Studio with a local, authenticated Python
--              transport using HttpService and a temporary user token.
--
-- Security and scope:
-- - This source must run as a STUDIO PLUGIN, not a game Script/LocalScript.
-- - The plugin only contacts http://127.0.0.1 at a human-selected port.
-- - The token is entered by the local human and is NOT persisted in Studio.
-- - Polls use strictly increasing per-session sequence numbers.
-- - No script source, hierarchy, game data, or Studio objects are edited.
-- - Step 13 returns permission_denied for ALL read-operation requests;
--   actual project inspection is intentionally reserved for Step 14.
-- - No model text can approve an action, trigger arbitrary Luau, or mutate
--   the place through this plugin.
-- -----------------============================-----------------

local HttpService = game:GetService("HttpService")
-- HttpService supports localhost/127.0.0.1 requests from Studio plugins.

-- ============================================================
-- Fixed protocol capabilities; these are recognized message kinds,
-- not implementations of hierarchy or script inspection yet.
-- ============================================================
local READ_OPERATIONS = {
    "studio.inspect_hierarchy",
    "studio.read_script",
}
local PROTOCOL_VERSION = 1
local POLL_DELAY_SECONDS = 0.6
local MAX_RESPONSE_CHARS = 280000

-- ============================================================
-- Create a small local plugin UI; these GUI objects live in the PLUGIN
-- widget, not in the game's Workspace or saved experience hierarchy.
-- ============================================================
local toolbar = plugin:CreateToolbar("RobloxAI")
local toggle = toolbar:CreateButton("Bridge", "Open RobloxAI local bridge", "")
local widgetInfo = DockWidgetPluginGuiInfo.new(
    Enum.InitialDockState.Right, false, false, 360, 260, 300, 220
)
local widget = plugin:CreateDockWidgetPluginGui("RobloxAIStudioBridgeV1", widgetInfo)
widget.Title = "RobloxAI | Local Bridge"
widget.Enabled = false

local frame = Instance.new("Frame")
frame.BackgroundTransparency = 1
frame.Size = UDim2.fromScale(1, 1)
frame.Parent = widget

local function addLabel(name, y, height, contents)
    -- Centralizes widget styling and avoids writing to the experience.
    local label = Instance.new("TextLabel")
    label.Name = name
    label.BackgroundTransparency = 1
    label.TextXAlignment = Enum.TextXAlignment.Left
    label.TextWrapped = true
    label.TextSize = 13
    label.Font = Enum.Font.SourceSans
    label.Text = contents
    label.Position = UDim2.new(0, 12, 0, y)
    label.Size = UDim2.new(1, -24, 0, height)
    label.Parent = frame
    return label
end

addLabel("Title", 8, 25, "Loopback-only / read handlers disabled")
addLabel("PortLabel", 38, 20, "Python bridge port (default 8765):")
local portInput = Instance.new("TextBox")
portInput.Name = "Port"
portInput.Text = "8765"
portInput.ClearTextOnFocus = false
portInput.Size = UDim2.new(1, -24, 0, 28)
portInput.Position = UDim2.new(0, 12, 0, 59)
portInput.Parent = frame

addLabel("TokenLabel", 94, 20, "Paste the temporary pairing token:")
local tokenInput = Instance.new("TextBox")
tokenInput.Name = "PairingToken"
tokenInput.Text = ""
tokenInput.PlaceholderText = "Token printed by try_studio_bridge.py"
tokenInput.ClearTextOnFocus = false
tokenInput.TextTruncate = Enum.TextTruncate.AtEnd
tokenInput.Size = UDim2.new(1, -24, 0, 28)
tokenInput.Position = UDim2.new(0, 12, 0, 115)
tokenInput.Parent = frame

local connectButton = Instance.new("TextButton")
connectButton.Name = "Connect"
connectButton.Text = "Connect"
connectButton.Position = UDim2.new(0, 12, 0, 152)
connectButton.Size = UDim2.new(0.5, -18, 0, 30)
connectButton.Parent = frame

local disconnectButton = Instance.new("TextButton")
disconnectButton.Name = "Disconnect"
disconnectButton.Text = "Disconnect"
disconnectButton.Position = UDim2.new(0.5, 6, 0, 152)
disconnectButton.Size = UDim2.new(0.5, -18, 0, 30)
disconnectButton.Parent = frame

local statusLabel = addLabel("Status", 192, 55, "Disconnected")
local function status(text)
    statusLabel.Text = text
end

-- ============================================================
-- Ephemeral session and monotonic-sequence state
-- ============================================================
local running = false
local sessionId = nil
local sequence = 0
local secret = nil
local baseURL = nil
local loopGeneration = 0

local function nextSequence()
    -- Counts ALL accepted poll/result/disconnect messages in a session.
    -- Duplicates and old counter values are rejected by Python.
    sequence += 1
    return sequence
end

local function encode(value)
    -- JSONEncode escapes untrusted strings, including request IDs.
    return HttpService:JSONEncode(value)
end

local function send(endpoint, body, headers)
    -- A single outbound localhost-only JSON request; pcall prevents
    -- denied HTTP permissions or connection loss from crashing the plugin.
    local requestHeaders = {
        ["Content-Type"] = "application/json",
        ["X-RobloxAI-Token"] = secret,
    }
    if headers then
        for key, value in pairs(headers) do
            requestHeaders[key] = value
        end
    end
    local ok, response = pcall(function()
        return HttpService:RequestAsync({
            Url = baseURL .. endpoint,
            Method = "POST",
            Headers = requestHeaders,
            Body = body,
        })
    end)
    if not ok or not response or not response.Success then
        return nil, "Local request failed or was rejected"
    end
    if type(response.Body) ~= "string" or #response.Body > MAX_RESPONSE_CHARS then
        return nil, "Unexpected or oversized bridge reply"
    end
    local parsedOk, parsed = pcall(function()
        return HttpService:JSONDecode(response.Body)
    end)
    if not parsedOk or type(parsed) ~= "table" then
        return nil, "Invalid JSON bridge reply"
    end
    return parsed, nil
end

local function connectSession()
    -- Fresh nonce prevents replaying an intercepted previous handshake.
    local hello = encode({
        type = "hello",
        versions = { PROTOCOL_VERSION },
        capabilities = READ_OPERATIONS,
        plugin_version = "0.1.0-step13",
    })
    local reply, err = send("/v1/connect", hello, {
        ["X-RobloxAI-Nonce"] = HttpService:GenerateGUID(false):lower(),
    })
    if not reply then
        return false, err
    end
    if reply.type ~= "connected" or reply.version ~= PROTOCOL_VERSION or type(reply.session_id) ~= "string" then
        return false, "Incompatible Python bridge response"
    end
    sessionId = reply.session_id
    sequence = 0
    return true, nil
end

local function respondWithDisabledRead(request)
    -- IMPORTANT: Luau omits dictionary keys with nil values during
    -- JSONEncode. The strict Python contract instead REQUIRES result:null.
    -- Assemble the fixed JSON envelope with JSONEncode for all dynamic IDs.
    -- No dynamic command body, executable source or target is interpolated.
    if request.operation ~= "studio.inspect_hierarchy" and request.operation ~= "studio.read_script" then
        return false
    end
    if type(request.request_id) ~= "string" or request.version ~= PROTOCOL_VERSION then
        return false
    end
    local resultJSON = '{"type":"response","version":1,"request_id":'
        .. encode(request.request_id)
        .. ',"operation":' .. encode(request.operation)
        .. ',"status":"error","result":null,'
        .. '"error":{"code":"permission_denied",'
        .. '"message":"Step 14 Studio read handlers are not implemented yet"}}'
    local packet = '{"type":"result","session_id":' .. encode(sessionId)
        .. ',"sequence":' .. tostring(nextSequence())
        .. ',"response":' .. resultJSON .. '}'
    local reply = send("/v1/result", packet)
    return reply ~= nil and reply.type == "ack"
end

local function pollLoop(generation)
    -- Plugin-initiated polling avoids inbound sockets/ports within Studio.
    -- Everything here operates on transport messages, NOT on the game tree.
    while running and loopGeneration == generation do
        if sessionId == nil then
            local success, err = connectSession()
            if success then
                status("Paired with 127.0.0.1 (read handlers disabled)")
            else
                status("Pairing failed; retrying. " .. tostring(err))
                task.wait(1.5)
                continue
            end
        end
        local reply, err = send("/v1/poll", encode({
            type = "poll", session_id = sessionId, sequence = nextSequence(),
        }))
        if not reply then
            -- Any stale/restarted Python session requires a new handshake.
            sessionId = nil
            status("Disconnected from Python; retrying. " .. tostring(err))
            task.wait(1.5)
            continue
        end
        if reply.type == "request" then
            local acknowledged = respondWithDisabledRead(reply)
            if not acknowledged then
                status("Unexpected or invalid read request; connection reset")
                sessionId = nil
            end
        elseif reply.type ~= "idle" or reply.version ~= PROTOCOL_VERSION then
            sessionId = nil
            status("Unsupported Python response; reconnecting")
        end
        task.wait(POLL_DELAY_SECONDS)
    end
end

connectButton.MouseButton1Click:Connect(function()
    if running then
        status("Already connecting or connected")
        return
    end
    local parsedPort = tonumber(portInput.Text)
    if parsedPort == nil or parsedPort % 1 ~= 0 or parsedPort < 1024 or parsedPort > 65535 then
        status("Enter a TCP port from 1024 to 65535")
        return
    end
    local enteredToken = tokenInput.Text
    if #enteredToken < 32 or #enteredToken > 128 or enteredToken:find("%s") then
        status("Paste the temporary 32+ character pairing token")
        return
    end
    -- Restrict all requests to the same machine, no arbitrary URL input.
    secret = enteredToken
    tokenInput.Text = ""  -- Never persist the secret in the widget.
    baseURL = "http://127.0.0.1:" .. tostring(parsedPort)
    running = true
    loopGeneration += 1
    local generation = loopGeneration
    status("Connecting to local Python bridge...")
    task.spawn(function()
        pollLoop(generation)
    end)
end)

disconnectButton.MouseButton1Click:Connect(function()
    running = false
    loopGeneration += 1
    if sessionId ~= nil then
        send("/v1/disconnect", encode({
            type = "disconnect", session_id = sessionId, sequence = nextSequence(),
        }))
    end
    sessionId = nil
    secret = nil
    status("Disconnected; temporary secret cleared")
end)

toggle.Click:Connect(function()
    widget.Enabled = not widget.Enabled
end)

-- If Studio unloads the plugin, stop scheduling further polls.
plugin.Unloading:Connect(function()
    running = false
    loopGeneration += 1
    sessionId = nil
    secret = nil
end)

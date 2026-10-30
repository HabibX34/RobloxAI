-- -----------------============================-----------------
-- ROBLOXAI | LOCAL STUDIO BRIDGE PLUGIN
-- File: studio_plugin/RobloxAI_Bridge.lua
-- Version: 0.2.1  (Step 14 high-contrast UI hotfix)
-- Description: Pairs Roblox Studio with a local, authenticated Python
--              transport using HttpService and a temporary user token.
--              Adds verified-schema, read-only inspection results.
--
-- Security and scope:
-- - This source must run as a STUDIO PLUGIN, not a game Script/LocalScript.
-- - The plugin only contacts http://127.0.0.1 at a human-selected port.
-- - The token is entered by the local human and is NOT persisted in Studio.
-- - Polls use strictly increasing per-session sequence numbers.
-- - Reads existing hierarchy/editor source; no Studio objects are edited.
-- - Step 14 implements BOUNDED READ-ONLY hierarchy and script inspection.
-- - ScriptEditorService:GetEditorSource sees current editor text.
-- - SHA-256 is computed from exact UTF-8 bytes without script execution.
-- - No model text can approve an action, trigger arbitrary Luau, or mutate
--   the place through this plugin.
-- -----------------============================-----------------

local HttpService = game:GetService("HttpService")
-- HttpService supports localhost/127.0.0.1 requests from Studio plugins.

-- ============================================================
-- Fixed protocol capabilities; supported read-only inspection operations.
-- ============================================================
local READ_OPERATIONS = {
    "studio.inspect_hierarchy",
    "studio.read_script",
}
local PROTOCOL_VERSION = 1
local POLL_DELAY_SECONDS = 0.6
local MAX_RESPONSE_CHARS = 280000

-- ============================================================
-- High-contrast local plugin UI. The colors are explicit so text and controls
-- stay readable in Roblox Studio's dark AND light themes. This section only
-- creates PluginGui presentation objects; it never edits the saved game.
-- ============================================================
local toolbar = plugin:CreateToolbar("RobloxAI")
local toggle = toolbar:CreateButton("Bridge", "Open RobloxAI local bridge", "")
local widgetInfo = DockWidgetPluginGuiInfo.new(
    Enum.InitialDockState.Right, false, false, 390, 320, 310, 280
)
local widget = plugin:CreateDockWidgetPluginGui("RobloxAIStudioBridgeV1", widgetInfo)
widget.Title = "RobloxAI | Local Bridge"
widget.Enabled = false

-- Match the independently tested CAS Lab high-contrast palette. Colors only:
-- these constants neither change the HTTP bridge nor expand its capabilities.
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

local function addLabel(name, y, height, contents)
    -- Centralizes contrasting text styles for every read-only widget label.
    local label = Instance.new("TextLabel")
    label.Name = name
    label.BackgroundTransparency = 1
    label.TextColor3 = TEXT
    label.TextXAlignment = Enum.TextXAlignment.Left
    label.TextYAlignment = Enum.TextYAlignment.Top
    label.TextWrapped = true
    label.TextSize = 14
    label.Font = Enum.Font.Gotham
    label.Text = contents
    label.Position = UDim2.new(0, 12, 0, y)
    label.Size = UDim2.new(1, -24, 0, height)
    label.Parent = frame
    return label
end

local heading = addLabel("Title", 10, 30, "Loopback-only / read-only inspection")
heading.TextColor3 = STATUS_WARNING
local portLabel = addLabel("PortLabel", 47, 22, "Python bridge port (default 8765):")
portLabel.TextColor3 = MUTED_TEXT

local portInput = Instance.new("TextBox")
portInput.Name = "Port"
portInput.Text = "8765"
portInput.ClearTextOnFocus = false
portInput.BackgroundColor3 = INPUT_BACKGROUND
portInput.BorderSizePixel = 0
portInput.TextColor3 = TEXT
portInput.PlaceholderColor3 = MUTED_TEXT
portInput.TextXAlignment = Enum.TextXAlignment.Left
portInput.TextSize = 16
portInput.Font = Enum.Font.Gotham
portInput.Size = UDim2.new(1, -24, 0, 34)
portInput.Position = UDim2.new(0, 12, 0, 72)
portInput.Parent = frame

local tokenLabel = addLabel("TokenLabel", 115, 22, "Paste the temporary pairing token:")
tokenLabel.TextColor3 = MUTED_TEXT
local tokenInput = Instance.new("TextBox")
tokenInput.Name = "PairingToken"
tokenInput.Text = ""
tokenInput.PlaceholderText = "Token printed by the local Python bridge"
tokenInput.ClearTextOnFocus = false
tokenInput.TextTruncate = Enum.TextTruncate.AtEnd
tokenInput.BackgroundColor3 = INPUT_BACKGROUND
tokenInput.BorderSizePixel = 0
tokenInput.TextColor3 = TEXT
tokenInput.PlaceholderColor3 = MUTED_TEXT
tokenInput.TextXAlignment = Enum.TextXAlignment.Left
tokenInput.TextSize = 15
tokenInput.Font = Enum.Font.Gotham
tokenInput.Size = UDim2.new(1, -24, 0, 34)
tokenInput.Position = UDim2.new(0, 12, 0, 139)
tokenInput.Parent = frame

local connectButton = Instance.new("TextButton")
connectButton.Name = "Connect"
connectButton.Text = "Connect"
connectButton.Position = UDim2.new(0, 12, 0, 187)
connectButton.Size = UDim2.new(0.5, -18, 0, 38)
connectButton.BackgroundColor3 = BUTTON_BACKGROUND
connectButton.BorderSizePixel = 0
connectButton.TextColor3 = TEXT
connectButton.TextSize = 15
connectButton.Font = Enum.Font.Gotham
connectButton.AutoButtonColor = true
connectButton.Parent = frame

local disconnectButton = Instance.new("TextButton")
disconnectButton.Name = "Disconnect"
disconnectButton.Text = "Disconnect"
disconnectButton.Position = UDim2.new(0.5, 6, 0, 187)
disconnectButton.Size = UDim2.new(0.5, -18, 0, 38)
disconnectButton.BackgroundColor3 = BUTTON_BACKGROUND
disconnectButton.BorderSizePixel = 0
disconnectButton.TextColor3 = TEXT
disconnectButton.TextSize = 15
disconnectButton.Font = Enum.Font.Gotham
disconnectButton.AutoButtonColor = true
disconnectButton.Parent = frame

local statusLabel = addLabel("Status", 239, 70, "Disconnected")
statusLabel.Size = UDim2.new(1, -24, 1, -248)
statusLabel.TextColor3 = MUTED_TEXT
local function status(text)
    statusLabel.Text = text
    -- Color coding is a visual aid only; never affects pairing or permissions.
    if string.find(text, "Paired with", 1, true) then
        statusLabel.TextColor3 = STATUS_OK
    elseif string.find(text, "failed", 1, true)
        or string.find(text, "blocked", 1, true)
        or string.find(text, "retrying", 1, true)
        or string.find(text, "invalid", 1, true)
        or string.find(text, "Enter a TCP", 1, true)
        or string.find(text, "Paste the", 1, true) then
        statusLabel.TextColor3 = STATUS_WARNING
    else
        statusLabel.TextColor3 = MUTED_TEXT
    end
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
        plugin_version = "0.2.0-step14",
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

-- ============================================================
-- Strict, intentionally READ-ONLY Roblox Instance inspection helpers
-- ============================================================
-- The Python bridge already authenticates and validates requests. The plugin
-- independently rejects malformed/unexpected fields before touching Studio.
-- A message NEVER contains Luau source to evaluate or permission to write.
local ALLOWED_ROOTS = {
    game = true, Workspace = true, ReplicatedStorage = true,
    ReplicatedFirst = true, ServerScriptService = true, ServerStorage = true,
    StarterPlayer = true, StarterGui = true, StarterPack = true,
    Lighting = true, SoundService = true, Teams = true, Players = true,
    TestService = true, Chat = true, TextChatService = true,
}
local MAX_NODES = 500
local MAX_DEPTH = 6
local MAX_SOURCE_BYTES = 65536
local MAX_RESULT_BYTES = 250000  -- Below Python's 256-KiB reply cap.
local MAX_PATH_SEGMENTS = 12
local ScriptEditorService = game:GetService("ScriptEditorService")

local function safeSegment(segment)
    -- On-wire paths use literal instance names, never expressions. Match
    -- Python's strict NFC normalization before returning a node or target.
    return type(segment) == "string"
        and #segment > 0 and #segment <= 400  -- UTF-8 codepoint limit below.
        and utf8.len(segment) ~= nil and utf8.len(segment) <= 100
        and utf8.nfcnormalize(segment) == segment
        and segment ~= "." and segment ~= ".."
        and not segment:find("[/\\%c]")
        and not segment:match("^%s") and not segment:match("%s$")
end

local function isValidRequest(request)
    if type(request) ~= "table" or request.type ~= "request"
        or request.version ~= PROTOCOL_VERSION or type(request.request_id) ~= "string"
        or not request.request_id:match("^[0-9a-f%-]+$")
        or #request.request_id ~= 36 then
        return false
    end
    if request.operation ~= "studio.inspect_hierarchy"
        and request.operation ~= "studio.read_script" then
        return false
    end
    for key in pairs(request) do
        if key ~= "type" and key ~= "version" and key ~= "request_id"
            and key ~= "operation" and key ~= "target" and key ~= "parameters" then
            return false
        end
    end
    local target = request.target
    if type(target) ~= "table" or #target < 1 or #target > MAX_PATH_SEGMENTS
        or not ALLOWED_ROOTS[target[1]] then
        return false
    end
    for index, segment in ipairs(target) do
        if not safeSegment(segment) or index > MAX_PATH_SEGMENTS then
            return false
        end
    end
    if request.operation == "studio.read_script" then
        if #target < 2 or target[1] == "game" then return false end
        if type(request.parameters) ~= "table" or next(request.parameters) ~= nil then return false end
    else
        if target[1] == "game" and #target ~= 1 then return false end
        local parameters = request.parameters
        if type(parameters) ~= "table" or type(parameters.max_depth) ~= "number"
            or parameters.max_depth % 1 ~= 0 or parameters.max_depth < 1
            or parameters.max_depth > MAX_DEPTH then return false end
        for key in pairs(parameters) do
            if key ~= "max_depth" then return false end
        end
    end
    return true
end

local function appendPath(base, name)
    local path = table.clone(base)
    table.insert(path, name)
    return path
end

local function resolveTarget(path)
    -- FindFirstChild is READ-ONLY. GetService might instantiate a service,
    -- which is unnecessary here. Never create missing hierarchy members.
    if path[1] == "game" then
        return game, nil
    end
    local parent = game
    for _, name in ipairs(path) do
        local matches = 0
        local selected = nil
        for _, child in ipairs(parent:GetChildren()) do
            if child.Name == name then
                matches += 1
                selected = child
                if matches > 1 then return nil, "target_changed" end
            end
        end
        if not selected then return nil, "target_not_found" end
        parent = selected
    end
    return parent, nil
end

local function inspectHierarchy(instance, root, depthLimit)
    -- Breadth-first: root is the FIRST node, and each descendant has
    -- exactly one canonical path. Never mutate any found Instance.
    local queue = {{ instance = instance, path = root, depth = 0 }}
    local cursor = 1
    local nodes = {}
    local truncated = false
    while cursor <= #queue and #nodes < MAX_NODES do
        local entry = queue[cursor]
        cursor += 1
        local children = entry.instance:GetChildren()
        if #children > 1000000 then return nil, "internal_error" end
        nodes[#nodes + 1] = {
            path = entry.path,
            class_name = entry.instance.ClassName,
            child_count = #children,
        }
        if entry.depth >= depthLimit or (root[1] == "game") then
            if #children > 0 then truncated = true end
        else
            -- Stable ordering ensures previews do not depend on Roblox's
            -- incidental GetChildren() enumeration order.
            table.sort(children, function(a, b) return a.Name < b.Name end)
            local lastName = nil
            for _, child in ipairs(children) do
                if child.Name == lastName then
                    -- Two siblings with the same name cannot be represented
                    -- by an unambiguous path: report an error, never guess.
                    return nil, "target_changed"
                end
                lastName = child.Name
                if safeSegment(child.Name)
                    and #entry.path < MAX_PATH_SEGMENTS then
                    if #queue < MAX_NODES then
                        queue[#queue + 1] = {
                            instance = child, path = appendPath(entry.path, child.Name),
                            depth = entry.depth + 1,
                        }
                    else
                        truncated = true
                    end
                else
                    truncated = true
                end
            end
        end
        -- Queue never exceeds MAX_NODES; any unqueued descendants are
        -- represented by truncated=true instead of an oversized reply.
    end
    if cursor <= #queue then truncated = true end
    return { root = root, nodes = nodes, truncated = truncated }, nil
end

-- ============================================================
-- SHA-256 of exact UTF-8 bytes (Luau has bit32 but no required hash API)
-- ============================================================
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

-- Known SHA-256 test vectors run ONCE in the real Luau runtime. If the
-- plugin's hash arithmetic is incorrect, it must never report a claimed
-- verified script digest to Python. (Transport pairing can still work.)
local HASH_SELF_TEST_OK =
    sha256("") == "e3b0c44298fc1c149afbf4c8996fb92427ae41e4649b934ca495991b7852b855"
    and sha256("abc") == "ba7816bf8f01cfea414140de5dae2223b00361a396177a9cb410ff61f20015ad"
if not HASH_SELF_TEST_OK then
    status("SHA-256 self-test failed; no Studio reads will be returned")
end

local function readEditorScript(instance, target)
    if not instance:IsA("LuaSourceContainer") then
        return nil, "not_script"
    end
    -- IMPORTANT: GetEditorSource includes unsaved edits in a Studio tab,
    -- unlike direct Script.Source. Never call UpdateSourceAsync here.
    local ok, source = pcall(function()
        return ScriptEditorService:GetEditorSource(instance)
    end)
    if not ok then return nil, "permission_denied" end
    if type(source) ~= "string" or #source > MAX_SOURCE_BYTES or utf8.len(source) == nil then
        return nil, "permission_denied"
    end
    return {
        target = target,
        class_name = instance.ClassName,
        source = source,
        sha256 = sha256(source),
    }, nil
end

local function responsePacket(request, result, errorCode)
    -- Python demands JSON null for the unused result/error member.
    -- HttpService:JSONEncode drops keys whose Luau value is nil, so the
    -- strict envelope is assembled with encoded dynamic values only.
    local base = '{"type":"response","version":1,"request_id":' .. encode(request.request_id)
        .. ',"operation":' .. encode(request.operation)
    if errorCode ~= nil then
        local messages = {
            target_not_found = "Requested Studio object does not exist",
            target_changed = "Instance path is ambiguous or changed",
            not_script = "Requested target is not a Luau script",
            permission_denied = "Studio source is unavailable or exceeds the read limit",
            internal_error = "Read-only inspection failed; see Studio Output",
        }
        local message = messages[errorCode] or messages.internal_error
        return base .. ',"status":"error","result":null,"error":'
            .. encode({code = errorCode, message = message}) .. '}'
    end
    return base .. ',"status":"ok","result":' .. encode(result) .. ',"error":null}'
end

local function respondWithReadResult(request)
    -- Validating twice (Python and Luau) prevents invalid packet content
    -- from being treated as an authorized action. Never run code/edits.
    if not isValidRequest(request) then return false end
    if not HASH_SELF_TEST_OK then
        local packet = '{"type":"result","session_id":' .. encode(sessionId)
            .. ',"sequence":' .. tostring(nextSequence())
            .. ',"response":' .. responsePacket(request, nil, "internal_error") .. '}'
        local reply = send("/v1/result", packet)
        return reply ~= nil and reply.type == "ack"
    end
    local success, result, errorCode = pcall(function()
        local instance, lookupError = resolveTarget(request.target)
        if not instance then return nil, lookupError end
        if request.operation == "studio.read_script" then
            return readEditorScript(instance, request.target)
        end
        return inspectHierarchy(instance, request.target, request.parameters.max_depth)
    end)
    if not success then
        warn("RobloxAI read-only request failed without modifying the place")
        result, errorCode = nil, "internal_error"
    end
    local replyJSON = responsePacket(request, result, errorCode)
    -- Check the entire reply's encoded byte size, not merely the source.
    -- For hierarchy overflow, trim trailing nodes and explicitly flag it.
    if #replyJSON > MAX_RESULT_BYTES and result and result.nodes then
        while #replyJSON > MAX_RESULT_BYTES and #result.nodes > 1 do
            table.remove(result.nodes)
            result.truncated = true
            replyJSON = responsePacket(request, result, nil)
        end
    end
    if #replyJSON > MAX_RESULT_BYTES then
        replyJSON = responsePacket(request, nil, "internal_error")
    end
    local packet = '{"type":"result","session_id":' .. encode(sessionId)
        .. ',"sequence":' .. tostring(nextSequence())
        .. ',"response":' .. replyJSON .. '}'
    local reply = send("/v1/result", packet)
    return reply ~= nil and reply.type == "ack"
end

local function pollLoop(generation)
    -- Plugin-initiated polling avoids inbound sockets/ports within Studio.
    -- Read handlers access Studio state but never mutate game objects.
    while running and loopGeneration == generation do
        if sessionId == nil then
            local success, err = connectSession()
            if success then
                if HASH_SELF_TEST_OK then
                    status("Paired with 127.0.0.1 (read-only inspection enabled)")
                else
                    status("Paired, but SHA-256 self-test failed; all reads blocked")
                end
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
            local acknowledged = respondWithReadResult(reply)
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

-- ============================================================================
-- ROBLOXAI | TRUSTED LOCAL EDITOR PLUGIN — CHOICE A
-- File: studio_plugin/RobloxAI_Trusted_Local_Editor.lua
-- Purpose: Paired bounded reads and one-shot conditional editor replacements.
-- Trust: Local PC/operator/plugin; no platform attestation or host-crash fence.
-- No loadstring, require, arbitrary evaluation, save or publish operation.
-- ============================================================================
if not plugin then return end
local HttpService = game:GetService("HttpService")
local ScriptEditorService = game:GetService("ScriptEditorService")
local RunService = game:GetService("RunService")
local PROTOCOL = "robloxai-trusted-local-editor-v1"
local MAX_SOURCE = 16384
local MAX_CALLBACKS = 16
local MAX_SPENT = 128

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



local hashOK = sha256("") == "e3b0c44298fc1c149afbf4c8996fb92427ae41e4649b934ca495991b7852b855"
    and sha256("abc") == "ba7816bf8f01cfea414140de5dae2223b00361a396177a9cb410ff61f20015ad"

local function exact(value, fields)
    if type(value) ~= "table" then return false end
    local count = 0
    for key in pairs(value) do
        if not fields[key] then return false end
        count += 1
    end
    local wanted = 0
    for key in pairs(fields) do
        wanted += 1
        if value[key] == nil then return false end
    end
    return count == wanted
end

local function uuid(value)
    if type(value) ~= "string" or #value ~= 36 or not value:match("^[0-9a-f%-]+$") then return false end
    return value:sub(9,9) == "-" and value:sub(14,14) == "-" and value:sub(19,19) == "-"
        and value:sub(24,24) == "-" and value:sub(15,15) == "4"
        and value:sub(20,20):match("[89ab]") ~= nil and #value:gsub("-", "") == 32
end

local function samePath(left, right)
    if type(left) ~= "table" or type(right) ~= "table" or #left ~= #right then return false end
    for i, part in ipairs(left) do if part ~= right[i] then return false end end
    return true
end

local function pathValid(path)
    if type(path) ~= "table" or #path < 2 or #path > 12 then return false end
    local roots = {ServerStorage=true, ServerScriptService=true, ReplicatedStorage=true,
        ReplicatedFirst=true, StarterPlayer=true, StarterGui=true, StarterPack=true, Workspace=true,
        Lighting=true, SoundService=true, Teams=true, Players=true, TestService=true, Chat=true, TextChatService=true}
    if not roots[path[1]] then return false end
    local n = 0
    for key, part in pairs(path) do
        if type(key) ~= "number" or key % 1 ~= 0 or key < 1 or key > #path then return false end
        if type(part) ~= "string" or #part == 0 or #part > 400 or utf8.len(part) == nil
            or utf8.len(part) > 100 or utf8.nfcnormalize(part) ~= part
            or part == "." or part == ".." or part:find("[/\\%c]")
            or part:match("^%s") or part:match("%s$") then return false end
        n += 1
    end
    return n == #path
end

local function resolve(path)
    if not pathValid(path) then return nil end
    local parent = game
    for _, name in ipairs(path) do
        local found = nil
        for _, child in ipairs(parent:GetChildren()) do
            if child.Name == name then
                if found then return nil end
                found = child
            end
        end
        if not found then return nil end
        parent = found
    end
    return parent
end

local function placeClaim()
    return {place_id=game.PlaceId, universe_id=game.GameId, place_name=game.Name}
end

local function samePlace(left, right)
    return exact(left, {place_id=true, universe_id=true, place_name=true})
        and exact(right, {place_id=true, universe_id=true, place_name=true})
        and left.place_id == right.place_id and left.universe_id == right.universe_id
        and left.place_name == right.place_name
end

local toolbar = plugin:CreateToolbar("RobloxAI")
local toggle = toolbar:CreateButton("Local Editor", "Trusted local Studio editor", "")
local info = DockWidgetPluginGuiInfo.new(Enum.InitialDockState.Right, false, false, 430, 470, 370, 420)
local widget = plugin:CreateDockWidgetPluginGuiAsync("RobloxAITrustedLocalEditorV1", info)
widget.Title = "RobloxAI | Trusted Local Editor"
widget.Enabled = false
local frame = Instance.new("Frame")
frame.BackgroundColor3 = Color3.fromRGB(25,29,37)
frame.Size = UDim2.fromScale(1,1)
frame.Parent = widget

local function label(name, y, height, text)
    local x = Instance.new("TextLabel")
    x.Name, x.Text = name, text
    x.Position, x.Size = UDim2.new(0,12,0,y), UDim2.new(1,-24,0,height)
    x.BackgroundTransparency, x.TextColor3 = 1, Color3.fromRGB(239,244,251)
    x.TextXAlignment, x.TextYAlignment = Enum.TextXAlignment.Left, Enum.TextYAlignment.Top
    x.TextSize, x.Font, x.TextWrapped = 14, Enum.Font.Gotham, true
    x.Parent = frame
    return x
end
local function input(name, y, text)
    local x = Instance.new("TextBox")
    x.Name, x.Text = name, text
    x.Position, x.Size = UDim2.new(0,12,0,y), UDim2.new(1,-24,0,30)
    x.BackgroundColor3, x.TextColor3 = Color3.fromRGB(46,56,72), Color3.fromRGB(239,244,251)
    x.TextSize, x.Font, x.ClearTextOnFocus = 14, Enum.Font.Gotham, false
    x.TextTruncate = Enum.TextTruncate.AtEnd
    x.Parent = frame
    return x
end
local function button(name, y, text)
    local x = Instance.new("TextButton")
    x.Name, x.Text = name, text
    x.Position, x.Size = UDim2.new(0,12,0,y), UDim2.new(1,-24,0,32)
    x.BackgroundColor3, x.TextColor3 = Color3.fromRGB(57,75,98), Color3.fromRGB(239,244,251)
    x.TextSize, x.Font = 14, Enum.Font.Gotham
    x.Parent = frame
    return x
end
label("Trust", 8, 42, "Trusted local Studio. Only the selected scope can be edited. Pairing alone leaves edits disarmed.")
label("ReadPortLabel", 55, 20, "Read port")
local readPort = input("ReadPort", 77, "8765")
label("EditorPortLabel", 111, 20, "Editor port")
local editorPort = input("EditorPort", 133, "8767")
label("PairingLabel", 167, 20, "Temporary pairing code (read token | editor token)")
local codeInput = input("PairingCode", 189, "")
local connect = button("Connect", 225, "Connect")
local arm = button("ArmScope", 263, "Arm selected scope")
local disconnect = button("Disconnect", 301, "Disconnect / stop")
local scopeLabel = label("Scope", 340, 55, "No scope selected")
local status = label("Status", 399, 65, "Disconnected; edits disarmed")

local running, armed, generation = false, false, 0
local readToken, editorToken, readSession, editorSession, context, scope = nil,nil,nil,nil,nil,nil
local readURL, editorURL, readSequence, editorSequence = nil,nil,0,0
local spent, spentCount = {}, 0
local pinnedTargets = {}
local peerNonce = HttpService:GenerateGUID(false):lower()

local function clear(message)
    -- Immediate local revocation. An in-flight editor commit can still
    -- finish after the last callback check: the declared choice-A limit.
    generation += 1
    running, armed = false, false
    readToken, editorToken, readSession, editorSession, context, scope = nil,nil,nil,nil,nil,nil
    pinnedTargets = {}
    codeInput.Text, scopeLabel.Text = "", "No scope selected"
    arm.Text, status.Text = "Arm selected scope", message
end

local function post(base, route, body, header, secret)
    local ok, response = pcall(function()
        return HttpService:RequestAsync({Url=base..route, Method="POST",
            Headers={["Content-Type"]="application/json", [header]=secret},
            Body=type(body)=="string" and body or HttpService:JSONEncode(body)})
    end)
    if not ok or not response or not response.Success or type(response.Body) ~= "string"
        or #response.Body > 256000 then return nil end
    local parsedOK, parsed = pcall(function() return HttpService:JSONDecode(response.Body) end)
    if not parsedOK or type(parsed) ~= "table" then return nil end
    return parsed
end

local function matchesContext(value)
    return exact(value, {host_epoch=true, plugin_nonce=true, read_session_id=true}) and context
        and value.host_epoch == context.host_epoch and value.plugin_nonce == peerNonce
        and value.read_session_id == readSession
end

local function permitted(path, className)
    if not scope or not pathValid(path) then return false end
    for _, target in ipairs(scope.targets) do
        if samePath(path, target.path) and className == target.class_name then return true end
    end
    return false
end

local function selectedInstance(path)
    local key = HttpService:JSONEncode(path)
    local selected = pinnedTargets[key]
    if not selected or resolve(path) ~= selected.instance then return nil end
    return selected
end

local function readPacket(request)
    if not exact(request, {type=true,version=true,request_id=true,operation=true,target=true,parameters=true})
        or request.type ~= "request" or request.version ~= 1 or not uuid(request.request_id)
        or request.operation ~= "studio.read_script" or not pathValid(request.target)
        or type(request.parameters) ~= "table" or next(request.parameters) ~= nil then return nil end
    local obj = resolve(request.target)
    local result, errorCode = nil, "target_not_found"
    if obj and (not permitted(request.target, obj.ClassName) or not selectedInstance(request.target)) then errorCode = "target_changed"
    elseif obj then
        local ok, text = pcall(function() return ScriptEditorService:GetEditorSource(obj) end)
        if ok and type(text)=="string" and #text<=MAX_SOURCE and utf8.len(text) then
            result = {target=request.target,class_name=obj.ClassName,source=text,sha256=sha256(text)}
        else errorCode = "permission_denied" end
    end
    local base = '{"type":"response","version":1,"request_id":'..HttpService:JSONEncode(request.request_id)
        ..',"operation":"studio.read_script"'
    if result then return base..',"status":"ok","result":'..HttpService:JSONEncode(result)..',"error":null}' end
    return base..',"status":"error","result":null,"error":'
        ..HttpService:JSONEncode({code=errorCode,message="Selected source is unavailable"})..'}'
end

local COMMAND_FIELDS = {protocol=true,type=true,transaction_id=true,request_id=true,context=true,
    target=true,class_name=true,project=true,expected_sha256=true,proposed_sha256=true,
    expected_source=true,proposed_source=true,lease_ms=true,instance_nonce=true}

local function apply(command, pollStarted, ownGeneration)
    local outcome, code = "denied", "invalid_command"
    if not exact(command, COMMAND_FIELDS) or command.protocol ~= PROTOCOL or command.type ~= "replace_source"
        or not uuid(command.transaction_id) or not uuid(command.request_id) or not matchesContext(command.context)
        or command.project ~= scope.project or not permitted(command.target, command.class_name)
        or type(command.expected_source) ~= "string" or type(command.proposed_source) ~= "string"
        or #command.expected_source > MAX_SOURCE or #command.proposed_source > MAX_SOURCE
        or not utf8.len(command.expected_source) or not utf8.len(command.proposed_source)
        or type(command.lease_ms) ~= "number" or command.lease_ms % 1 ~= 0
        or command.lease_ms < 1 or command.lease_ms > 5000
        or command.expected_sha256 ~= sha256(command.expected_source)
        or command.proposed_sha256 ~= sha256(command.proposed_source)
        or command.expected_source == command.proposed_source then return outcome, code end
    if spent[command.request_id] or spentCount >= MAX_SPENT then return "denied", "session_stopped" end
    spent[command.request_id], spentCount = true, spentCount+1
    local selected = selectedInstance(command.target)
    if not selected or selected.nonce ~= command.instance_nonce then return "denied", "scope_changed" end
    local obj = selected.instance
    local deadline = pollStarted + command.lease_ms/1000
    local selectedPlace = scope.place
    local ownRead, ownEditor = readSession, editorSession
    local callbacks, offered, failure = 0, false, nil
    local function guard()
        if not running or not armed or generation ~= ownGeneration
            or readSession ~= ownRead or editorSession ~= ownEditor then return "session_stopped" end
        if os.clock() >= deadline then return "lease_expired" end
        if RunService:IsRunning() or not samePlace(placeClaim(), selectedPlace)
            or resolve(command.target) ~= obj or not obj or obj.ClassName ~= command.class_name
            or not permitted(command.target, obj.ClassName) or selectedInstance(command.target) ~= selected
            or selected.nonce ~= command.instance_nonce then return "scope_changed" end
        return nil
    end
    failure = guard()
    if failure then return "denied", failure end
    local ok = pcall(function()
        ScriptEditorService:UpdateSourceAsync(obj, function(current)
            -- Non-yielding callback: repeat every condition on EVERY retry.
            -- No network call or authority lookup is attempted in here.
            callbacks += 1
            failure = guard()
            if callbacks > MAX_CALLBACKS then failure = "callback_limit" end
            if failure then return nil end
            if current ~= command.expected_source then
                failure = "source_conflict"
                return nil
            end
            offered = true
            return command.proposed_source
        end)
    end)
    if not ok then return "unknown", "editor_error" end
    if failure then
        -- nil cancels the update; a later retry never inherits an earlier
        -- callback's checks. Host independently observes current bytes.
        return failure == "source_conflict" and "conflict" or "denied", failure
    end
    local readOK, observed = pcall(function() return ScriptEditorService:GetEditorSource(obj) end)
    if not offered or not readOK or observed ~= command.proposed_source or guard() then
        return "unknown", "postcheck_failed"
    end
    return "applied", "source_updated"
end

local function sequenceBody(extra)
    editorSequence += 1
    local body = {protocol=PROTOCOL,context=context,sequence=editorSequence}
    for key, value in pairs(extra or {}) do body[key] = value end
    return body
end

local function pollLoop(ownGeneration)
    while running and generation == ownGeneration do
        readSequence += 1
        local readReply = post(readURL,"/v1/poll",{type="poll",session_id=readSession,sequence=readSequence},
            "X-RobloxAI-Token",readToken)
        if generation ~= ownGeneration then return end
        if not readReply then clear("Read connection closed; edits disarmed"); return end
        if readReply.type == "request" then
            local response = readPacket(readReply)
            if not response then clear("Read scope/request rejected; edits disarmed"); return end
            readSequence += 1
            local payload = '{"type":"result","session_id":'..HttpService:JSONEncode(readSession)
                ..',"sequence":'..tostring(readSequence)..',"response":'..response..'}'
            if not post(readURL,"/v1/result",payload,"X-RobloxAI-Token",readToken) then
                clear("Read result rejected; edits disarmed"); return
            end
        elseif readReply.type ~= "idle" then clear("Read protocol rejected"); return end
        local pollStarted = os.clock()
        local reply = post(editorURL,"/editor/poll",sequenceBody(),"X-RobloxAI-Editor-Session",editorSession)
        if generation ~= ownGeneration then return end
        if not reply or reply.protocol ~= PROTOCOL then clear("Editor connection closed; edits disarmed"); return end
        if reply.type == "replace_source" then
            local outcome, code = apply(reply,pollStarted,ownGeneration)
            if generation ~= ownGeneration then return end
            local result = post(editorURL,"/editor/result",sequenceBody({request_id=reply.request_id,
                transaction_id=reply.transaction_id,outcome=outcome,code=code}),
                "X-RobloxAI-Editor-Session",editorSession)
            if generation ~= ownGeneration then return end
            if not result then clear("Outcome uncertain; do not replay"); return end
            status.Text = outcome..": "..code.." (host readback still required)"
        elseif reply.type ~= "idle" then clear("Editor protocol rejected"); return end
        task.wait(.15)
    end
end

connect.MouseButton1Click:Connect(function()
    if running then return end
    if not hashOK or RunService:IsRunning() then status.Text="Editor unavailable in this mode"; return end
    local r, e = tonumber(readPort.Text), tonumber(editorPort.Text)
    local parts = string.split(codeInput.Text, "|")
    if not r or not e or r%1~=0 or e%1~=0 or r<1024 or e<1024 or r>65535 or e>65535 or r==e
        or #parts~=2 or #parts[1]<32 or #parts[2]<32 or #parts[1]>128 or #parts[2]>128 then
        status.Text="Enter valid ports and pairing code"; return
    end
    generation += 1
    local ownGeneration = generation
    running, armed = true, false
    readToken, editorToken = parts[1],parts[2]
    codeInput.Text = ""
    readURL, editorURL = "http://127.0.0.1:"..r, "http://127.0.0.1:"..e
    task.spawn(function()
        -- The nonce header is unique to this actual read-peer handshake.
        local ok, response = pcall(function()
            return HttpService:RequestAsync({Url=readURL.."/v1/connect",Method="POST",
                Headers={["Content-Type"]="application/json",["X-RobloxAI-Token"]=readToken,
                    ["X-RobloxAI-Nonce"]=HttpService:GenerateGUID(false):lower()},
                Body=HttpService:JSONEncode({type="hello",versions={1},capabilities={"studio.read_script"},
                    plugin_version="trusted-local-editor-v1"})})
        end)
        if generation ~= ownGeneration then return end
        local parsedOK, readHello = pcall(function() return HttpService:JSONDecode(response.Body) end)
        if not ok or not response or not response.Success or not parsedOK or not uuid(readHello.session_id) then
            clear("Read pairing failed; edits disarmed"); return
        end
        readSession, readSequence = readHello.session_id, 0
        local hello = post(editorURL,"/editor/pair",{protocol=PROTOCOL,plugin_nonce=peerNonce,
            read_session_id=readSession,place=placeClaim()},"X-RobloxAI-Token",editorToken)
        if generation ~= ownGeneration then return end
        if not hello or hello.protocol ~= PROTOCOL or hello.type ~= "paired" or type(hello.session) ~= "string"
            or not exact(hello.context,{host_epoch=true,plugin_nonce=true,read_session_id=true})
            or not uuid(hello.context.host_epoch) or hello.context.plugin_nonce ~= peerNonce
            or hello.context.read_session_id ~= readSession or type(hello.scope) ~= "table"
            or not samePlace(hello.scope.place,placeClaim()) or type(hello.scope.project) ~= "string"
            or type(hello.scope.targets) ~= "table" or #hello.scope.targets<1 or #hello.scope.targets>8 then
            clear("Editor pairing/scope failed; edits disarmed"); return
        end
        for _, target in ipairs(hello.scope.targets) do
            if not exact(target,{path=true,class_name=true}) or not pathValid(target.path)
                or not ({ModuleScript=true,Script=true,LocalScript=true})[target.class_name] then
                clear("Invalid selected scope; edits disarmed"); return
            end
        end
        editorSession, context, scope, editorSequence = hello.session,hello.context,hello.scope,0
        editorToken = nil
        local selections = {}
        for _, target in ipairs(scope.targets) do
            local obj = resolve(target.path)
            if not obj or obj.ClassName ~= target.class_name then
                clear("Selected object missing or wrong class; edits disarmed"); return
            end
            local nonce = HttpService:GenerateGUID(false):lower()
            pinnedTargets[HttpService:JSONEncode(target.path)] = {instance=obj,nonce=nonce}
            selections[#selections+1] = {path=target.path,class_name=target.class_name,instance_nonce=nonce}
        end
        local accepted = post(editorURL,"/editor/select",sequenceBody({targets=selections}),
            "X-RobloxAI-Editor-Session",editorSession)
        if generation ~= ownGeneration then return end
        if not accepted or accepted.protocol ~= PROTOCOL or accepted.type ~= "scope_selected" then
            clear("Instance selection rejected; edits disarmed"); return
        end
        local names = {}
        for _, target in ipairs(scope.targets) do names[#names+1] = table.concat(target.path,"/") end
        scopeLabel.Text = scope.project.." | "..tostring(game.PlaceId).." | "..table.concat(names,", ")
        status.Text = "Paired; edits DISARMED. Review selected scope before arming."
        pollLoop(ownGeneration)
    end)
end)

arm.MouseButton1Click:Connect(function()
    if not running or not context or not scope then return end
    armed = not armed
    arm.Text = armed and "Disarm selected scope" or "Arm selected scope"
    status.Text = armed and "Armed selected scope; host approval/CAS still required" or "Paired; edits disarmed"
end)
disconnect.MouseButton1Click:Connect(function()
    -- Stop locally first. Never wait for a network request before revocation.
    clear("Disconnected; temporary credentials cleared")
end)
toggle.Click:Connect(function() widget.Enabled = not widget.Enabled end)
plugin.Unloading:Connect(function() clear("Plugin unloaded; edits disarmed") end)

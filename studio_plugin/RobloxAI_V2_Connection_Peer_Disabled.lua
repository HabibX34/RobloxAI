-- ============================================================================
-- ROBLOXAI | V2 CONNECTION-ONLY PEER CANDIDATE
-- File: studio_plugin/RobloxAI_V2_Connection_Peer_Disabled.lua
-- Version: 0.1.0
-- Purpose: One short diagnostic session, idle replies only. OFF by default.
-- Notes: No game source access, commands, execution, approvals or settings.
-- ============================================================================
local ENABLE_CONNECTION_PEER = false
local PROTOCOL = "robloxai-v2-session-prototype-1"
local PORT = 8769
local MAX_BODY = 4096
local MAX_WINDOW = 20
local HttpService = game:GetService("HttpService")
local contextKeys = {"host_epoch", "read_binding", "scoped_epoch", "plugin_nonce"}

local function uuid(value)
    return type(value) == "string" and #value == 36
        and string.match(value, "^[0-9a-f]+%-[0-9a-f]+%-4[0-9a-f]+%-[89ab][0-9a-f]+%-[0-9a-f]+$") ~= nil
        and string.sub(value, 9, 9) == "-" and string.sub(value, 14, 14) == "-"
        and string.sub(value, 19, 19) == "-" and string.sub(value, 24, 24) == "-"
end
local function credential(value)
    return type(value) == "string" and #value >= 32 and #value <= 128
        and string.match(value, "^[A-Za-z0-9_%-]+$") ~= nil
end

-- Strict flat JSON scanner rejects duplicate/escaped-duplicate keys and nested
-- values before a reply can be treated as an idle event. No payload is logged.
local function decodeFlat(raw)
    if type(raw) ~= "string" or #raw < 2 or #raw > MAX_BODY then return nil end
    local index = 1
    local function whitespace()
        while string.match(string.sub(raw,index,index), "[ \t\r\n]") do index = index + 1 end
    end
    local function text()
        if string.sub(raw,index,index) ~= '"' then error("string expected") end
        local start = index
        index = index + 1
        local escaped = false
        while index <= #raw do
            local char = string.sub(raw,index,index)
            if not escaped and char == '"' then
                index = index + 1
                return HttpService:JSONDecode(string.sub(raw,start,index-1))
            end
            if not escaped and char == "\\" then escaped = true else escaped = false end
            index = index + 1
        end
        error("unterminated string")
    end
    local ok, result = pcall(function()
        whitespace()
        if string.sub(raw,index,index) ~= "{" then error("object expected") end
        index = index + 1
        local out, seen, count = {}, {}, 0
        whitespace()
        if string.sub(raw,index,index) ~= "}" then
            while true do
                whitespace()
                local key = text()
                if type(key) ~= "string" or seen[key] then error("duplicate key") end
                seen[key] = true
                count = count + 1
                if count > 12 then error("field budget") end
                whitespace()
                if string.sub(raw,index,index) ~= ":" then error("colon expected") end
                index = index + 1
                whitespace()
                local char = string.sub(raw,index,index)
                if char == '"' then out[key] = text()
                elseif string.sub(raw,index,index+3) == "true" then out[key] = true; index = index + 4
                elseif string.sub(raw,index,index+4) == "false" then out[key] = false; index = index + 5
                else
                    local digits = string.match(string.sub(raw,index), "^%d+")
                    if not digits or #digits > 7 or (#digits > 1 and string.sub(digits,1,1) == "0") then error("integer expected") end
                    out[key] = tonumber(digits)
                    index = index + #digits
                end
                whitespace()
                char = string.sub(raw,index,index)
                if char == "}" then break end
                if char ~= "," then error("comma expected") end
                index = index + 1
            end
        end
        index = index + 1
        whitespace()
        if index ~= #raw + 1 then error("trailing data") end
        return out
    end)
    if ok then return result end
    return nil
end
local function shape(data, keys)
    if type(data) ~= "table" then return false end
    local count = 0
    for key in pairs(data) do
        if not keys[key] then return false end
        count = count + 1
    end
    local expected = 0
    for key in pairs(keys) do
        expected = expected + 1
        if data[key] == nil then return false end
    end
    return count == expected
end
local pairKeys = {protocol=true,kind=true,host_epoch=true,read_binding=true,scoped_epoch=true,
    plugin_nonce=true,pair_challenge=true,commands_enabled=true}
local idleKeys = {protocol=true,kind=true,host_epoch=true,read_binding=true,scoped_epoch=true,
    plugin_nonce=true,seq=true,commands_enabled=true,lease_granted=true}

local toolbar = plugin:CreateToolbar("RobloxAI Connection Peer")
local toggle = toolbar:CreateButton("V2 Connection Only", "Idle-only diagnostic; no game edits", "")
local widget = plugin:CreateDockWidgetPluginGuiAsync("RobloxAIV2ConnectionOnlyV1",
    DockWidgetPluginGuiInfo.new(Enum.InitialDockState.Float,false,false,450,350,350,300))
widget.Title = "RobloxAI | CONNECTION ONLY"
local root = Instance.new("Frame")
root.Size = UDim2.fromScale(1,1)
root.Parent = widget
local layout = Instance.new("UIListLayout")
layout.Padding = UDim.new(0,8)
layout.Parent = root
local function field(name,placeholder)
    local item = Instance.new("TextBox")
    item.Name = name; item.PlaceholderText = placeholder; item.Text = ""
    item.ClearTextOnFocus = false; item.Size = UDim2.new(1,0,0,38); item.Parent = root
    return item
end
local tokenBox = field("PrivateToken","Private local v2 token; never share")
local challengeBox = field("PairChallenge","Host pair challenge")
local status = Instance.new("TextLabel")
status.Size = UDim2.new(1,0,0,90); status.TextWrapped = true; status.Parent = root
status.Text = ENABLE_CONNECTION_PEER and "READY for one manually armed connection. No commands."
    or "DISABLED by source configuration. Connection only; no commands."
local pairButton = Instance.new("TextButton")
pairButton.Text = "Pair once (connection only)"; pairButton.Size = UDim2.new(1,0,0,38); pairButton.Parent = root
local stopButton = Instance.new("TextButton")
stopButton.Text = "Disconnect / cancel pending reply"; stopButton.Size = UDim2.new(1,0,0,38); stopButton.Parent = root

local running, busy, spent = true, false, false
local generation, sequence = 0, 0
local session, context, started = nil, nil, nil
local function invalidate(message)
    generation = generation + 1
    session, context, started = nil, nil, nil
    tokenBox.Text, challengeBox.Text = "", ""
    if running then status.Text = message end
end
local function alive(ticket)
    return running and ENABLE_CONNECTION_PEER and generation == ticket
end
local function send(path,body,header,secret)
    if not ENABLE_CONNECTION_PEER or not running then return nil,nil end
    if path ~= "/v2/pair" and path ~= "/v2/poll" and path ~= "/v2/probe" and path ~= "/v2/disconnect" then return nil,nil end
    local ok, response = pcall(function()
        return HttpService:RequestAsync({Url="http://127.0.0.1:"..tostring(PORT)..path,
            Method="POST",Headers={["Content-Type"]="application/json",[header]=secret},
            Body=HttpService:JSONEncode(body)})
    end)
    if not ok or type(response) ~= "table" or response.Success ~= true or response.StatusCode ~= 200 then return nil,nil end
    local result = decodeFlat(response.Body)
    local bearer, occurrences = nil, 0
    if type(response.Headers) == "table" then
        for key,value in pairs(response.Headers) do
            if type(key) == "string" and string.lower(key) == "x-robloxai-session" then
                occurrences = occurrences + 1; bearer = value
            end
        end
    end
    if occurrences ~= 1 then bearer = nil end
    return result,bearer
end
local function envelope(kind,ctx)
    sequence = sequence + 1
    local body = {protocol=PROTOCOL,kind=kind,seq=sequence}
    for _,key in ipairs(contextKeys) do body[key] = ctx[key] end
    return body
end
pairButton.MouseButton1Click:Connect(function()
    if not ENABLE_CONNECTION_PEER then invalidate("DISABLED. No request made."); return end
    if not running or busy or spent then return end
    local token, challenge = tokenBox.Text, challengeBox.Text
    if not credential(token) or not uuid(challenge) then status.Text="Enter the private token and canonical challenge."; return end
    spent, busy = true, true
    started = os.clock()
    local ticket = generation
    local nonce = string.lower(HttpService:GenerateGUID(false))
    tokenBox.Text, challengeBox.Text = "", ""
    status.Text = "Pairing once; late replies are discarded."
    local result,bearer = send("/v2/pair",{protocol=PROTOCOL,kind="hello",plugin_nonce=nonce,
        pair_challenge=challenge},"X-RobloxAI-Token",token)
    busy = false
    if not alive(ticket) then return end
    if not started or os.clock() < started or os.clock()-started >= MAX_WINDOW then invalidate("Pairing window expired."); return end
    if not shape(result,pairKeys) or result.protocol ~= PROTOCOL or result.kind ~= "paired"
        or result.commands_enabled ~= false or result.plugin_nonce ~= nonce or result.pair_challenge ~= challenge
        or not credential(bearer) then invalidate("Pairing refused; no automatic retry."); return end
    local seen = {}
    for _,key in ipairs(contextKeys) do
        if not uuid(result[key]) or seen[result[key]] then invalidate("Invalid context; disconnected."); return end
        seen[result[key]] = true
    end
    context, session, sequence = {}, bearer, 0
    for _,key in ipairs(contextKeys) do context[key] = result[key] end
    status.Text = "PAIRED: idle only. No identity attestation or write permission."
end)
stopButton.MouseButton1Click:Connect(function()
    local oldSession, oldContext = session, context
    local canSend = running and ENABLE_CONNECTION_PEER and not busy and oldSession and oldContext
    local body = nil
    if canSend then body = envelope("disconnect",oldContext); busy = true end
    invalidate("Disconnected locally. Reload for a separately armed new session.")
    if canSend then
        send("/v2/disconnect",body,"X-RobloxAI-Session",oldSession)
        busy = false
    end
end)
toggle.Click:Connect(function() widget.Enabled = not widget.Enabled end)
if ENABLE_CONNECTION_PEER then
    task.spawn(function()
        while running do
            task.wait(0.5)
            if started and (os.clock() < started or os.clock()-started >= MAX_WINDOW) then invalidate("Local window expired; no renewal.") end
            if running and session and context and not busy then
                busy = true
                local ticket = generation
                local kind = sequence % 2 == 0 and "poll" or "probe"
                local body = envelope(kind,context)
                local result = send("/v2/"..kind,body,"X-RobloxAI-Session",session)
                busy = false
                if alive(ticket) then
                    if not started or os.clock()<started or os.clock()-started>=MAX_WINDOW then invalidate("Reply arrived after expiry.")
                    elseif not shape(result,idleKeys) or result.protocol~=PROTOCOL or result.kind~="idle"
                        or result.commands_enabled~=false or result.lease_granted~=false or result.seq~=sequence
                        or sequence>1000000 then invalidate("Unexpected reply; disconnected.")
                    else
                        local matched = true
                        for _,key in ipairs(contextKeys) do if result[key]~=context[key] then matched=false end end
                        if not matched then invalidate("Context changed; disconnected.")
                        else status.Text="IDLE observed (no commands). Sequence "..tostring(sequence) end
                    end
                end
            end
        end
    end)
end
plugin.Unloading:Connect(function()
    running = false
    invalidate("Unloaded")
end)

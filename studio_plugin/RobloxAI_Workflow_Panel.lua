-- ============================================================================
-- ROBLOXAI | LOCAL MODULE WORKFLOW PANEL
-- Separate UI only: source changes use the installed Trusted Local Editor.
-- Default disconnected; fixed loopback transport; no model-owned authority.
-- ============================================================================
local HttpService = game:GetService("HttpService")
local RunService = game:GetService("RunService")
local toolbar = plugin:CreateToolbar("RobloxAI Workflow")
local toggle = toolbar:CreateButton("Workflow", "Open the local module workspace", "")
local widget = plugin:CreateDockWidgetPluginGuiAsync("RobloxAI_Workflow_Panel_v1",
    DockWidgetPluginGuiInfo.new(Enum.InitialDockState.Float, false, false, 520, 780, 420, 400))
widget.Title = "RobloxAI · Module workspace"

local bg, field, text, muted = Color3.fromRGB(25,29,37), Color3.fromRGB(39,45,56),
    Color3.fromRGB(235,239,246), Color3.fromRGB(176,190,209)
local root = Instance.new("Frame")
root.Name, root.Size, root.BackgroundColor3, root.BorderSizePixel = "Workspace", UDim2.fromScale(1,1), bg, 0
root.Parent = widget
local status = Instance.new("TextLabel")
status.Name, status.Position, status.Size = "WorkflowStatus", UDim2.fromOffset(12,44), UDim2.new(1,-24,0,44)
status.BackgroundTransparency, status.TextColor3, status.TextSize = 1, muted, 14
status.TextXAlignment, status.TextYAlignment, status.TextWrapped = Enum.TextXAlignment.Left, Enum.TextYAlignment.Top, true
status.RichText, status.Font = false, Enum.Font.SourceSans
status.Text, status.Parent = "Disconnected · start the local host, then connect the Local Editor first.", root
local stop = Instance.new("TextButton")
stop.Name, stop.Text, stop.Position, stop.Size = "StopWorkflow", "Stop job", UDim2.new(.65,0,0,6), UDim2.new(.35,-12,0,32)
stop.BackgroundColor3, stop.TextColor3, stop.TextSize = Color3.fromRGB(132,49,54), text, 16
stop.Font, stop.RichText, stop.Parent = Enum.Font.SourceSansSemibold, false, root
local heading = status:Clone()
heading.Name, heading.Text, heading.Position, heading.Size = "Heading", "RobloxAI · Module workspace", UDim2.fromOffset(12,8), UDim2.new(.65,-12,0,28)
heading.TextColor3, heading.TextSize, heading.Parent = text, 20, root

local body = Instance.new("ScrollingFrame")
body.Name, body.Position, body.Size = "WorkflowBody", UDim2.fromOffset(12,92), UDim2.new(1,-24,1,-104)
body.BackgroundTransparency, body.BorderSizePixel, body.ScrollBarThickness = 1, 0, 6
body.CanvasSize, body.AutomaticCanvasSize = UDim2.fromOffset(0,0), Enum.AutomaticSize.Y
body.Parent = root
local layout = Instance.new("UIListLayout")
layout.Padding, layout.SortOrder, layout.Parent = UDim.new(0,8), Enum.SortOrder.LayoutOrder, body
local order = 0
local function item(class, name, height)
    order += 1
    local obj = Instance.new(class)
    obj.Name, obj.Size, obj.LayoutOrder = name, UDim2.new(1,-12,0,height), order
    obj.BackgroundColor3, obj.BorderSizePixel = field, 0
    if obj:IsA("TextLabel") or obj:IsA("TextBox") or obj:IsA("TextButton") then
        obj.Font, obj.TextSize, obj.TextColor3, obj.RichText = Enum.Font.SourceSans, 15, text, false
        obj.TextWrapped = true
        if not obj:IsA("TextButton") then
            obj.TextXAlignment, obj.TextYAlignment = Enum.TextXAlignment.Left, Enum.TextYAlignment.Top
        end
        if obj:IsA("TextBox") then obj.ClearTextOnFocus = false end
    end
    obj.Parent = body
    return obj
end
local function label(name, value, height)
    local obj = item("TextLabel",name,height)
    obj.BackgroundTransparency, obj.Text = 1,value
    return obj
end
label("SetupHelp", "Connect the Local Editor and arm its reviewed scope. Then enter the separate panel port and temporary code below.", 42)
local port = item("TextBox", "PanelPort", 30)
port.Text, port.PlaceholderText = "8769", "Panel port"
local code = item("TextBox", "PanelPairingCode", 32)
code.Text, code.PlaceholderText = "", "Temporary Workflow Panel code"
local connect = item("TextButton", "ConnectWorkflow", 32)
connect.Text = "Connect workflow panel"
local scope = label("WorkflowScope", "No project connected", 52)
local policy = label("ReviewPolicy", "Review policy is set by the local host.", 36)
label("RequestHeading", "What should this module do?", 22)
local request = item("TextBox", "WorkflowRequest", 76)
request.Text, request.PlaceholderText, request.MultiLine = "", "Describe a change to the selected module (up to 400 characters)", true
local send = item("TextButton", "SendWorkflow", 34)
send.Text, send.BackgroundColor3 = "Develop and test", Color3.fromRGB(35,102,120)
local plan = label("WorkflowPlan", "Plan · inspect → propose → test and repair → verify", 76)
local usage = label("WorkflowUsage", "No work has run.", 42)
local progress = label("WorkflowProgress", "Progress will appear here.", 110)
local trust = label("WorkflowTrust", "No proposed or verified change.", 44)
local tests = label("WorkflowTests", "Native cases have not run.", 76)

local function codeview(name, height)
    local scroll = item("ScrollingFrame",name,height)
    scroll.ScrollBarThickness, scroll.CanvasSize = 6, UDim2.fromOffset(460,height)
    local box = Instance.new("TextBox")
    box.Name, box.Size, box.BackgroundTransparency = "Content", UDim2.fromOffset(460,height), 1
    box.Text, box.TextEditable, box.ClearTextOnFocus, box.MultiLine = "", false, false, true
    box.Font, box.TextSize, box.TextColor3, box.RichText = Enum.Font.Code, 14, text, false
    box.TextXAlignment, box.TextYAlignment, box.TextWrapped = Enum.TextXAlignment.Left, Enum.TextYAlignment.Top, false
    box.Parent = scroll
    return scroll, box
end
label("DiffHeading", "Current proposal · source diff", 22)
local diffScroll, diff = codeview("WorkflowDiff",180)
local fullToggle = item("TextButton", "ToggleFullSource", 28)
fullToggle.Text = "Show original and proposed source"
local originalScroll, original = codeview("OriginalSource",160)
local proposedScroll, proposed = codeview("ProposedSource",160)
originalScroll.Visible, proposedScroll.Visible = false, false
label("ReviewHeading", "Current decision", 22)
local reviewText = label("WorkflowReview", "No review is required right now.", 76)
local answer = item("TextBox", "WorkflowAnswer", 60)
answer.Text, answer.PlaceholderText, answer.MultiLine = "", "Answer a necessary question here", true
local approve = item("TextButton", "ApproveWorkflowReview", 32)
approve.Text, approve.BackgroundColor3 = "Approve current decision", Color3.fromRGB(35,102,120)
local reject = item("TextButton", "RejectWorkflowReview", 30)
reject.Text = "Reject current decision"
label("LimitsHeading", "Project run limits · applies to the next request", 24)
local limitNames = {"actions","model_calls","output_tokens","input_characters","retries_per_step","seconds"}
local friendly = {actions="Actions",model_calls="Model requests",output_tokens="Reserved output tokens",
    input_characters="Input characters",retries_per_step="Retries per step",seconds="Total seconds"}
local limits = {}
for _, name in ipairs(limitNames) do
    label("LimitLabel_"..name, friendly[name], 20)
    limits[name] = item("TextBox","Limit_"..name,28)
    limits[name].Text = ""
end
local save = item("TextButton", "SaveWorkflowLimits", 32)
save.Text = "Save limits for this project session"
label("PrivacyNote", "Source and diagnostics stay in the host's private local storage. Token figures are reservations, not billed usage. Closing this panel requests a stop through its connection watchdog.", 62)
local disconnect = item("TextButton", "DisconnectWorkflow", 30)
disconnect.Text = "Disconnect and stop"

local running, generation, sequence, secret, context, url = false,0,0,nil,nil,nil
local current, commands, queued = nil,{},false
local renderedRevision, displayedReview, submittedReview = nil,nil,nil
-- Pure projections deliberately compute every badge from THIS job's snapshot.
-- A completed earlier job must never leave a passing badge on a later run.
local function trustText(state)
    if state.result and state.result.outcome=="completed" then
        return "Verified · current source and every registered native case passed; worker cleanup confirmed."
    end
    if state.last_edit then
        if state.last_edit.outcome=="verified" then
            return state.preview and state.preview.proposed_sha256~=state.last_edit.observed_sha256
                and "Current change is proposed · the previous edit was verified."
                or "Source edit verified by fresh readback. Tests are separate."
        elseif state.last_edit.outcome=="unchanged" then return "Source unchanged · native tests still required."
        elseif state.last_edit.outcome=="unknown" then return "Edit uncertain · reconciliation required; no replay." end
    end
    if state.preview then
        return "Proposed source · "..string.sub(state.preview.expected_sha256,1,12).." → "..string.sub(state.preview.proposed_sha256,1,12)
    end
    return "No proposed or verified change for this job."
end
local function testsText(state)
    if not state.last_test then return "Native cases have not run for this job." end
    local cases={"Native test: "..tostring(state.last_test.outcome)}
    for _,case in ipairs(state.last_test.cases or {}) do
        cases[#cases+1]=case.id.." · "..case.status.." ("..case.assertions.." checks)"
    end
    return table.concat(cases,"\n")
end
-- END PURE JOB PROJECTIONS
local function clear(message)
    running, generation = false,generation+1
    secret, context, url, current, commands, queued = nil,nil,nil,nil,{},false
    displayedReview, renderedRevision, submittedReview = nil,nil,nil
    status.Text = message
    trust.Text, tests.Text = "No current job evidence · disconnected.", "No current native test evidence."
    diff.Text, original.Text, proposed.Text = "","",""
    approve.Active, reject.Active, send.Active = false,false,false
end
local function post(route, packet, header, token)
    local ok, response = pcall(function()
        return HttpService:RequestAsync({Url=url.."/panel/"..route,Method="POST",
            Headers={["Content-Type"]="application/json",[header]=token},Body=HttpService:JSONEncode(packet)})
    end)
    if not ok or not response or not response.Success or #response.Body>524288 then return nil end
    local decoded, value = pcall(function() return HttpService:JSONDecode(response.Body) end)
    if not decoded or type(value)~="table" or value.protocol~=1 then return nil end
    return value
end
local function putCode(scroll, box, value)
    value = type(value)=="string" and value or ""
    if box.Text == value then return end
    local lines, width = string.split(value,"\n"),460
    for _, line in ipairs(lines) do width = math.max(width,math.min(#line*9+20,150000)) end
    local height = math.max(scroll.Size.Y.Offset,#lines*18+16)
    box.Text, box.Size, scroll.CanvasSize = value,UDim2.fromOffset(width,height),UDim2.fromOffset(width,height)
end
local names = {inspected="Selected source inspected",draft_intent="Requesting a source proposal",drafted="Proposal received",
    edit_preview="Conditional edit prepared",edit_result="Source edit result recorded",test_intent="Running registered Studio cases",
    test_result="Native test result recorded",diagnosed="Diagnosing failed cases",step_verified="Plan step verified",
    recovered="Recovery checked without replay",review_requested="Waiting for a current decision",decision="Decision recorded",completed="Final verification recorded"}
local function render(state)
    if type(state)~="table" or type(state.target)~="table" then return false end
    current, queued = state,#commands>0
    if state.plan then
        local steps={}
        for _,step in ipairs(state.plan.steps) do steps[#steps+1]=step.id.." · "..step.title end
        plan.Text=table.concat(steps,"\n")
    else plan.Text="Plan · inspect → propose → test and repair → verify" end
    trust.Text, tests.Text = trustText(state),testsText(state)
    scope.Text = tostring(state.project).." · "..table.concat(state.target,"/").."\nTests: "..tostring(state.suite_id)
    policy.Text = state.policy.require_approval and "Review enabled · exact decisions appear only when current policy needs them."
        or "Discretionary reviews disabled by host · scope, backups, source checks and limits remain active."
    if renderedRevision ~= state.settings_revision then
        for _, name in ipairs(limitNames) do limits[name].Text=tostring(state.limits[name]) end
        renderedRevision = state.settings_revision
    end
    local lines = {}
    for i=math.max(1,#state.progress-5),#state.progress do
        lines[#lines+1] = "• "..(names[state.progress[i].kind] or "Workflow checkpoint")
    end
    progress.Text = #lines>0 and table.concat(lines,"\n") or "Ready for a request."
    if state.runtime then
        usage.Text = "Model requests: "..state.runtime.model_calls.." · actions: "..state.runtime.actions_reserved
            .."\nReserved output: "..state.runtime.output_tokens_reserved.." · input characters: "..state.runtime.input_characters_reserved
    else usage.Text="No work has run for this job." end
    if state.preview then
        local preview = state.preview
        putCode(diffScroll,diff,(preview.diff_truncated and "[Diff truncated. Review the full source below.]\n" or "")..preview.unified_diff)
        putCode(originalScroll,original,preview.original_source)
        putCode(proposedScroll,proposed,preview.proposed_source)
    else
        putCode(diffScroll,diff,"")
        putCode(originalScroll,original,"")
        putCode(proposedScroll,proposed,"")
    end
    displayedReview = state.reviews[1]
    if displayedReview then
        local r = displayedReview
        reviewText.Text = r.subject=="question" and tostring(r.context.question) or
            ("Review "..r.subject.." for the selected module.\nCompare the current plan, source diff and hashes above.")
    else reviewText.Text="No review is required right now." end
    answer.Visible = displayedReview~=nil and displayedReview.subject=="question"
    approve.Visible, reject.Visible = displayedReview~=nil, displayedReview~=nil
    approve.Active, reject.Active = displayedReview~=nil and displayedReview.request_id~=submittedReview,
        displayedReview~=nil and displayedReview.request_id~=submittedReview
    send.Active, save.Active = state.can_start_job==true, not state.active
    if state.result then
        status.Text = "Job "..tostring(state.result.outcome).." · "..tostring(state.result.reason)
        if state.result.requires_reconnection then status.Text..=" · reconnect after checking private recovery history" end
    else status.Text=state.active and "Working · Stop job stays available above." or "Connected · selected module ready." end
    return true
end
local function enqueue(route, extra)
    if not running or not current or queued or #commands>=8 then return end
    commands[#commands+1] = {route=route,extra=extra or {}}
    queued = true
    return true
end
connect.MouseButton1Click:Connect(function()
    if running or RunService:IsRunning() then return end
    local p, token = tonumber(port.Text),code.Text
    if not p or p%1~=0 or p<1024 or p>65535 or #token<32 or #token>128 then status.Text="Enter a valid port and temporary panel code."; return end
    code.Text, url, running, sequence = "","http://127.0.0.1:"..p,true,0
    generation += 1
    local own = generation
    task.spawn(function()
        local hello = post("pair",{protocol=1,nonce=HttpService:GenerateGUID(false):lower(),place={place_id=game.PlaceId,
            universe_id=game.GameId,place_name=game.Name}},"X-RobloxAI-Panel-Token",token)
        token = nil
        if own~=generation then return end
        if not hello or type(hello.session)~="string" or type(hello.context)~="table" then clear("Panel pairing failed. Check the selected Local Editor connection."); return end
        secret,context = hello.session,hello.context
        if not render(hello.state) then clear("Panel state refused."); return end
        while running and generation==own do
            local command = table.remove(commands,1) or {route="poll",extra={}}
            sequence += 1
            local packet = {protocol=1,context=context,sequence=sequence}
            for k,v in pairs(command.extra) do packet[k]=v end
            local reply = post(command.route,packet,"X-RobloxAI-Panel-Session",secret)
            if own~=generation then return end
            if not reply then clear("Connection ended · stop status unconfirmed; check the local host."); return end
            if command.route=="disconnect" then clear("Disconnected · stop requested; preserve private history for any uncertain edit."); return end
            if not render(reply.state) then clear("Panel state refused."); return end
            task.wait(.35)
        end
    end)
end)
send.MouseButton1Click:Connect(function()
    if not current or not current.can_start_job or #request.Text<1 or utf8.len(request.Text)==nil or utf8.len(request.Text)>400 then return end
    enqueue("request",{request=request.Text,settings_revision=current.settings_revision})
end)
local function decide(decision)
    if not displayedReview or displayedReview.request_id==submittedReview then return end
    local values = nil
    if displayedReview.subject=="question" and decision=="approve" then
        if #answer.Text<1 or #answer.Text>2000 then return end
        values={answer=answer.Text}
    end
    -- Lua nil removes a field, so false is the explicit no-answers marker.
    -- It carries no approval claim; only the current review decision is used.
    if enqueue("review",{request_id=displayedReview.request_id,review_sha256=displayedReview.review_sha256,
        decision=decision,answers=values or false}) then submittedReview=displayedReview.request_id end
end
approve.MouseButton1Click:Connect(function() decide("approve") end)
reject.MouseButton1Click:Connect(function() decide("reject") end)
save.MouseButton1Click:Connect(function()
    if not current or current.active then return end
    local values={}
    for _,name in ipairs(limitNames) do
        local value=tonumber(limits[name].Text)
        if not value or value%1~=0 or value<0 or value>current.caps[name] then status.Text="Choose whole-number limits within the host's caps."; return end
        values[name]=value
    end
    enqueue("settings",{settings_revision=current.settings_revision,limits=values})
end)
stop.MouseButton1Click:Connect(function()
    if not running or not current or not current.job_id then return end
    commands,queued = {{route="stop",extra={job_id=current.job_id}}},true
    status.Text="Stop requested · waiting for controller cleanup."
    approve.Active,reject.Active,send.Active=false,false,false
end)
disconnect.MouseButton1Click:Connect(function()
    if running then commands,queued={{route="disconnect",extra={}}},true end
end)
fullToggle.MouseButton1Click:Connect(function()
    originalScroll.Visible = not originalScroll.Visible
    proposedScroll.Visible = originalScroll.Visible
    fullToggle.Text = originalScroll.Visible and "Hide full source" or "Show original and proposed source"
end)
toggle.Click:Connect(function() widget.Enabled=not widget.Enabled end)
plugin.Unloading:Connect(function() clear("Plugin unloaded · local host watchdog will request stop.") end)

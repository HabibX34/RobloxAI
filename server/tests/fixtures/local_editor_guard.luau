-- ============================================================================
-- ROBLOXAI | ACTUAL PLUGIN CALLBACK CORE WITH SIMULATED EDITOR DEPENDENCIES
-- Purpose: Run unchanged extracted functions in Luau; no DataModel mutation.
-- This is NOT native ScriptEditorService or real edit acceptance evidence.
-- ============================================================================
--[[SHA_HELPER]]
local PROTOCOL = "robloxai-trusted-local-editor-v1"
local MAX_SOURCE, MAX_CALLBACKS, MAX_SPENT = 16384, 16, 128
local function runCase(mode)
    local baseline, proposed = "return {value=1}\n", "return {value=2}\n"
    local source, now, calls, invocations = baseline, 0, 0, 0
    local target = {"ServerStorage", "RobloxAI_Scoped_Test_A"}
    local obj = {Name=target[2],ClassName="ModuleScript"}
    function obj:GetChildren() return {} end
    local replacement = {Name=target[2],ClassName="ModuleScript"}
    function replacement:GetChildren() return {} end
    local root = {Name="ServerStorage",children={obj}}
    function root:GetChildren() return self.children end
    local game = {Name="FixturePlace",PlaceId=0,GameId=0}
    function game:GetChildren() return {root} end
    local os = {clock=function() return now end}
    local RunService = {IsRunning=function() return mode=="play" end}
    local HttpService = {JSONEncode=function(_,path) return table.concat(path,"/") end}
    local running, armed, generation = true, mode~="unarmed", 1
    local readSession = "11111111-1111-4111-8111-111111111111"
    local editorSession = "private-synthetic-session"
    local peerNonce = "22222222-2222-4222-8222-222222222222"
    local context = {read_session_id=readSession,plugin_nonce=peerNonce,
        host_epoch="33333333-3333-4333-8333-333333333333"}
    local nonce = "44444444-4444-4444-8444-444444444444"
    local scope = {project="DisposableEditor",place={place_id=0,universe_id=0,place_name="FixturePlace"},
        targets={{path=target,class_name="ModuleScript"}}}
    local pinnedTargets = {[table.concat(target,"/")]={instance=obj,nonce=nonce}}
    local spent, spentCount = {}, 0
    local ScriptEditorService = {}
    function ScriptEditorService:UpdateSourceAsync(selected, callback)
        assert(selected==obj)
        calls += 1
        if mode=="editor_error" then error("synthetic editor failure") end
        local count = mode=="callback_limit" and 17 or (
            (mode=="retry_conflict" or mode=="cancel_retry" or mode=="expire_retry"
             or mode=="replace_retry" or mode=="place_retry") and 2 or 1)
        for index=1,count do
            if mode=="class_changed" then obj.ClassName="Script" end
            if index==2 then
                if mode=="retry_conflict" then source="return {external=true}\n" end
                if mode=="cancel_retry" then running=false end
                if mode=="expire_retry" then now=6 end
                if mode=="replace_retry" then root.children={replacement} end
                if mode=="place_retry" then game.PlaceId=99 end
            end
            invocations += 1
            local value = callback(source)
            if value==nil then return end
            if index==count then source=value end
        end
        if mode=="stop_after_commit" then running=false end
    end
    function ScriptEditorService:GetEditorSource(selected)
        assert(selected==obj)
        return mode=="postcheck_mismatch" and "return {other=true}\n" or source
    end
    --[[PURE_HELPERS]]
    --[[SELECTION_HELPERS]]
    --[[APPLY_FUNCTION]]
    local command={protocol=PROTOCOL,type="replace_source",
        transaction_id="55555555-5555-4555-8555-555555555555",
        request_id="66666666-6666-4666-8666-666666666666",context=context,
        project=scope.project,target=target,class_name="ModuleScript",instance_nonce=nonce,
        expected_source=baseline,proposed_source=proposed,
        expected_sha256=sha256(baseline),proposed_sha256=sha256(proposed),lease_ms=5000}
    if mode=="expired" then now=6 end
    if mode=="duplicate" then spent[command.request_id]=true end
    if mode=="spent_limit" then spentCount=MAX_SPENT end
    if mode=="bad_hash" then command.proposed_sha256=sha256("different") end
    if mode=="extra_fields" then command.authorized=true end
    if mode=="wrong_instance_nonce" then command.instance_nonce=context.host_epoch end
    if mode=="replaced_before_command" then root.children={replacement} end
    if mode=="duplicate_path" then root.children={obj,replacement} end
    local outcome, code = apply(command,0,1)
    return {outcome=outcome,code=code,calls=calls,callbacks=invocations,
        source_sha256=sha256(source),source_is_baseline=source==baseline,source_is_proposed=source==proposed}
end
local expected = {
    {"normal","applied","source_updated"},
    {"unarmed","denied","session_stopped"},
    {"expired","denied","lease_expired"},
    {"retry_conflict","conflict","source_conflict"},
    {"cancel_retry","denied","session_stopped"},
    {"expire_retry","denied","lease_expired"},
    {"replace_retry","denied","scope_changed"},
    {"place_retry","denied","scope_changed"},
    {"class_changed","denied","scope_changed"},
    {"callback_limit","denied","callback_limit"},
    {"editor_error","unknown","editor_error"},
    {"postcheck_mismatch","unknown","postcheck_failed"},
    {"stop_after_commit","unknown","postcheck_failed"},
    {"duplicate","denied","session_stopped"},
    {"spent_limit","denied","session_stopped"},
    {"bad_hash","denied","invalid_command"},
    {"extra_fields","denied","invalid_command"},
    {"wrong_instance_nonce","denied","scope_changed"},
    {"replaced_before_command","denied","scope_changed"},
    {"duplicate_path","denied","scope_changed"},
    {"play","denied","scope_changed"},
}
local results, passed = {}, true
for _, spec in ipairs(expected) do
    local result = runCase(spec[1])
    result.case = spec[1]
    result.passed = result.outcome==spec[2] and result.code==spec[3]
    if spec[1]=="normal" then result.passed = result.passed and result.source_is_proposed end
    if result.outcome=="denied" then result.passed = result.passed and result.source_is_baseline end
    if spec[1]=="callback_limit" then result.passed = result.passed and result.callbacks==17 end
    if spec[1]=="retry_conflict" then result.passed = result.passed and result.callbacks==2 end
    passed = passed and result.passed
    results[#results+1] = result
end
return {schema="robloxai-local-editor-luau-guard-tests-v1",passed=passed,cases=results,
    actual_luau_runtime=true,simulated_editor_api=true,native_editor_write=false,
    plugin_source_sha256="PLUGIN_SOURCE_SHA256"}

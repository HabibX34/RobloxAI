# ============================================================================
# ROBLOXAI | WORKFLOW PANEL SOURCE PACKAGING
# File: server/app/services/workflow_panel_source.py
# Purpose: Deterministic separate UI plugin; the accepted CAS plugin is intact.
# Security: Packaging text does not install or execute a plugin.
# ============================================================================
from pathlib import Path
from xml.etree import ElementTree as ET

ROOT = Path(__file__).resolve().parents[3]
SOURCE = ROOT / 'studio_plugin/RobloxAI_Workflow_Panel.lua'


def source_text():
    return SOURCE.read_text(encoding='utf-8')


def plugin_asset():
    root = ET.Element('roblox', {'version': '4'})
    item = ET.SubElement(root, 'Item', {'class': 'Script', 'referent': 'RBXRobloxAIWorkflowPanel'})
    props = ET.SubElement(item, 'Properties')
    ET.SubElement(props, 'string', {'name': 'Name'}).text = 'RobloxAI_Workflow_Panel'
    ET.SubElement(props, 'ProtectedString', {'name': 'Source'}).text = source_text()
    return ET.tostring(root, encoding='utf-8', xml_declaration=True)


def compile_only_source():
    return 'local function compile_only_panel()\n' + source_text() + '\nend\nreturn {compiled=true,executed=false}\n'


def projection_test_source():
    """Actual presentation functions, with job-transition fixtures only."""
    source = source_text()
    functions = source[source.index('local function trustText('):source.index('-- END PURE JOB PROJECTIONS')]
    return functions + '''
local passed={outcome="passed",cases={{id="case",status="passed",assertions=1}}}
local completed={result={outcome="completed"},last_test=passed}
assert(string.find(trustText(completed),"Verified",1,true))
assert(string.find(testsText(completed),"passed",1,true))
local nextJob={active=true}
assert(not string.find(trustText(nextJob),"Verified",1,true))
assert(not string.find(testsText(nextJob),"passed",1,true))
local cancelled={result={outcome="cancelled"},preview={expected_sha256=string.rep("a",64),proposed_sha256=string.rep("b",64)}}
assert(string.find(trustText(cancelled),"Proposed",1,true))
assert(not string.find(testsText(cancelled),"passed",1,true))
local unknown={last_edit={outcome="unknown"},last_test={outcome="unknown",cases={}}}
assert(string.find(trustText(unknown),"uncertain",1,true))
assert(not string.find(testsText(unknown),"passed",1,true))
return {passed=8,actual_projection_source=true,simulated_ui_dependencies=true,native_plugin_ui=false}
'''

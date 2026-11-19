# ============================================================================
# ROBLOXAI | OWNED DISPOSABLE STUDIO MODULE TESTS
# File: server/app/services/native_studio_tests.py
# Purpose: Run operator-registered cases in ordinary server game scripts.
# Security: Fixed privileged bootstrap, pinned executable, no cloud or shell.
# ============================================================================
from dataclasses import asdict, dataclass
from hashlib import sha256
import json
import math
from pathlib import Path
import re
from secrets import token_hex
import tempfile
import time
from uuid import uuid4
import xml.etree.ElementTree as ET

from app.services.local_editor_session import private_directory
from app.services.owned_windows_process import OwnedWindowsProcess, ProcessLimits
from app.tools.local_editor_contract import source_digest


PREFIX = "ROBLOXAI_NATIVE_TEST_RESULT="
SCHEMA = "robloxai-owned-native-module-test-v1"
MAX_LOG_BYTES = 2 * 1024**2
_ID = re.compile(r"[A-Za-z][A-Za-z0-9_]{0,63}\Z")


class NativeTestError(RuntimeError):
    """Stable errors never expose source, proof, private paths or raw logs."""


@dataclass(frozen=True)
class NativeTestCase:
    id: str
    body: str

    def __post_init__(self):
        if (type(self.id) is not str or not _ID.fullmatch(self.id)
                or type(self.body) is not str or not 1 <= len(self.body.encode('utf-8')) <= 8192
                or '\0' in self.body):
            raise NativeTestError('invalid_operator_test_case')


@dataclass(frozen=True)
class NativeTestSuite:
    """A trusted operator registration, never parsed from model output.

    Each body receives `module` and `check(condition)`. Bodies are assembled
    into a normal Script, not a requireable test module or privileged CLI
    bootstrap. At least one check must execute for a case to pass.
    """
    id: str
    cases: tuple[NativeTestCase, ...]

    def __post_init__(self):
        if (type(self.id) is not str or not _ID.fullmatch(self.id)
                or type(self.cases) is not tuple or not 1 <= len(self.cases) <= 32
                or any(type(case) is not NativeTestCase for case in self.cases)
                or len({case.id for case in self.cases}) != len(self.cases)
                or sum(len(case.body.encode('utf-8')) for case in self.cases) > 32768):
            raise NativeTestError('invalid_operator_test_suite')

    @property
    def fingerprint(self):
        value = {'id': self.id, 'cases': [asdict(case) for case in self.cases]}
        return sha256(json.dumps(value, sort_keys=True, separators=(',', ':')).encode('utf-8')).hexdigest()


# Studio echoes this file to its output. It deliberately contains neither the
# proof nor copied module/test source. Those live only in protected Script
# Source within a private XML place. Model code never runs at command-bar level.
BOOTSTRAP = '''local sts = game:GetService("StudioTestService")
local h = game:GetService("HttpService")
assert(game:GetService("RunService"):IsStudio() and sts.EditModeActive)
assert(game.PlaceId == 0 and game.GameId == 0)
assert(not h.HttpEnabled)
local ss = game:GetService("ServerStorage")
local sss = game:GetService("ServerScriptService")
assert(#ss:GetChildren() == 1 and ss.RobloxAI_Module:IsA("ModuleScript"))
assert(#sss:GetChildren() == 1 and sss.RobloxAI_TestRunner:IsA("Script"))
local loadKnown, loadEnabled = pcall(function() return sss.LoadStringEnabled end)
assert(not loadKnown or not loadEnabled)
-- CLI place loading and Studio's play executor initialize on separate jobs.
-- Yield before requesting the transition; the owned OS deadline still bounds
-- startup. A missing result remains unknown regardless of this settling wait.
task.wait(2)
local ok, result = pcall(function() return sts:ExecuteRunModeAsync({}) end)
if not ok then
    warn("ROBLOXAI_BOOTSTRAP_DIAGNOSTIC=" .. tostring(result))
    result = {error = "native_test_launch_failed"}
end
print("ROBLOXAI_NATIVE_TEST_RESULT=" .. h:JSONEncode(result))
'''


def _lua_string(value):
    # JSON quoting is valid Luau for our validated ASCII identifiers/digests.
    # Source bodies are never interpolated into this quoting mechanism.
    return json.dumps(value, ensure_ascii=True)


def runner_source(source_hash, suite, request_id, proof):
    definitions = ',\n'.join(
        '{id=' + _lua_string(case.id) + ', run=function(module, check)\n' + case.body + '\nend}'
        for case in suite.cases)
    return '''-- ROBLOXAI trusted normal-Script runner; never privileged model evaluation.
local protectedPcall, protectedRequire, protectedError = pcall, require, error
local protectedType, protectedIpairs = type, ipairs
local sts = game:GetService("StudioTestService")
-- Some Studio builds omit LoadStringEnabled from the Edit API. Test the
-- actual ordinary server context with one fixed trusted constant instead.
local dynamicOk, dynamicFunction = protectedPcall(function() return loadstring("return true") end)
if dynamicOk and protectedType(dynamicFunction) == "function" then
    sts:EndTest({error="dynamic_source_enabled"})
    return
end
local moduleInstance = game:GetService("ServerStorage"):FindFirstChild("RobloxAI_Module")
local result = {schema=SCHEMA, request_id=REQUEST, proof=PROOF,
    module_sha256=MODULE_HASH, suite_sha256=SUITE_HASH, cases={}}
local tests = {DEFINITIONS}
local loadOk, module = protectedPcall(protectedRequire, moduleInstance)
result.load_ok = loadOk
for index, case in protectedIpairs(tests) do
    local checks = 0
    local function check(condition)
        checks += 1
        if checks > 1000 then protectedError("assertion_limit", 0) end
        if not condition then protectedError("assertion_failed", 0) end
    end
    local ok = false
    if loadOk then ok = protectedPcall(case.run, module, check) end
    local passed = ok and checks > 0 and checks <= 1000
    result.cases[index] = {id=case.id, status=passed and "passed" or "failed",
        assertions=checks, reason=passed and "checks_passed" or
            (not loadOk and "module_load_failed" or (ok and "no_assertions" or "case_failed"))}
end
sts:EndTest(result)
'''.replace('SCHEMA', _lua_string(SCHEMA)).replace('REQUEST', _lua_string(request_id)).replace(
        'PROOF', _lua_string(proof)).replace('MODULE_HASH', _lua_string(source_hash)).replace(
        'SUITE_HASH', _lua_string(suite.fingerprint)).replace('DEFINITIONS', definitions)


def place_xml(module_source, runner):
    """A new world with no production IDs, imported assets or other scripts."""
    root = ET.Element('roblox', {'version': '4'})
    ET.SubElement(root, 'External').text = 'null'
    ET.SubElement(root, 'External').text = 'nil'

    def item(parent, class_name, name, **values):
        node = ET.SubElement(parent, 'Item', {'class': class_name, 'referent': 'RBX' + uuid4().hex})
        props = ET.SubElement(node, 'Properties')
        ET.SubElement(props, 'string', {'name': 'Name'}).text = name
        for key, value in values.items():
            kind = 'bool' if type(value) is bool else 'ProtectedString'
            ET.SubElement(props, kind, {'name': key}).text = str(value).lower() if kind == 'bool' else value
        return node

    item(root, 'Workspace', 'Workspace')
    storage = item(root, 'ServerStorage', 'ServerStorage')
    item(storage, 'ModuleScript', 'RobloxAI_Module', Source=module_source)
    scripts = item(root, 'ServerScriptService', 'ServerScriptService', LoadStringEnabled=False)
    item(scripts, 'Script', 'RobloxAI_TestRunner', Source=runner, Disabled=False)
    return ET.tostring(root, encoding='utf-8', xml_declaration=True)


def _unique_object(pairs):
    result = {}
    for key, value in pairs:
        if key in result:
            raise NativeTestError('duplicate_native_result_key')
        result[key] = value
    return result


def parse_result(raw, *, suite, request_id, proof, module_hash):
    """Only one complete exact-prefix result with private current correlation.

    CLI source echoes, ordinary printouts, early EndTest values, duplicate
    keys/results, invented cases and zero-assertion passes cannot pass.
    """
    if type(raw) is not bytes or len(raw) > MAX_LOG_BYTES:
        raise NativeTestError('native_output_limit')
    try:
        lines = raw.decode('utf-8', errors='strict').splitlines()
        matches = [line[len(PREFIX):] for line in lines if line.startswith(PREFIX)]
        if len(matches) != 1:
            raise NativeTestError('exactly_one_native_result_required')
        row = json.loads(matches[0], object_pairs_hook=_unique_object,
                         parse_constant=lambda _: (_ for _ in ()).throw(NativeTestError('nonfinite_native_result')))
    except (ValueError, UnicodeError, RecursionError) as exc:
        raise NativeTestError('malformed_native_result') from exc
    if (type(row) is not dict or set(row) != {'schema', 'request_id', 'proof', 'module_sha256',
                                              'suite_sha256', 'cases', 'load_ok'}
            or row['schema'] != SCHEMA or row['request_id'] != request_id or row['proof'] != proof
            or row['module_sha256'] != module_hash or row['suite_sha256'] != suite.fingerprint
            or type(row['load_ok']) is not bool or type(row['cases']) is not list
            or len(row['cases']) != len(suite.cases)):
        raise NativeTestError('uncorrelated_native_result')
    for case, expected in zip(row['cases'], suite.cases):
        if (type(case) is not dict or set(case) != {'id', 'status', 'assertions', 'reason'}
                or case['id'] != expected.id or case['status'] not in ('passed', 'failed')
                or type(case['assertions']) is not int or not 0 <= case['assertions'] <= 1001
                or case['reason'] not in ('checks_passed', 'module_load_failed', 'no_assertions', 'case_failed')
                or (case['status'] == 'passed') != (case['reason'] == 'checks_passed')
                or case['status'] == 'passed' and (not row['load_ok'] or not 1 <= case['assertions'] <= 1000)):
            raise NativeTestError('invalid_native_case_result')
    return tuple(dict(case) for case in row['cases'])


class NativeStudioTester:
    """Explicitly enabled fixed adapter; no executable/test registration in JSON.

    The Job Object enforces wall/cancel/process/memory/CPU lifecycle bounds.
    It is not a Windows security sandbox. Game code has ordinary Script
    privileges in a fresh offline place with HTTP/loadstring disabled. This
    contract does not launch player clients or promise gameplay/visual QA.
    """
    def __init__(self, executable, executable_sha256, suites, *, directory, enabled=False):
        if type(enabled) is not bool:
            raise NativeTestError('explicit_native_test_opt_in_required')
        self.enabled = enabled
        self.directory = private_directory(directory)
        self.executable = Path(executable).absolute()
        if (self.executable.name.lower() != 'robloxstudiobeta.exe'
                or type(executable_sha256) is not str or not re.fullmatch('[0-9a-f]{64}', executable_sha256)
                or type(suites) is not tuple or not suites or len(suites) > 32
                or any(type(suite) is not NativeTestSuite for suite in suites)
                or len({suite.id for suite in suites}) != len(suites)):
            raise NativeTestError('trusted_native_test_registration_required')
        self.executable_sha256 = executable_sha256
        self._suites = {suite.id: suite for suite in suites}

    def suite(self, suite_id):
        if type(suite_id) is not str or suite_id not in self._suites:
            raise NativeTestError('operator_registered_suite_required')
        return self._suites[suite_id]

    def _check_executable(self):
        # Do not follow reparse parents. OwnedWindowsProcess repeats path checks
        # immediately before CreateProcess; a local admin is in the trust base.
        for part in (self.executable, *self.executable.parents):
            if part.is_symlink() or getattr(part.lstat(), 'st_file_attributes', 0) & 0x400:
                raise NativeTestError('linked_studio_executable_refused')
        if not self.executable.is_file() or self.executable.stat().st_size > 512 * 1024**2:
            raise NativeTestError('bounded_studio_executable_required')
        digest = sha256()
        with self.executable.open('rb') as handle:
            while block := handle.read(1024**2):
                digest.update(block)
        if digest.hexdigest() != self.executable_sha256:
            raise NativeTestError('studio_executable_changed')

    def run(self, source, suite_id, *, seconds=60, cancelled=lambda: False):
        if not self.enabled:
            raise NativeTestError('native_test_worker_disabled')
        if (type(seconds) not in (int, float) or not math.isfinite(seconds)
                or not 1 <= seconds <= 300 or not callable(cancelled)):
            raise NativeTestError('bounded_native_test_deadline_required')
        module_hash, suite = source_digest(source), self.suite(suite_id)
        began = time.monotonic()
        if cancelled():
            raise NativeTestError('native_test_cancelled_before_launch')
        self._check_executable()
        root = Path(tempfile.mkdtemp(prefix='RobloxAI_OwnedTest_', dir=self.directory))
        private_directory(root)
        request_id, proof = str(uuid4()), token_hex(32)
        (root / 'trusted-bootstrap.luau').write_text(BOOTSTRAP, encoding='utf-8')
        (root / 'disposable.rbxlx').write_bytes(place_xml(source, runner_source(module_hash, suite, request_id, proof)))
        output = root / 'private-output.log'
        owner = OwnedWindowsProcess(self.executable, ('--task', 'RunScript', '--localPlaceFile',
            str(root / 'disposable.rbxlx'), '--runScriptFile', str(root / 'trusted-bootstrap.luau'),
            '--outputFile', str(output), '--quitAfterExecution'), directory=root,
            limits=ProcessLimits(memory_bytes=4 * 1024**3, processes=16, cpu_seconds=120))
        result = {'schema': SCHEMA, 'request_id': request_id, 'module_sha256': module_hash,
                  'suite_sha256': suite.fingerprint, 'outcome': 'unknown', 'cases': [],
                  'reason': 'native_test_incomplete', 'cleanup_confirmed': False}
        try:
            owner.start()
            result['created_pid'] = owner.process_id
            while True:
                # Check stop/deadline BEFORE accepting even a completed result.
                if cancelled():
                    result.update(outcome='cancelled', reason='operator_cancelled')
                    break
                if time.monotonic() - began >= seconds:
                    result.update(outcome='timeout', reason='native_test_deadline')
                    break
                if output.exists() and output.stat().st_size > MAX_LOG_BYTES:
                    result['reason'] = 'native_output_limit'
                    break
                status = owner.poll()
                if status is not None:
                    if status != 0:
                        result['reason'] = 'native_worker_exit_failed'
                        break
                    # Studio flushes CLI output when exiting. Do not accept a
                    # partial log while the process or model threads are live.
                    with output.open('rb') as handle:
                        raw = handle.read(MAX_LOG_BYTES + 1)
                    cases = parse_result(raw, suite=suite, request_id=request_id, proof=proof, module_hash=module_hash)
                    passed = all(case['status'] == 'passed' for case in cases)
                    result.update(outcome='passed' if passed else 'failed', reason='cases_complete', cases=list(cases))
                    break
                time.sleep(.025)
        except NativeTestError as exc:
            result['reason'] = str(exc)
        except Exception:
            # Raw engine/OS exceptions can include source or private paths.
            result['reason'] = 'native_worker_error'
        finally:
            try:
                owner.close()
            finally:
                result['cleanup_confirmed'] = owner.cleanup_confirmed
                result['seconds'] = round(time.monotonic() - began, 3)
                if not owner.cleanup_confirmed:
                    result.update(outcome='unknown', reason='native_cleanup_unconfirmed')
                # Public-shaped metadata only. Raw log and XML remain private;
                # the proof is deliberately absent from this retained receipt.
                (root / 'receipt.json').write_text(json.dumps(result, sort_keys=True, indent=2) + '\n', encoding='utf-8')
        return result

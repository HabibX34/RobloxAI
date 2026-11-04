# ============================================================================
# ROBLOXAI | STEP 18.5I OFFLINE TOOL ISOLATION GUARDS
# File: server/tests/test_step18_5i_offline_static_guard.py
# Version: 0.1.0
# Purpose: Keep fake-peer private-state access outside application code paths.
# Notes: AST inspection is a regression guard, not a security sandbox.
# ============================================================================
import ast
from pathlib import Path
import pytest
ROOT = Path(__file__).resolve().parents[2]
FILES = tuple(sorted((ROOT / 'server/offline_checks').glob('*.py')))


def test_application_never_imports_fake_peer_harness():
    for path in (ROOT / 'server/app').rglob('*.py'):
        for node in ast.walk(ast.parse(path.read_text(encoding='utf-8'))):
            if isinstance(node, ast.ImportFrom):
                assert not (node.module or '').startswith('offline_checks'), str(path)
            elif isinstance(node, ast.Import):
                assert all(not item.name.startswith('offline_checks') for item in node.names)


@pytest.mark.parametrize('path', FILES, ids=lambda path: path.name)
def test_offline_banner_and_no_operational_imports(path):
    code = path.read_text(encoding='utf-8')
    assert code.startswith('# ============================================================================')
    forbidden = ('subprocess', 'socket', 'requests', 'urllib', 'signal', 'multiprocessing', 'sqlite3')
    for node in ast.walk(ast.parse(code)):
        if isinstance(node, ast.ImportFrom):
            assert not (node.module or '').startswith(forbidden)
        elif isinstance(node, ast.Import):
            assert all(not item.name.startswith(forbidden) for item in node.names)
    for name in ('LocalStudioBridgeServer(', 'LocalV2ShadowTransport(',
                 'UpdateSourceAsync', 'ScriptEditorService', 'enqueue_read('):
        assert name not in code

# ============================================================================
# ROBLOXAI | STEP 18.5I3B DISABLED-BY-DEFAULT CLI TESTS
# File: server/tests/test_scoped_v2_shadow_cli.py
# Version: 0.1.0
# Purpose: Ensure CLI never opens listener without two explicit flags.
# ============================================================================
from __future__ import annotations

from try_scoped_v2_shadow import main


def test_default_inert(capsys):
    assert main([])==0
    assert 'DISABLED' in capsys.readouterr().out


def test_serve_requires_ack(capsys):
    assert main(['--serve-shadow'])==2
    assert 'BLOCKED' in capsys.readouterr().out


def test_custom_port_is_refused(capsys):
    assert main(['--serve-shadow','--acknowledge-connection-only','--port','8767'])==2
    assert 'fixed isolated port' in capsys.readouterr().out

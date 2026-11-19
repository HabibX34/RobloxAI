# ============================================================================
# ROBLOXAI | WORKFLOW PANEL CONTROL REGRESSION
# File: server/tests/test_workflow_panel.py
# Purpose: Real HTTP/registries with explicitly synthetic model/Studio workers.
# Security: No native Studio evidence or model-derived execution permission.
# ============================================================================
from dataclasses import asdict
import json
import time
from uuid import uuid4
from xml.etree import ElementTree as ET

import pytest

from app.services.job_runtime import JobRuntimeLimits
from app.services.local_editor_workspace import LocalEditorWorkspace
from app.services.workflow_panel import PanelError, WorkflowPanel
from app.services.workflow_panel_source import plugin_asset, source_text, projection_test_source
from app.tools.local_editor_contract import EditorError
from app.tools.workflow_panel_server import WorkflowPanelServer, decode_packet
from tests.test_module_workflow import environment, FakeProvider, FakeTester
from tests.test_trusted_local_editor import setup_editor, post, TARGET, NEW


def until(callback, seconds=5):
    deadline = time.monotonic() + seconds
    while time.monotonic() < deadline:
        value = callback()
        if value: return value
        time.sleep(.01)
    raise AssertionError('Expected panel state was not observed')


class Client:
    def __init__(self, panel, server):
        self.panel, self.server, self.sequence = panel, server, 0
        status, result = post(server.port, '/panel/pair', {'protocol': 1, 'nonce': str(uuid4()),
            'place': panel.session.scope.place_claims}, panel.local_pairing_token, header='X-RobloxAI-Panel-Token')
        assert status == 200, result
        self.secret, self.context = result['session'], result['context']

    def call(self, route, **values):
        self.sequence += 1
        return post(self.server.port, '/panel/' + route, {'protocol': 1, 'context': self.context,
            'sequence': self.sequence, **values}, self.secret, header='X-RobloxAI-Panel-Session')


@pytest.fixture
def panels(environment):
    made = []
    def build(*, clock=time.monotonic):
        runner, peer, session = environment(approval=True)
        panel = WorkflowPanel(session, runner.config, runner.tester, FakeProvider,
            directory=runner.store.root, target=TARGET, suite_id='Value', enabled=True, clock=clock)
        server = WorkflowPanelServer(panel, port=0)
        server.start()
        made.append(server)
        return panel, peer, Client(panel, server)
    yield build
    for server in made: server.close()


def approve_pending(panel, client, *, reject=False):
    shown = until(lambda: panel.snapshot()['reviews'])
    r = shown[0]
    code, body = client.call('review', request_id=r['request_id'], review_sha256=r['review_sha256'],
        decision='reject' if reject else 'approve', answers={'answer': 'Keep the existing interface'} if r['subject']=='question' and not reject else False)
    assert code == 200, body
    until(lambda: not panel.active or not any(p['request_id']==r['request_id'] for p in panel.snapshot()['reviews']))
    return r['subject']


def test_panel_real_reviews_then_two_fresh_graphs_keep_old_handles_fenced(panels):
    panel, peer, client = panels()
    FakeProvider.replies = [{'source': NEW}]
    assert client.call('request', request='Use value two', settings_revision=1)[0] == 200
    subjects = [approve_pending(panel, client) for _ in range(3)]
    until(lambda: not panel.active)
    assert subjects == ['plan','write','test']
    assert panel.result['outcome'] == 'completed' and peer.sources[TARGET] == NEW
    old = panel.runner.workspace.editor
    assert panel.session.editor is None
    with pytest.raises(EditorError, match='cancelled'):
        old.read_guard(TARGET, client.context)
    FakeProvider.replies = [{'source': NEW}]
    assert client.call('request', request='Verify value two again', settings_revision=1)[0] == 200
    until(lambda: panel.snapshot()['reviews'])
    old.close()  # A retained old handle must not close the current peer channel.
    assert panel.session.channel.binding() == client.context
    approve_pending(panel, client)
    until(lambda: not panel.active)
    assert panel.result['outcome'] == 'completed'
    assert len(peer.commands) == len(panel.session.journal.rows()) == 1


def test_stale_review_cannot_authorize_and_stop_rejects_late_input(panels):
    panel, peer, client = panels()
    FakeProvider.replies = [{'source': NEW}]
    assert client.call('request', request='Use value two', settings_revision=1)[0] == 200
    r = until(lambda: panel.snapshot()['reviews'])[0]
    assert client.call('review', request_id=r['request_id'], review_sha256='0'*64,
                       decision='approve', answers=False)[0] == 403
    assert not peer.commands and not panel.session.journal.rows()
    assert client.call('stop', job_id=panel.job_id)[0] == 200
    until(lambda: not panel.active)
    assert panel.result['outcome'] == 'cancelled' and panel.runner.store.cancelled(panel.job_id)
    assert client.call('review', request_id=r['request_id'], review_sha256=r['review_sha256'],
                       decision='approve', answers=False)[0] == 403
    assert not peer.commands


def test_panel_question_is_data_and_rejection_grants_no_write(panels):
    panel, peer, client = panels()
    FakeProvider.replies = [{'question': 'Keep the interface?'}, {'source': NEW}]
    assert client.call('request', request='Use value two', settings_revision=1)[0] == 200
    assert approve_pending(panel, client) == 'question'
    assert approve_pending(panel, client, reject=True) == 'plan'
    until(lambda: not panel.active)
    assert panel.result['outcome'] == 'blocked' and not peer.commands
    assert FakeProvider.seen[1]['reviewed_answers'] == [{'answer':'Keep the existing interface'}]


def test_idle_caps_revisions_and_replay_cannot_expand_scope(panels):
    panel, peer, client = panels()
    limits = dict(panel.limits, actions=20, seconds=60)
    assert client.call('settings', settings_revision=1, limits=limits)[0] == 200
    assert client.call('request', request='Use value two', settings_revision=1)[0] == 403
    assert client.call('settings', settings_revision=2, limits=dict(limits, actions=500))[0] == 403
    assert client.call('settings', settings_revision=2, limits=dict(limits, require_approval=False))[0] == 403
    body = {'protocol':1, 'context':client.context, 'sequence':client.sequence, 'settings_revision':2, 'limits':limits}
    assert post(client.server.port, '/panel/settings', body, client.secret, header='X-RobloxAI-Panel-Session')[0] == 403
    FakeProvider.replies = [{'source':NEW}]
    assert client.call('request', request='Use value two', settings_revision=2)[0] == 200
    until(lambda: panel.snapshot()['reviews'])
    assert client.call('settings', settings_revision=2, limits=limits)[0] == 403
    history = panel.runner.store.get(panel.job_id)
    assert history['definition']['limits']['actions'] == 20 and history['definition']['limits']['seconds'] == 60
    assert client.call('request', request='Another overlapping job', settings_revision=2)[0] == 403
    assert not peer.commands


def test_lost_ui_heartbeat_fences_job_without_a_new_request(panels):
    tick = [100.0]
    panel, peer, client = panels(clock=lambda: tick[0])
    FakeProvider.replies = [{'source': NEW}]
    assert client.call('request', request='Use value two', settings_revision=1)[0] == 200
    until(lambda: panel.snapshot()['reviews'])
    tick[0] += 10.1
    until(lambda: not panel.active)
    assert panel.result['outcome'] == 'cancelled' and not peer.commands
    assert client.call('poll')[0] == 403


def test_uncertain_edit_keeps_graph_quarantined_and_cannot_start_another_job(panels):
    panel,peer,client=panels()
    peer.false_success=True  # Peer claims applied; genuine fresh read finds OLD.
    FakeProvider.replies=[{'source':NEW}]
    assert client.call('request',request='Use value two',settings_revision=1)[0]==200
    assert approve_pending(panel,client)=='plan'
    assert approve_pending(panel,client)=='write'
    until(lambda:not panel.active)
    assert panel.result['outcome']=='interrupted' and panel.result['requires_reconnection'] is True
    assert panel.session.journal.unresolved() and panel.snapshot()['can_start_job'] is False
    assert client.call('request',request='Retry old edit',settings_revision=1)[0]==403
    assert len(peer.commands)==1 and not panel.runner.tester.calls


@pytest.mark.parametrize('extra', [{'Origin':'http://example.com'}, {'Host':'evil.local'},
    {'Transfer-Encoding':'chunked'}, {'Content-Encoding':'gzip'}, {'Expect':'100-continue'}])
def test_browser_and_ambiguous_headers_cannot_create_jobs(panels, extra):
    panel, peer, client = panels()
    code, _ = post(client.server.port, '/panel/request', {'protocol':1,'context':client.context,
        'sequence':1,'request':'Untrusted request','settings_revision':1}, client.secret,
        header='X-RobloxAI-Panel-Session', extra=extra)
    assert code == 403 and panel.job_id is None and not peer.commands
    assert client.call('poll')[0] == 200  # A rejected frame cannot advance sequence.


@pytest.mark.parametrize('raw', [b'{"a":1,"a":2}',b'{"a":NaN}',b'\xff',b'['*2000+b']'*2000,b'x'*16385,
    b'{"a":'+b'['*20+b']'*20+b'}'], ids=['duplicate','nonfinite','utf8','array-root','size','depth'])
def test_malformed_packets_refused(raw):
    with pytest.raises(PanelError): decode_packet(raw)


def test_busy_editor_cannot_retire_or_change_its_current_offer(setup_editor):
    session, peer, workspace = setup_editor()
    peer.pause_editor.set()
    preview = workspace.propose(TARGET, NEW)
    pending = workspace.editor.prepare(preview.preview_id)
    with pytest.raises(EditorError, match='idle_resolved'):
        session.retire_dispatcher(workspace.editor)
    assert session.editor is workspace.editor
    peer.pause_editor.clear()
    assert workspace.editor.finish(pending).outcome == 'verified'
    session.retire_dispatcher(workspace.editor)
    fresh = LocalEditorWorkspace(session, {'assistant': {'require_approval':True}})
    workspace.editor.close()
    assert session.channel.binding() is not None
    with pytest.raises(EditorError, match='cancelled'):
        workspace.editor.prepare(preview.preview_id)
    assert fresh.editor is session.editor


def test_panel_package_is_separate_exact_source():
    asset = plugin_asset()
    tree = ET.fromstring(asset)
    assert tree.find(".//ProtectedString[@name='Source']").text == source_text()
    assert asset == plugin_asset()
    # Verify the shipped asset too: deterministic regeneration alone cannot
    # detect a stale package or checkout newline conversion of its source.
    from app.services.workflow_panel_source import ROOT
    assert (ROOT/'studio_plugin/RobloxAI_Workflow_Panel.rbxmx').read_bytes() == asset


def test_projection_harness_uses_the_actual_job_badge_functions():
    code = source_text()
    helpers = code[code.index('local function trustText('):code.index('-- END PURE JOB PROJECTIONS')]
    assert helpers in projection_test_source()
    assert 'native_plugin_ui=false' in projection_test_source()

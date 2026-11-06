# ============================================================================
# ROBLOXAI | STEP 18.5 NEXT V2 PROTOCOL DESIGN TESTS
# File: server/tests/test_v2_live_protocol_design.py
# Version: 0.1.2
# Purpose: Reject confused frames, stale bindings, time extension and false closure.
# Notes: Bounded parameter IDs keep large payloads out of Windows test env vars.
# ============================================================================
from dataclasses import replace
from hashlib import sha256
from pathlib import Path
import json
import socket
import subprocess
import pytest
from offline_checks import v2_live_protocol_design as design

FRAMES = {f['kind']: f for f in design.fixture_frames()}
ROOT = Path(__file__).resolve().parents[2]


def decode(obj):
    return design.decode_proposal(design.canonical(obj).encode('ascii'))


@pytest.mark.parametrize('kind', tuple(FRAMES))
def test_each_fixed_frame_is_inert_and_redacts_payload(kind):
    parsed = decode(FRAMES[kind])
    assert parsed.kind == kind
    assert '00000000' not in repr(parsed) and 'return {' not in repr(parsed)
    for field in ('can_deliver_commands', 'permits_studio_mutation',
                  'independently_attested', 'atomic_crash_fence_proven'):
        assert getattr(parsed, field) is False


@pytest.mark.parametrize('kind', tuple(FRAMES))
def test_additional_field_or_secret_is_not_accepted(kind):
    bad = {**FRAMES[kind], 'token': 'PRIVATE-SENTINEL'}
    with pytest.raises(design.ProtocolDesignError) as caught:
        decode(bad)
    assert 'PRIVATE-SENTINEL' not in str(caught.value)


@pytest.mark.parametrize('bad', ['robloxai-scoped-cas-lab-v1',
    'robloxai-scoped-cas-lab-v2-shadow', 'robloxai-scoped-cas-lab-v2-design-only',
    None, True])
def test_no_legacy_or_shadow_fallback(bad):
    with pytest.raises(design.ProtocolDesignError):
        decode({**FRAMES['poll'], 'protocol': bad})


@pytest.mark.parametrize('name,value', [('design_only', False), ('commands_enabled', True),
    ('design_only', 1), ('commands_enabled', 0), ('seq', True), ('seq', 0),
    ('seq', 1.0), ('seq', 1_000_001), ('host_epoch', 'not-a-uuid'),
    ('host_epoch', '00000000-0000-1000-8000-000000000001')])
def test_envelope_type_and_bounds_are_exact(name, value):
    with pytest.raises(design.ProtocolDesignError):
        decode({**FRAMES['poll'], name: value})


@pytest.mark.parametrize('raw', [b'', b'[]', b'{}', b'null', b'{', b'\xff',
    b'{"kind":"poll","kind":"poll"}', b'{"kind":NaN}',
    b'['*1200+b']'*1200, b' '*65_537],
    ids=['empty', 'array', 'object', 'null', 'truncated', 'invalid-utf8',
         'duplicate-key', 'nonfinite', 'deep-nesting', 'oversize-65537-bytes'])
def test_malformed_or_resource_exhausting_json_rejected(raw):
    with pytest.raises(design.ProtocolDesignError):
        design.decode_proposal(raw)


def test_duplicate_and_nonfinite_fields_are_rejected_inside_known_frame():
    raw = design.canonical(FRAMES['poll'])
    for bad in (raw[:-1] + ',"seq":2}', raw.replace('"seq":1', '"seq":NaN')):
        with pytest.raises(design.ProtocolDesignError):
            design.decode_proposal(bad.encode())


@pytest.mark.parametrize('field,value', [('target', 'Workspace/Game'), ('script_class', 'Script'),
    ('pending_ms', 150001), ('lease_ms', 2001), ('max_callbacks', 17),
    ('human_confirmation', 'WRITE ALL'), ('expected_source', 'return 1'),
    ('proposed_source', design.SOURCE_HEADER + '\0'),
    ('proposed_source', design.SOURCE_HEADER + '\ud800'),
    ('proposed_source', design.SOURCE_HEADER + 'x'*4096),
    ('expected_sha256', 'A'*64), ('binding_sha256', '0'*64)],
    ids=['wrong-target', 'wrong-class', 'pending-limit', 'lease-limit',
         'callback-limit', 'wrong-confirmation', 'missing-source-header',
         'source-nul', 'source-surrogate', 'source-oversize',
         'uppercase-source-digest', 'wrong-binding-digest'])
def test_offer_scope_source_binding_and_fixed_bounds(field, value):
    with pytest.raises(design.ProtocolDesignError):
        decode({**FRAMES['offer'], field: value})


def test_full_binding_covers_every_material_field_even_valid_changes():
    original = FRAMES['offer']
    assert design.binding_digest(original) == 'b54cd4e44592169b55534ad31c56e4e8c5836f0934d2a3b7c759b6a5ca1bff97'
    for field in design.BINDING_FIELDS:
        changed = dict(original)
        changed[field] = changed[field] + 1 if type(changed[field]) is int else changed[field] + 'x'
        assert design.binding_digest(changed) != original['binding_sha256'], field
    # A response sequence is not part of the one-offer content binding.
    assert design.binding_digest({**original, 'seq': 2}) == original['binding_sha256']


def test_source_bytes_are_never_newline_normalized():
    offer = dict(FRAMES['offer'])
    offer['proposed_source'] = design.SOURCE_HEADER + 'return { value = 2 }\r\n'
    offer['proposed_sha256'] = sha256(offer['proposed_source'].encode()).hexdigest()
    offer['human_confirmation'] = 'WRITE ' + offer['proposed_sha256'][:12].upper()
    offer['binding_sha256'] = design.binding_digest(offer)
    assert decode(offer).kind == 'offer'
    assert offer['binding_sha256'] != FRAMES['offer']['binding_sha256']


@pytest.mark.parametrize('field', design.CONTEXT + design.IDENTITY)
def test_every_context_and_offer_identity_is_checked(field):
    obs = dict(FRAMES['receipt'])
    obs[field] = 'f'*64 if field == 'binding_sha256' else 'aaaaaaaa-aaaa-4aaa-8aaa-aaaaaaaaaaaa'
    assert design.correlate_proposal(decode(FRAMES['offer']), decode(obs), expected_seq=1).status == 'blocked'


@pytest.mark.parametrize('seq', [0, 2, True, 1.0, 1_000_001])
def test_correlation_never_accepts_replay_or_noncanonical_expected_sequence(seq):
    assert design.correlate_proposal(decode(FRAMES['offer']), decode(FRAMES['receipt']),
                                     expected_seq=seq).status == 'blocked'


def test_lease_must_echo_the_current_probe_challenge():
    offer, lease = decode(FRAMES['offer']), decode(FRAMES['lease'])
    assert design.correlate_proposal(offer, lease, expected_seq=1,
        probe_challenge=FRAMES['lease']['probe_challenge']).status == 'local_guard_match'
    assert design.correlate_proposal(offer, lease, expected_seq=1).status == 'blocked'
    assert design.correlate_proposal(offer, lease, expected_seq=1,
        probe_challenge='aaaaaaaa-aaaa-4aaa-8aaa-aaaaaaaaaaaa').status == 'blocked'


@pytest.mark.parametrize('outcome,digest,valid', [
    ('proposed_observed', FRAMES['offer']['proposed_sha256'], True),
    ('baseline_observed', FRAMES['offer']['expected_sha256'], True),
    ('baseline_observed', FRAMES['offer']['proposed_sha256'], False),
    ('other_observed', 'f'*64, True),
    ('other_observed', FRAMES['offer']['expected_sha256'], False),
    ('unknown', None, True)])
def test_result_claim_and_digest_must_agree(outcome, digest, valid):
    result = decode({**FRAMES['result'], 'outcome': outcome, 'observed_sha256': digest})
    actual = design.correlate_proposal(decode(FRAMES['offer']), result, expected_seq=1)
    assert (actual.status == 'local_guard_match') is valid
    assert actual.permits_studio_mutation is False


TIMING = dict(receipt_ms=1000, probe_sent_ms=1100, probe_received_ms=1200,
              now_ms=1300, remaining_offer_ms=149_900, callback_attempt=1)


@pytest.mark.parametrize('field,value', [('now_ms', 3100), ('now_ms', 151000),
    ('now_ms', 1199), ('probe_received_ms', 1000), ('probe_sent_ms', 999),
    ('callback_attempt', 17), ('callback_attempt', 0), ('callback_attempt', True),
    ('remaining_offer_ms', 0), ('remaining_offer_ms', 150001),
    ('now_ms', float('nan')), ('now_ms', design.MAX_INTEGER)])
def test_clock_deadline_lease_and_callback_failures(field, value):
    assert design.callback_timing(**{**TIMING, field: value}).status == 'blocked'


def test_network_delay_is_charged_to_the_lease():
    # Receipt at 3000 cannot grant a fresh two seconds: send was at 1100.
    assert design.callback_timing(**{**TIMING, 'probe_received_ms': 3000,
                                   'now_ms': 3100}).status == 'blocked'
    assert design.callback_timing(**{**TIMING, 'now_ms': 3099}).status == 'local_guard_match'


def test_short_host_remaining_time_also_starts_at_send():
    assert design.callback_timing(**{**TIMING, 'remaining_offer_ms': 200}).status == 'blocked'
    assert design.callback_timing(**{**TIMING, 'remaining_offer_ms': 201}).status == 'local_guard_match'


def test_fresh_probe_never_extends_original_pending_deadline():
    assert design.callback_timing(receipt_ms=1000, probe_sent_ms=150000,
        probe_received_ms=150001, now_ms=151000, remaining_offer_ms=2000,
        callback_attempt=1).status == 'blocked'


@pytest.mark.parametrize('prefix', [('prepare', 'offer_intent'),
    ('prepare', 'offer_intent', 'receipt'),
    ('prepare', 'offer_intent', 'receipt', 'result_proposed')])
def test_fault_is_sticky_after_offer_may_exist(prefix):
    ledger = design.OfflineUncertaintyLedger()
    for event in prefix:
        ledger.observe(event)
    assert ledger.observe('fault') == 'unknown'
    for event in ledger.EVENTS:
        assert ledger.observe(event) == 'unknown'


def test_baseline_readback_cannot_prove_an_offer_was_not_delivered():
    ledger = design.OfflineUncertaintyLedger()
    for event in ('prepare', 'offer_intent', 'receipt'):
        ledger.observe(event)
    assert ledger.observe('readback_baseline') == 'unknown'


def test_result_without_fresh_readback_is_not_final_observation():
    ledger = design.OfflineUncertaintyLedger()
    for event in ('prepare', 'offer_intent', 'receipt', 'result_proposed'):
        ledger.observe(event)
    assert ledger.state == 'plugin_reported_proposed'
    assert ledger.observe('readback_proposed') == 'observed_proposed'


def test_design_tools_have_no_network_process_or_file_effect(monkeypatch):
    def denied(*args, **kwargs):
        pytest.fail('external effect attempted by inert design checks')
    monkeypatch.setattr(socket, 'socket', denied)
    monkeypatch.setattr(subprocess, 'Popen', denied)
    monkeypatch.setattr(Path, 'open', denied)
    assert design.design_report()['design_checks_passed'] is True


def test_machine_contract_and_examples_match_reference():
    contract = json.loads((ROOT/'docs/STEP18/18.5/v2_live_design/protocol_contract.json').read_text())
    vectors = json.loads((ROOT/'docs/STEP18/18.5/v2_live_design/golden_frames.json').read_text())
    assert contract['frame_fields'] == {k:list(v) for k,v in design.FRAME_FIELDS.items()}
    assert contract['binding_fields'] == list(design.BINDING_FIELDS)
    assert contract['protocol'] == design.PROTOCOL
    assert vectors['frames'] == list(design.fixture_frames())
    assert vectors['binding_sha256'] == FRAMES['offer']['binding_sha256']


def test_design_diagnostic_is_deterministic_without_claiming_live_safety():
    first = design.design_report()
    assert first == design.design_report()
    digest = first.pop('report_content_sha256')
    assert sha256(design.canonical(first).encode('ascii')).hexdigest() == digest
    assert first['frame_count'] == 12 and first['live_implementation_ready'] is False
    with pytest.raises(design.ProtocolDesignError):
        replace(decode(FRAMES['offer']), can_deliver_commands=True)


def test_pair_challenge_and_plugin_nonce_echo_are_checked():
    hello, paired = decode(FRAMES['hello']), decode(FRAMES['paired'])
    assert design.correlate_pairing(hello, paired,
        expected_challenge=FRAMES['hello']['pair_challenge']).status == 'local_guard_match'
    assert design.correlate_pairing(hello, paired,
        expected_challenge='aaaaaaaa-aaaa-4aaa-8aaa-aaaaaaaaaaaa').status == 'blocked'


@pytest.mark.parametrize('field', ['plugin_nonce', 'pair_challenge'])
def test_mismatched_pair_response_is_blocked(field):
    bad = {**FRAMES['paired'], field: 'aaaaaaaa-aaaa-4aaa-8aaa-aaaaaaaaaaaa'}
    assert design.correlate_pairing(decode(FRAMES['hello']), decode(bad),
        expected_challenge=FRAMES['hello']['pair_challenge']).status == 'blocked'


def test_last_permitted_callback_is_still_only_a_local_check():
    decision = design.callback_timing(**{**TIMING, 'callback_attempt': 16})
    assert decision.status == 'local_guard_match'
    assert decision.permits_studio_mutation is False
    assert decision.atomic_crash_fence_proven is False


def test_parameter_ids_remain_bounded_for_windows_environment(request):
    # Pytest publishes nodeid + phase in PYTEST_CURRENT_TEST. On Windows an
    # individual environment value cannot hold the old 65,537-byte payload ID.
    # Inspect real collected IDs, including both modules, without shortening
    # any adversarial input or relying on the current platform to reproduce it.
    modules = {'test_v2_live_protocol_design.py', 'test_v2_live_protocol_design_cli.py'}
    identifiers = [item.nodeid for item in request.session.items
                   if item.path.name in modules]
    assert identifiers, 'v2 design cases were not collected'
    assert all(len(name.encode('utf-16-le')) // 2 <= 512 for name in identifiers), (
        'v2 design test identifiers must use bounded descriptive parameter IDs')

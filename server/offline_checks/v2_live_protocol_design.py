# ============================================================================
# ROBLOXAI | STEP 18.5 NEXT LIVE V2 PROTOCOL DESIGN REFERENCE
# File: server/offline_checks/v2_live_protocol_design.py
# Version: 0.1.0
# Purpose: Validate inert proposal frames, local timing and uncertainty rules.
# Notes: No listener, credentials, source editor, journal or delivery capability.
#        A valid proposal is not authentication, authorization or a live frame.
# ============================================================================
from __future__ import annotations

from dataclasses import dataclass, field
from hashlib import sha256
import json
import re
from uuid import UUID

PROTOCOL = 'robloxai-scoped-cas-lab-v2-proposal-1'
MAX_FRAME_BYTES = 65_536
MAX_SOURCE_BYTES = 4096
MAX_INTEGER = 2**53 - 1
MAX_SEQUENCE = 1_000_000
PENDING_MS = 150_000
LEASE_MS = 2000
MAX_CALLBACKS = 16
SOURCE_HEADER = '-- ROBLOXAI SCOPED LAB TEST ONLY\n'
TARGETS = ('ServerStorage/RobloxAI_Scoped_Test_A',
           'ServerStorage/RobloxAI_Scoped_Test_B')
CONTEXT = ('host_epoch', 'read_binding', 'scoped_epoch', 'plugin_nonce')
IDENTITY = ('transaction_id', 'request_id', 'capability_id', 'binding_sha256')
BASE = ('protocol', 'design_only', 'commands_enabled', 'kind')
# These field sets are the machine-readable grammar. All objects are flat.
FRAME_FIELDS = {
    'hello': BASE + ('plugin_nonce', 'pair_challenge', 'claimed_universe_id', 'claimed_place_id', 'claimed_user_id'),
    'paired': BASE + CONTEXT + ('pair_challenge',),
    'poll': BASE + CONTEXT + ('seq',),
    'idle': BASE + CONTEXT + ('seq',),
    'offer': BASE + CONTEXT + ('seq',) + IDENTITY + (
        'operation', 'target', 'script_class', 'expected_source', 'proposed_source',
        'expected_sha256', 'proposed_sha256', 'pending_ms', 'lease_ms',
        'max_callbacks', 'human_confirmation'),
    'receipt': BASE + CONTEXT + ('seq',) + IDENTITY,
    'probe': BASE + CONTEXT + ('seq',) + IDENTITY + ('probe_challenge',),
    'lease': BASE + CONTEXT + ('seq',) + IDENTITY + ('probe_challenge', 'remaining_offer_ms'),
    'result': BASE + CONTEXT + ('seq',) + IDENTITY + ('outcome', 'observed_sha256'),
    'revoke': BASE + CONTEXT + ('seq',) + IDENTITY + ('reason',),
    'disconnect': BASE + CONTEXT + ('seq', 'reason'),
    'ack': BASE + CONTEXT + ('seq',) + IDENTITY + ('acknowledged_kind',),
}
REASONS = ('human_stop', 'session_changed', 'deadline', 'policy_changed', 'protocol_error')
OUTCOMES = ('proposed_observed', 'baseline_observed', 'other_observed', 'unknown')
# Fixed order and UTF-8 length prefixes avoid language-dependent JSON ordering.
BINDING_FIELDS = ('protocol',) + CONTEXT + ('transaction_id', 'request_id', 'capability_id',
    'operation', 'target', 'script_class', 'expected_source', 'proposed_source',
    'expected_sha256', 'proposed_sha256', 'pending_ms', 'lease_ms', 'max_callbacks',
    'human_confirmation')
_HEX = re.compile(r'[0-9a-f]{64}\Z', re.ASCII)


class ProtocolDesignError(ValueError):
    """Fixed reason codes only; never include a peer's source or identifiers."""


def canonical(value: object) -> str:
    return json.dumps(value, sort_keys=True, separators=(',', ':'),
                      ensure_ascii=True, allow_nan=False)


def _integer(value: object, lower: int, upper: int) -> None:
    if type(value) is not int or not lower <= value <= upper:
        raise ProtocolDesignError('invalid_bounded_integer')


def _uuid(value: object) -> None:
    if type(value) is not str:
        raise ProtocolDesignError('canonical_uuid4_required')
    try:
        parsed = UUID(value)
    except (ValueError, AttributeError):
        raise ProtocolDesignError('canonical_uuid4_required') from None
    if parsed.version != 4 or str(parsed) != value:
        raise ProtocolDesignError('canonical_uuid4_required')


def _digest(value: object) -> None:
    if type(value) is not str or not _HEX.fullmatch(value):
        raise ProtocolDesignError('canonical_sha256_required')


def _source(value: object) -> str:
    if type(value) is not str or not value.startswith(SOURCE_HEADER):
        raise ProtocolDesignError('disposable_fixture_header_required')
    try:
        data = value.encode('utf-8', errors='strict')
    except UnicodeError:
        raise ProtocolDesignError('source_utf8_required') from None
    if not len(SOURCE_HEADER.encode()) < len(data) <= MAX_SOURCE_BYTES or b'\0' in data:
        raise ProtocolDesignError('source_size_or_null_rejected')
    return sha256(data).hexdigest()


def binding_digest(offer: dict) -> str:
    """Deterministic binding, not an authenticator or a bearer capability.

    Every named value is encoded as its UTF-8 text (decimal for integers).
    The fixed field name, NUL, decimal byte length, colon and value are added
    in BINDING_FIELDS order. Sources are not newline-normalized.
    """
    if type(offer) is not dict or any(name not in offer for name in BINDING_FIELDS):
        raise ProtocolDesignError('complete_binding_material_required')
    blob = bytearray(b'ROBLOXAI V2 PROPOSAL BINDING V1\0')
    for name in BINDING_FIELDS:
        value = offer[name]
        if type(value) not in (str, int):
            raise ProtocolDesignError('invalid_binding_scalar')
        try:
            data = str(value).encode('utf-8', errors='strict')
        except UnicodeError:
            raise ProtocolDesignError('binding_utf8_required') from None
        if len(data) > MAX_SOURCE_BYTES:
            raise ProtocolDesignError('binding_value_oversize')
        blob.extend(name.encode('ascii') + b'\0' + str(len(data)).encode('ascii') + b':' + data)
    return sha256(blob).hexdigest()


def _pairs(rows: list[tuple[str, object]]) -> dict:
    result = {}
    for name, value in rows:
        if name in result:
            raise ProtocolDesignError('duplicate_json_key')
        result[name] = value
    return result


def _constant(_: str) -> None:
    raise ProtocolDesignError('nonfinite_json_rejected')


@dataclass(frozen=True, repr=False)
class ProposalFrame:
    kind: str
    fields: tuple[tuple[str, object], ...] = field(repr=False)
    can_deliver_commands: bool = False
    permits_studio_mutation: bool = False
    independently_attested: bool = False
    atomic_crash_fence_proven: bool = False

    def __post_init__(self) -> None:
        if any(getattr(self, name) is not False for name in (
            'can_deliver_commands', 'permits_studio_mutation',
            'independently_attested', 'atomic_crash_fence_proven')):
            raise ProtocolDesignError('proposal_cannot_grant_authority')

    def __repr__(self) -> str:
        return 'ProposalFrame(<inert design; peer data redacted>)'


def decode_proposal(raw: bytes) -> ProposalFrame:
    """Strict flat JSON only. Parsing does not authenticate any peer."""
    if type(raw) is not bytes or not 2 <= len(raw) <= MAX_FRAME_BYTES:
        raise ProtocolDesignError('invalid_frame_size')
    try:
        obj = json.loads(raw.decode('utf-8', errors='strict'),
                         object_pairs_hook=_pairs, parse_constant=_constant)
    except ProtocolDesignError:
        raise
    except (ValueError, UnicodeError, RecursionError):
        raise ProtocolDesignError('invalid_frame_json') from None
    if type(obj) is not dict or type(obj.get('kind')) is not str or obj['kind'] not in FRAME_FIELDS:
        raise ProtocolDesignError('unknown_frame_kind')
    if set(obj) != set(FRAME_FIELDS[obj['kind']]):
        raise ProtocolDesignError('unexpected_frame_fields')
    if any(type(value) in (dict, list) for value in obj.values()):
        raise ProtocolDesignError('flat_frame_required')
    if (obj['protocol'] != PROTOCOL or obj['design_only'] is not True
            or obj['commands_enabled'] is not False):
        raise ProtocolDesignError('inert_proposal_protocol_required')
    for name in CONTEXT + ('transaction_id', 'request_id', 'capability_id',
                            'pair_challenge', 'probe_challenge'):
        if name in obj:
            _uuid(obj[name])
    if all(name in obj for name in CONTEXT):
        if len({obj[name] for name in CONTEXT}) != len(CONTEXT):
            raise ProtocolDesignError('separate_context_labels_required')
    if 'transaction_id' in obj and len({obj[name] for name in IDENTITY[:-1]}) != 3:
        raise ProtocolDesignError('separate_transaction_request_capability_ids_required')
    if 'seq' in obj:
        _integer(obj['seq'], 1, MAX_SEQUENCE)
    for name in ('claimed_universe_id', 'claimed_place_id', 'claimed_user_id'):
        if name in obj:
            _integer(obj[name], 0, MAX_INTEGER)
    if 'binding_sha256' in obj:
        _digest(obj['binding_sha256'])
    if 'reason' in obj and obj['reason'] not in REASONS:
        raise ProtocolDesignError('unknown_fixed_reason')
    kind = obj['kind']
    if kind == 'offer':
        if (obj['operation'] != 'scoped_cas' or obj['target'] not in TARGETS
                or obj['script_class'] != 'ModuleScript'):
            raise ProtocolDesignError('disposable_scope_required')
        before, after = _source(obj['expected_source']), _source(obj['proposed_source'])
        if (before == after or obj['expected_sha256'] != before or obj['proposed_sha256'] != after):
            raise ProtocolDesignError('source_hash_mismatch_or_no_change')
        for name, expected in (('pending_ms', PENDING_MS), ('lease_ms', LEASE_MS),
                               ('max_callbacks', MAX_CALLBACKS)):
            if type(obj[name]) is not int or obj[name] != expected:
                raise ProtocolDesignError('fixed_timing_and_callback_limits_required')
        if obj['human_confirmation'] != 'WRITE ' + after[:12].upper():
            raise ProtocolDesignError('exact_human_confirmation_required')
        if obj['binding_sha256'] != binding_digest(obj):
            raise ProtocolDesignError('offer_binding_mismatch')
    elif kind == 'lease':
        _integer(obj['remaining_offer_ms'], 1, PENDING_MS)
    elif kind == 'result':
        if obj['outcome'] not in OUTCOMES:
            raise ProtocolDesignError('unknown_result_observation')
        if obj['outcome'] == 'unknown':
            if obj['observed_sha256'] is not None:
                raise ProtocolDesignError('unknown_result_has_no_digest')
        else:
            _digest(obj['observed_sha256'])
    elif kind == 'ack' and obj['acknowledged_kind'] not in ('receipt', 'result'):
        raise ProtocolDesignError('ack_kind_rejected')
    return ProposalFrame(kind, tuple(sorted(obj.items())))


@dataclass(frozen=True)
class DesignDecision:
    status: str
    reason: str
    can_deliver_commands: bool = False
    permits_studio_mutation: bool = False
    independently_attested: bool = False
    atomic_crash_fence_proven: bool = False


def correlate_pairing(hello: ProposalFrame, paired: ProposalFrame, *,
                      expected_challenge: str) -> DesignDecision:
    """Stateless challenge/nonce comparison; no credential or replay registry."""
    try:
        if (type(hello) is not ProposalFrame or type(paired) is not ProposalFrame
                or hello.kind != 'hello' or paired.kind != 'paired'):
            raise ProtocolDesignError('pairing_proposals_required')
        _uuid(expected_challenge)
        request, response = dict(hello.fields), dict(paired.fields)
        if (request['pair_challenge'] != expected_challenge
                or response['pair_challenge'] != expected_challenge
                or request['plugin_nonce'] != response['plugin_nonce']):
            raise ProtocolDesignError('pairing_challenge_or_nonce_mismatch')
    except (ProtocolDesignError, KeyError, TypeError):
        return DesignDecision('blocked', 'pairing_correlation_failed')
    return DesignDecision('local_guard_match', 'pairing_claim_match_not_studio_attestation')


def correlate_proposal(offer: ProposalFrame, observation: ProposalFrame, *,
                       expected_seq: int, probe_challenge: str | None = None) -> DesignDecision:
    """Compare parsed metadata with a caller's synthetic expected sequence.

    This does not authenticate the caller, advance a session or mint a lease.
    A future host must derive expected values from its private trusted state.
    """
    try:
        if type(offer) is not ProposalFrame or type(observation) is not ProposalFrame:
            raise ProtocolDesignError('parsed_proposals_required')
        if offer.kind != 'offer' or observation.kind not in (
                'receipt', 'probe', 'lease', 'result', 'revoke', 'ack'):
            raise ProtocolDesignError('correlated_observation_kind_required')
        _integer(expected_seq, 1, MAX_SEQUENCE)
        before, current = dict(offer.fields), dict(observation.fields)
        if any(before[name] != current[name] for name in CONTEXT + IDENTITY):
            raise ProtocolDesignError('context_or_exact_offer_binding_mismatch')
        if current['seq'] != expected_seq:
            raise ProtocolDesignError('sequence_mismatch')
        if observation.kind == 'lease':
            _uuid(probe_challenge)
            if current['probe_challenge'] != probe_challenge:
                raise ProtocolDesignError('probe_challenge_mismatch')
        if observation.kind == 'result':
            expected = {'proposed_observed': before['proposed_sha256'],
                        'baseline_observed': before['expected_sha256'], 'unknown': None}
            if current['outcome'] in expected:
                if current['observed_sha256'] != expected[current['outcome']]:
                    raise ProtocolDesignError('result_observation_digest_mismatch')
            elif current['observed_sha256'] in (before['expected_sha256'], before['proposed_sha256']):
                raise ProtocolDesignError('other_observation_is_not_distinct')
    except (ProtocolDesignError, KeyError, TypeError):
        return DesignDecision('blocked', 'proposal_correlation_failed')
    return DesignDecision('local_guard_match', 'metadata_match_not_authenticated_or_authorized')


def callback_timing(*, receipt_ms: int, probe_sent_ms: int, probe_received_ms: int,
                    now_ms: int, remaining_offer_ms: int, callback_attempt: int) -> DesignDecision:
    """All timestamps come from ONE synthetic plugin monotonic clock.

    Lease age starts at probe SEND, not response receipt. This conservatively
    charges network delay to the lease. A matched local guard cannot exclude
    a host crash after the probe, and cannot invoke an editor operation.
    """
    try:
        for value in (receipt_ms, probe_sent_ms, probe_received_ms, now_ms):
            _integer(value, 0, MAX_INTEGER - PENDING_MS)
        _integer(remaining_offer_ms, 1, PENDING_MS)
        _integer(callback_attempt, 1, MAX_CALLBACKS)
        if not receipt_ms <= probe_sent_ms <= probe_received_ms <= now_ms:
            raise ProtocolDesignError('local_clock_order_rejected')
        deadline = min(receipt_ms + PENDING_MS,
                       probe_sent_ms + min(LEASE_MS, remaining_offer_ms))
        if now_ms >= deadline:
            raise ProtocolDesignError('immutable_deadline_or_lease_expired')
    except ProtocolDesignError as error:
        return DesignDecision('blocked', str(error))
    return DesignDecision('local_guard_match', 'local_timing_only_host_crash_race_remains')


class OfflineUncertaintyLedger:
    """Symbolic durable-state requirements, not a journal implementation.

    Once offer intent exists, loss or contradictory observations are unknown.
    Later observations never silently reopen quarantine. No retry operation
    exists. Even the final observation is a plugin report, not write authority.
    """
    EVENTS = ('prepare', 'offer_intent', 'receipt', 'result_proposed',
              'readback_proposed', 'readback_baseline', 'fault', 'close')

    def __init__(self) -> None:
        self.state = 'new'

    def observe(self, event: str) -> str:
        if type(event) is not str or event not in self.EVENTS:
            raise ProtocolDesignError('fixed_ledger_event_required')
        if self.state in ('unknown', 'blocked', 'closed', 'observed_proposed'):
            return self.state
        transitions = {('new', 'prepare'): 'prepared',
                       ('prepared', 'offer_intent'): 'offer_may_exist',
                       ('offer_may_exist', 'receipt'): 'plugin_reported_pending',
                       ('plugin_reported_pending', 'result_proposed'): 'plugin_reported_proposed',
                       ('plugin_reported_proposed', 'readback_proposed'): 'observed_proposed'}
        if (self.state, event) in transitions:
            self.state = transitions[self.state, event]
        elif event == 'close' and self.state in ('new', 'prepared'):
            self.state = 'closed'
        else:
            self.state = 'unknown' if self.state not in ('new', 'prepared') else 'blocked'
        return self.state


def fixture_frames() -> tuple[dict, ...]:
    """Public synthetic examples only; never select live targets or tokens."""
    ids = [f'00000000-0000-4000-8000-{index:012d}' for index in range(1, 10)]
    common = dict(zip(CONTEXT, ids[:4]))
    base = {'protocol': PROTOCOL, 'design_only': True, 'commands_enabled': False}
    expected = SOURCE_HEADER + 'return { value = 1 }\n'
    proposed = SOURCE_HEADER + 'return { value = 2 }\n'
    offer = {**base, **common, 'kind': 'offer', 'seq': 1,
        'transaction_id': ids[4], 'request_id': ids[5], 'capability_id': ids[6],
        'operation': 'scoped_cas', 'target': TARGETS[0], 'script_class': 'ModuleScript',
        'expected_source': expected, 'proposed_source': proposed,
        'expected_sha256': _source(expected), 'proposed_sha256': _source(proposed),
        'pending_ms': PENDING_MS, 'lease_ms': LEASE_MS, 'max_callbacks': MAX_CALLBACKS,
        'human_confirmation': 'WRITE ' + _source(proposed)[:12].upper()}
    offer['binding_sha256'] = binding_digest(offer)
    identity = {name: offer[name] for name in IDENTITY}
    results = []
    for kind in FRAME_FIELDS:
        frame = {**base, **common, **identity, 'seq': 1, 'kind': kind,
            'plugin_nonce': ids[3], 'claimed_universe_id': 0, 'claimed_place_id': 0,
            'claimed_user_id': 0, 'pair_challenge': ids[7], 'probe_challenge': ids[8],
            'remaining_offer_ms': 150_000, 'outcome': 'proposed_observed',
            'observed_sha256': offer['proposed_sha256'], 'reason': 'human_stop',
            'acknowledged_kind': 'receipt', **{k:v for k,v in offer.items() if k not in BASE}}
        frame['kind'] = kind
        results.append({name: frame[name] for name in FRAME_FIELDS[kind]})
    return tuple(results)


def design_report() -> dict[str, object]:
    frames = fixture_frames()
    parsed = [decode_proposal(canonical(frame).encode('ascii')) for frame in frames]
    pairing = correlate_pairing(parsed[0], parsed[1],
                                expected_challenge=frames[0]['pair_challenge'])
    receipt = correlate_proposal(parsed[4], parsed[5], expected_seq=1)
    lease = correlate_proposal(parsed[4], parsed[7], expected_seq=1,
                               probe_challenge=frames[7]['probe_challenge'])
    stale = correlate_proposal(parsed[4], parsed[7], expected_seq=1,
                               probe_challenge=frames[0]['pair_challenge'])
    timing = callback_timing(receipt_ms=1000, probe_sent_ms=1100,
        probe_received_ms=1200, now_ms=1300, remaining_offer_ms=149900, callback_attempt=1)
    expired = callback_timing(receipt_ms=1000, probe_sent_ms=1100,
        probe_received_ms=1200, now_ms=3100, remaining_offer_ms=149900, callback_attempt=1)
    ledger = OfflineUncertaintyLedger()
    trace = [ledger.observe(event) for event in ('prepare', 'offer_intent', 'fault',
                                                'readback_proposed', 'prepare')]
    if (any(check.status != 'local_guard_match' for check in (pairing, receipt, lease, timing))
            or stale.status != 'blocked' or expired.status != 'blocked' or trace[-1] != 'unknown'):
        raise ProtocolDesignError('fixed_design_check_failed')
    result = {'schema': 'robloxai-v2-live-design-report-v1', 'protocol': PROTOCOL,
        'design_checks_passed': True, 'frame_kinds_checked': [p.kind for p in parsed],
        'frame_count': len(parsed), 'fixture_binding_sha256': frames[4]['binding_sha256'],
        'pairing_and_offer_correlation_checked': True,
        'stale_probe_challenge_rejected': True,
        'fixture_frames_sha256': sha256(canonical(frames).encode('ascii')).hexdigest(),
        'uncertainty_trace': trace, 'can_deliver_commands': False,
        'permits_studio_mutation': False, 'production_writes_enabled': False,
        'independently_attested': False, 'atomic_crash_fence_proven': False,
        'studio_connected': False, 'journal_modified': False,
        'live_implementation_ready': False,
        'live_blockers': ['no_live_transport_or_plugin_in_this_stage',
                          'independent_studio_identity_not_established',
                          'atomic_external_authority_fence_not_established']}
    result['report_content_sha256'] = sha256(canonical(result).encode('ascii')).hexdigest()
    return result

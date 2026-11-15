# ============================================================================
# ROBLOXAI | DURABLE EXCHANGE REHEARSAL TESTS
# File: server/tests/test_v2_exchange_rehearsal.py
# Purpose: Verify exact binding, commit boundaries and permanent quarantine.
# Notes: Fixed public fixtures and synthetic peers only.
# ============================================================================

from concurrent.futures import ThreadPoolExecutor
from contextlib import closing
import json
from pathlib import Path
import sqlite3
import tempfile
import unittest
from unittest.mock import patch
from uuid import uuid4

from lab_checks.v2_exchange_rehearsal import (
    CONTEXT, FLAGS, IDENTITY, JOURNAL_NAME, PROTOCOL, ExchangeJournal,
    ExchangeRehearsalError, RehearsalExchange, audit_exchange,
)
from offline_checks import v2_live_protocol_design as design


def pair(exchange):
    token, challenge = exchange.local_pairing_material()
    response, session = exchange.pair(token, {'protocol': PROTOCOL, 'kind': 'hello',
        'plugin_nonce': str(uuid4()), 'pair_challenge': challenge})
    return {key: response[key] for key in CONTEXT}, session


def frame(context, kind, sequence, offer=None, **extra):
    result = {'protocol': PROTOCOL, 'kind': kind, **context, 'seq': sequence}
    if offer is not None:
        result.update({key: offer[key] for key in IDENTITY})
    return {**result, **extra}


def offer(exchange, context, session):
    response = exchange.exchange(session, 'poll', frame(context, 'poll', 1))
    return json.loads(response['proposal_json'])


class ExchangeTests(unittest.TestCase):
    def setUp(self):
        self.tmp = tempfile.TemporaryDirectory()
        self.addCleanup(self.tmp.cleanup)
        self.root = Path(self.tmp.name)
        self.now = 100.0

    def exchange(self, journal):
        return RehearsalExchange(enabled=True, journal=journal, clock=lambda: self.now)

    def test_default_constructor_has_no_effect(self):
        with self.assertRaises(ExchangeRehearsalError):
            RehearsalExchange()
        self.assertEqual(list(self.root.iterdir()), [])

    def test_full_exchange_retains_peer_claim_and_quarantine_without_source_or_secrets(self):
        with ExchangeJournal(self.root) as journal:
            exchange = self.exchange(journal)
            token, challenge = exchange.local_pairing_material()
            context, session = pair(exchange)
            proposed = offer(exchange, context, session)
            parsed = design.decode_proposal(design.canonical(proposed).encode('ascii'))
            self.assertFalse(parsed.can_deliver_commands)
            receipt = exchange.exchange(session, 'receipt', frame(context, 'receipt', 2, proposed))
            self.assertEqual(receipt['acknowledged_kind'], 'receipt')
            result = exchange.exchange(session, 'result', frame(context, 'result', 3, proposed,
                outcome='proposed_observed', observed_sha256=proposed['proposed_sha256']))
            self.assertEqual(result['acknowledged_kind'], 'result')
            exchange.exchange(session, 'disconnect', frame(context, 'disconnect', 4))
            for key, value in FLAGS.items():
                self.assertIs(result[key], value)
        audit = audit_exchange(self.root)
        self.assertEqual((audit['state'], audit['events']), ('unknown', 4))
        self.assertEqual(audit['peer_reported_outcome'], 'proposed_observed')
        self.assertTrue(audit['quarantined'])
        raw = (self.root / JOURNAL_NAME).read_bytes()
        for private in (token, challenge, session, proposed['expected_source'], proposed['proposed_source']):
            self.assertNotIn(private.encode('ascii'), raw)
        before = raw
        with self.assertRaises(ExchangeRehearsalError):
            ExchangeJournal(self.root)
        self.assertEqual((self.root / JOURNAL_NAME).read_bytes(), before)

    def test_receipt_and_result_each_commit_before_returning_ack(self):
        with ExchangeJournal(self.root) as journal:
            exchange = self.exchange(journal)
            context, session = pair(exchange)
            proposed = offer(exchange, context, session)
            receipt = exchange.exchange(session, 'receipt', frame(context, 'receipt', 2, proposed))
            payload = journal._database.execute('SELECT payload FROM events ORDER BY position DESC LIMIT 1').fetchone()[0]
            self.assertEqual(json.loads(payload)['state'], 'receipt_recorded')
            self.assertEqual(receipt['seq'], 2)
            result = exchange.exchange(session, 'result', frame(context, 'result', 3, proposed,
                outcome='baseline_observed', observed_sha256=proposed['expected_sha256']))
            payload = journal._database.execute('SELECT payload FROM events ORDER BY position DESC LIMIT 1').fetchone()[0]
            self.assertEqual(json.loads(payload)['state'], 'result_reported')
            self.assertEqual(result['seq'], 3)
            exchange.close()

    def test_offer_commit_failure_returns_no_offer_and_spends_session(self):
        with ExchangeJournal(self.root) as journal:
            exchange = self.exchange(journal)
            context, session = pair(exchange)
            with patch.object(journal, 'append', side_effect=ExchangeRehearsalError('injected_commit_failure')):
                with self.assertRaises(ExchangeRehearsalError):
                    offer(exchange, context, session)
            with self.assertRaises(ExchangeRehearsalError):
                offer(exchange, context, session)
            self.assertEqual(journal._database.execute('SELECT COUNT(*) FROM events').fetchone()[0], 0)

    def test_commit_then_return_failure_preserves_intent_for_restart_quarantine(self):
        with ExchangeJournal(self.root) as journal:
            exchange = self.exchange(journal)
            context, session = pair(exchange)
            original = journal.append
            def commit_then_fail(*args, **kwargs):
                original(*args, **kwargs)
                raise ExchangeRehearsalError('injected_post_commit_failure')
            with patch.object(journal, 'append', side_effect=commit_then_fail):
                with self.assertRaises(ExchangeRehearsalError):
                    offer(exchange, context, session)
        self.assertEqual(audit_exchange(self.root)['state'], 'offer_intent')
        with self.assertRaises(ExchangeRehearsalError):
            ExchangeJournal(self.root)

    def test_expiry_during_offer_commit_returns_no_offer_and_records_unknown(self):
        with ExchangeJournal(self.root) as journal:
            exchange = self.exchange(journal)
            context, session = pair(exchange)
            original = journal.append
            def append(*args, **kwargs):
                original(*args, **kwargs)
                self.now += 20
            with patch.object(journal, 'append', side_effect=append):
                with self.assertRaises(ExchangeRehearsalError):
                    offer(exchange, context, session)
        self.assertEqual(audit_exchange(self.root)['state'], 'unknown')

    def test_offer_is_never_returned_twice(self):
        with ExchangeJournal(self.root) as journal:
            exchange = self.exchange(journal)
            context, session = pair(exchange)
            offer(exchange, context, session)
            with self.assertRaises(ExchangeRehearsalError):
                exchange.exchange(session, 'poll', frame(context, 'poll', 2))
        self.assertEqual(audit_exchange(self.root)['state'], 'unknown')

    def test_receipt_or_result_commit_failure_produces_no_ack(self):
        for kind in ('receipt', 'result'):
            with self.subTest(kind=kind):
                folder = self.root / kind
                folder.mkdir()
                with ExchangeJournal(folder) as journal:
                    exchange = self.exchange(journal)
                    context, session = pair(exchange)
                    proposed = offer(exchange, context, session)
                    if kind == 'result':
                        exchange.exchange(session, 'receipt', frame(context, 'receipt', 2, proposed))
                    original = journal.append
                    def append(offer, state, sequence, **kwargs):
                        if state == ('receipt_recorded' if kind == 'receipt' else 'result_reported'):
                            raise ExchangeRehearsalError('injected_commit_failure')
                        original(offer, state, sequence, **kwargs)
                    request = frame(context, kind, 2 if kind == 'receipt' else 3, proposed)
                    if kind == 'result':
                        request.update(outcome='proposed_observed', observed_sha256=proposed['proposed_sha256'])
                    with patch.object(journal, 'append', side_effect=append):
                        with self.assertRaises(ExchangeRehearsalError):
                            exchange.exchange(session, kind, request)
                audit = audit_exchange(folder)
                self.assertEqual(audit['state'], 'unknown')
                self.assertIsNone(audit['peer_reported_outcome'])

    def test_result_cannot_skip_receipt(self):
        with ExchangeJournal(self.root) as journal:
            exchange = self.exchange(journal)
            context, session = pair(exchange)
            proposed = offer(exchange, context, session)
            with self.assertRaises(ExchangeRehearsalError):
                exchange.exchange(session, 'result', frame(context, 'result', 2, proposed,
                    outcome='proposed_observed', observed_sha256=proposed['proposed_sha256']))
        self.assertEqual(audit_exchange(self.root)['peer_reported_outcome'], None)

    def test_every_result_identity_and_context_field_is_bound(self):
        for name in CONTEXT + IDENTITY:
            with self.subTest(field=name):
                folder = self.root / name
                folder.mkdir()
                with ExchangeJournal(folder) as journal:
                    exchange = self.exchange(journal)
                    context, session = pair(exchange)
                    proposed = offer(exchange, context, session)
                    altered = frame(context, 'receipt', 2, proposed)
                    altered[name] = '0' * 64 if name == 'binding_sha256' else str(uuid4())
                    with self.assertRaises(ExchangeRehearsalError):
                        exchange.exchange(session, 'receipt', altered)
                self.assertEqual(audit_exchange(folder)['state'], 'unknown')

    def test_result_digest_must_match_its_outcome(self):
        for outcome, digest in (('proposed_observed', 'expected_sha256'),
                                ('baseline_observed', 'proposed_sha256'),
                                ('other_observed', 'proposed_sha256'), ('unknown', 'expected_sha256')):
            with self.subTest(outcome=outcome):
                folder = self.root / outcome
                folder.mkdir()
                with ExchangeJournal(folder) as journal:
                    exchange = self.exchange(journal)
                    context, session = pair(exchange)
                    proposed = offer(exchange, context, session)
                    exchange.exchange(session, 'receipt', frame(context, 'receipt', 2, proposed))
                    with self.assertRaises(ExchangeRehearsalError):
                        exchange.exchange(session, 'result', frame(context, 'result', 3, proposed,
                            outcome=outcome, observed_sha256=proposed[digest]))
                self.assertEqual(audit_exchange(folder)['peer_reported_outcome'], None)

    def test_sequence_replay_gap_boolean_and_float_are_rejected(self):
        for index, sequence in enumerate((1, 3, True, 2.0)):
            with self.subTest(sequence=sequence):
                folder = self.root / str(index)
                folder.mkdir()
                with ExchangeJournal(folder) as journal:
                    exchange = self.exchange(journal)
                    context, session = pair(exchange)
                    proposed = offer(exchange, context, session)
                    with self.assertRaises(ExchangeRehearsalError):
                        exchange.exchange(session, 'receipt', frame(context, 'receipt', sequence, proposed))

    def test_duplicate_concurrent_receipts_consume_one_sequence(self):
        with ExchangeJournal(self.root) as journal:
            exchange = self.exchange(journal)
            context, session = pair(exchange)
            proposed = offer(exchange, context, session)
            def receive():
                try:
                    return exchange.exchange(session, 'receipt', frame(context, 'receipt', 2, proposed))['kind']
                except ExchangeRehearsalError:
                    return 'refused'
            with ThreadPoolExecutor(max_workers=2) as executor:
                self.assertCountEqual(list(executor.map(lambda _: receive(), range(2))), ['ack', 'refused'])
        self.assertEqual(audit_exchange(self.root)['state'], 'unknown')

    def test_expired_or_reversed_clock_quarantines_existing_offer(self):
        for label, now in (('expired', 120), ('reversed', 99), ('nonfinite', float('nan'))):
            with self.subTest(clock=label):
                folder = self.root / label
                folder.mkdir()
                self.now = 100
                with ExchangeJournal(folder) as journal:
                    exchange = self.exchange(journal)
                    context, session = pair(exchange)
                    proposed = offer(exchange, context, session)
                    self.now = now
                    with self.assertRaises(ExchangeRehearsalError):
                        exchange.exchange(session, 'receipt', frame(context, 'receipt', 2, proposed))
                self.assertEqual(audit_exchange(folder)['state'], 'unknown')

    def test_pairing_is_single_use_and_has_no_protocol_fallback(self):
        for protocol in (PROTOCOL, design.PROTOCOL, 'robloxai-v2-session-prototype-1'):
            with self.subTest(protocol=protocol):
                folder = self.root / str(uuid4())
                folder.mkdir()
                with ExchangeJournal(folder) as journal:
                    exchange = self.exchange(journal)
                    token, challenge = exchange.local_pairing_material()
                    hello = {'protocol': protocol, 'kind': 'hello', 'plugin_nonce': str(uuid4()),
                             'pair_challenge': challenge}
                    if protocol == PROTOCOL:
                        exchange.pair(token, hello)
                    with self.assertRaises(ExchangeRehearsalError):
                        exchange.pair(token, hello)

    def test_active_owner_audit_and_second_owner_are_refused(self):
        with ExchangeJournal(self.root):
            with self.assertRaises(Exception):
                audit_exchange(self.root)
            with self.assertRaises(Exception):
                ExchangeJournal(self.root)
        self.assertEqual(audit_exchange(self.root)['state'], 'empty')

    def test_empty_closed_audit_does_not_modify_bytes(self):
        with ExchangeJournal(self.root):
            pass
        path = self.root / JOURNAL_NAME
        before = path.read_bytes()
        self.assertFalse(audit_exchange(self.root)['quarantined'])
        self.assertEqual(path.read_bytes(), before)

    def test_corrupt_schema_and_hot_journal_are_refused_without_changes(self):
        with ExchangeJournal(self.root):
            pass
        path = self.root / JOURNAL_NAME
        sidecar = Path(str(path) + '-journal')
        sidecar.write_bytes(b'private crash fixture')
        before = path.read_bytes()
        with self.assertRaises(ExchangeRehearsalError):
            audit_exchange(self.root)
        self.assertEqual(path.read_bytes(), before)
        with self.assertRaises(ExchangeRehearsalError):
            ExchangeJournal(self.root)
        self.assertEqual(path.read_bytes(), before)
        sidecar.unlink()
        with closing(sqlite3.connect(path)) as database:
            database.execute('PRAGMA user_version=99')
            database.commit()
        before = path.read_bytes()
        with self.assertRaises(ExchangeRehearsalError):
            audit_exchange(self.root)
        with self.assertRaises(ExchangeRehearsalError):
            ExchangeJournal(self.root)
        self.assertEqual(path.read_bytes(), before)

    def test_tampered_event_and_history_gap_are_refused_without_changes(self):
        for label in ('payload', 'gap'):
            with self.subTest(tamper=label):
                folder = self.root / label
                folder.mkdir()
                with ExchangeJournal(folder) as journal:
                    exchange = self.exchange(journal)
                    context, session = pair(exchange)
                    offer(exchange, context, session)
                    exchange.close()
                path = folder / JOURNAL_NAME
                with closing(sqlite3.connect(path)) as database:
                    if label == 'payload':
                        event = json.loads(database.execute('SELECT payload FROM events WHERE position=1').fetchone()[0])
                        event['target'] = design.TARGETS[1]
                        database.execute('UPDATE events SET payload=? WHERE position=1', (design.canonical(event),))
                    else:
                        database.execute('DELETE FROM events WHERE position=1')
                    database.commit()
                before = path.read_bytes()
                with self.assertRaises(ExchangeRehearsalError):
                    audit_exchange(folder)
                with self.assertRaises(ExchangeRehearsalError):
                    ExchangeJournal(folder)
                self.assertEqual(path.read_bytes(), before)


if __name__ == '__main__':
    unittest.main()

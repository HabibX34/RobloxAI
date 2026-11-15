# ============================================================================
# ROBLOXAI | V2 EXCHANGE FOUNDATION REHEARSAL CLI
# File: server/try_v2_exchange_rehearsal.py
# Purpose: Exercise synthetic HTTP offers and results with durable quarantine.
# Notes: Default disabled. Fixed public fixture, private off-Git journal only.
# ============================================================================

import argparse
from contextlib import closing
import http.client
import json
from pathlib import Path
from uuid import uuid4

from lab_checks.v2_exchange_rehearsal import (
    CONTEXT, FLAGS, IDENTITY, PROTOCOL, ExchangeJournal, ExchangeRehearsalError,
    RehearsalExchange, audit_exchange,
)
from lab_checks.v2_exchange_rehearsal_transport import RehearsalServer
from offline_checks import v2_live_protocol_design as design


class _Parser(argparse.ArgumentParser):
    def error(self, message):
        super().error('invalid_rehearsal_arguments')


def post(port, route, frame, secret, *, pairing=False):
    header = 'X-RobloxAI-Token' if pairing else 'X-RobloxAI-Session'
    with closing(http.client.HTTPConnection('127.0.0.1', port, timeout=3)) as connection:
        connection.request('POST', '/rehearsal/' + route, design.canonical(frame),
                           {'Content-Type': 'application/json', header: secret})
        response = connection.getresponse()
        raw = response.read(65537)
        if response.status != 200 or len(raw) > 65536:
            raise ExchangeRehearsalError('synthetic_exchange_refused')
        return json.loads(raw), response.getheader('X-RobloxAI-Session')


def rehearse(directory):
    with ExchangeJournal(directory) as journal:
        exchange = RehearsalExchange(enabled=True, journal=journal)
        with RehearsalServer(exchange) as server:
            token, challenge = exchange.local_pairing_material()
            paired, session = post(server.port, 'pair', {
                'protocol': PROTOCOL, 'kind': 'hello', 'plugin_nonce': str(uuid4()),
                'pair_challenge': challenge,
            }, token, pairing=True)
            context = {key: paired[key] for key in CONTEXT}
            frame = {'protocol': PROTOCOL, **context}
            offered, _ = post(server.port, 'poll', {**frame, 'kind': 'poll', 'seq': 1}, session)
            parsed = design.decode_proposal(offered['proposal_json'].encode('ascii'))
            offer = dict(parsed.fields)
            bound = {**frame, **{key: offer[key] for key in IDENTITY}}
            receipt, _ = post(server.port, 'receipt', {**bound, 'kind': 'receipt', 'seq': 2}, session)
            result, _ = post(server.port, 'result', {
                **bound, 'kind': 'result', 'seq': 3, 'outcome': 'proposed_observed',
                'observed_sha256': offer['proposed_sha256'],
            }, session)
            if (receipt['acknowledged_kind'], result['acknowledged_kind']) != ('receipt', 'result'):
                raise ExchangeRehearsalError('synthetic_acknowledgement_mismatch')
            post(server.port, 'disconnect', {**frame, 'kind': 'disconnect', 'seq': 4}, session)
    return {'schema': 'robloxai-v2-exchange-rehearsal-report-v1',
            'offer_returned': True, 'receipt_recorded': True, 'result_recorded': True,
            'studio_connected': False, 'audit': audit_exchange(directory), **FLAGS}


def main(argv=None):
    parser = _Parser(description='Synthetic offer/result rehearsal with durable quarantine')
    modes = parser.add_mutually_exclusive_group()
    modes.add_argument('--self-test', action='store_true')
    modes.add_argument('--audit', type=Path, metavar='JOURNAL_DIR')
    parser.add_argument('--journal-dir', type=Path)
    args = parser.parse_args(argv)
    if args.self_test != bool(args.journal_dir):
        parser.error('--self-test requires --journal-dir, and --journal-dir requires --self-test')
    try:
        if args.self_test:
            report = rehearse(args.journal_dir)
        elif args.audit:
            report = audit_exchange(args.audit)
        else:
            report = {'enabled': False, 'listeners_started': False, 'journal_modified': False, **FLAGS}
        print(json.dumps(report, sort_keys=True, indent=2))
        return 0
    except (Exception, KeyboardInterrupt):
        print('REFUSED. Preserve the rehearsal journal and use a fresh private directory for a new test.')
        return 1


if __name__ == '__main__':
    raise SystemExit(main())

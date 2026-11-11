# ============================================================================
# ROBLOXAI | SUPERVISED CONNECTION EVIDENCE CLI
# File: server/try_v2_connection_evidence.py
# Purpose: Default-disabled host capture and separate offline operator review.
# Notes: Private setup tokens appear only in the local serving console.
# ============================================================================

import argparse
import json
from pathlib import Path
import time

from app.services.v2_connection_evidence import (
    ConnectionEvidenceError, ConnectionEvidenceSession, SCENARIOS,
    audit_journals, checked_directory,
)
from app.services.v2_connection_gate_report import (
    OBSERVATIONS, aggregate, checked_host, load_json, operator_record, write_new,
)
from try_v2_connection_lab import bounded_arm_input


def emit(value):
    print(json.dumps(value, sort_keys=True, indent=2), flush=True)


def serve(args):
    journals=checked_directory(args.journal_dir)
    evidence=checked_directory(args.evidence_dir)
    if journals==evidence or journals in evidence.parents or evidence in journals.parents:
        raise ConnectionEvidenceError('separate_journal_and_evidence_directories_required')
    # New experiment directories only. Never reuse, delete or resolve history.
    if next(journals.iterdir(),None) is not None:
        raise ConnectionEvidenceError('new_empty_journal_directory_required')
    delay_pending_reply=getattr(args,'delay_pending_reply',False)
    if delay_pending_reply:
        from app.services.v2_pending_expiry import PendingExpirySession
        session=PendingExpirySession(journals,args.scenario,
                                    notify=lambda message: print(message,flush=True))
    else:
        session=ConnectionEvidenceSession(journals,args.scenario)
    with session:
        interrupted=False
        try:
            print('CONNECTION ONLY. Pair the read-only Bridge at port 8765.')
            print('PRIVATE READ TOKEN (do not share):',session.lab.bridge.pairing_token,flush=True)
            deadline=time.monotonic()+120
            while not session.lab.bridge.connected and time.monotonic()<deadline:
                time.sleep(.1)
            if not session.lab.bridge.connected:
                raise ConnectionEvidenceError('read_pair_timeout')
            print('Read peer paired. Prepare the reviewed V2 widget before arming.',flush=True)
            if not bounded_arm_input():
                raise ConnectionEvidenceError('arm_not_received')
            token,challenge=session.arm()
            print('PRIVATE V2 TOKEN (do not share):',token)
            print('V2 PAIR CHALLENGE:',challenge)
            print('20-second window at port 8769. Pair the connection-only widget now.',flush=True)
            while not session.observe():
                time.sleep(.05)
        except KeyboardInterrupt:
            interrupted=True
        except ConnectionEvidenceError:
            # Keep an explicitly incomplete receipt for a timed-out setup.
            receipt=checked_host(session.finish(interrupted=True))
            write_new(evidence/(session.id+'.host.json'),receipt)
            raise
        receipt=checked_host(session.finish(interrupted=interrupted))
        write_new(evidence/(session.id+'.host.json'),receipt)
        print('CLOSED. Source-free host receipt (operator review is separate):',flush=True)
        emit(receipt)
        if delay_pending_reply:
            print('Listeners closed. Waiting for the held reply to finish. Observe the Studio widget.',flush=True)
            diagnostic=session.complete_delay(receipt)
            write_new(evidence/(session.id+'.pending.json'),diagnostic)
            print('PENDING EXPIRY DIAGNOSTIC. Socket result requires separate Studio observations.',flush=True)
            emit(diagnostic)
    return 0


def review(args):
    host=checked_host(load_json(args.review))
    evidence=checked_directory(args.evidence_dir)
    if Path(args.review).absolute()!=evidence/(host['experiment_id']+'.host.json'):
        raise ConnectionEvidenceError('review_original_receipt_in_evidence_directory')
    target=evidence/(host['experiment_id']+'.operator.json')
    if target.exists() or target.is_symlink():
        raise ConnectionEvidenceError('operator_record_already_exists')
    print('Separate operator declarations. Choose inconclusive for anything not observed.')
    print('Do not paste credentials, script source or free-form logs.')
    observations={}
    for name,choices in OBSERVATIONS.items():
        print(name+': '+ ' | '.join(str(i)+':'+v for i,v in enumerate(choices,1)),flush=True)
        answer=input('Number: ')
        if answer not in tuple(str(i) for i in range(1,len(choices)+1)):
            raise ConnectionEvidenceError('listed_observation_number_required')
        observations[name]=choices[int(answer)-1]
    version=(input('Numeric Studio version (from About Studio): ')
             if observations['peer_kind']=='operator_declared_studio' else 'not_applicable')
    record=operator_record(host,observations,version)
    write_new(target,record)
    emit(record)
    return 0


def main(argv=None):
    parser=argparse.ArgumentParser(description='Connection-only evidence; no command delivery or gate acceptance')
    modes=parser.add_mutually_exclusive_group()
    modes.add_argument('--serve',action='store_true')
    modes.add_argument('--audit',type=Path,metavar='JOURNAL_DIR')
    modes.add_argument('--review',type=Path,metavar='HOST_RECEIPT')
    modes.add_argument('--report',type=Path,metavar='EVIDENCE_DIR')
    parser.add_argument('--journal-dir',type=Path)
    parser.add_argument('--evidence-dir',type=Path)
    parser.add_argument('--scenario',choices=SCENARIOS)
    parser.add_argument('--delay-pending-reply',action='store_true',
                        help='hold the second authenticated IDLE reply across expiry in the pending_expiry lab')
    args=parser.parse_args(argv)
    if args.delay_pending_reply and (not args.serve or args.scenario!='pending_expiry'):
        parser.error('--delay-pending-reply requires --serve --scenario pending_expiry')
    if args.serve:
        if not all((args.journal_dir,args.evidence_dir,args.scenario)):
            parser.error('--serve requires --journal-dir, --evidence-dir and --scenario')
    elif args.review:
        if not args.evidence_dir or args.journal_dir or args.scenario:
            parser.error('--review requires only --evidence-dir')
    elif args.evidence_dir or args.journal_dir or args.scenario:
        parser.error('setup flags require --serve or --review')
    try:
        if args.serve:return serve(args)
        if args.review:return review(args)
        if args.audit:emit(audit_journals(args.audit));return 0
        if args.report:emit(aggregate(args.report));return 0
        print('ROBLOXAI CONNECTION EVIDENCE: DISABLED. No listeners, files or Studio connection.')
        return 0
    except KeyboardInterrupt:
        print('STOPPED. Existing evidence and unresolved journals retained.');return 1
    except Exception:
        # No tracebacks or exception payloads: they can include private peer data.
        print('REFUSED. Check reviewed sources, private directories and closed-journal evidence locally.');return 1


if __name__=='__main__':raise SystemExit(main())

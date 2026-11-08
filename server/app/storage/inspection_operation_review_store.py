# ============================================================================
# ROBLOXAI | DURABLE REPORT-REVIEW PROVENANCE
# File: server/app/storage/inspection_operation_review_store.py
# Purpose: Persist pending/current report decisions without restoring grants.
# ============================================================================

from datetime import datetime
from hashlib import sha256
import json

from app.services.approval_service import ApprovalRequest, ApprovalDecision
from app.services.dependency_scheduler import is_digest


def _json(value):
    return json.dumps(value, sort_keys=True, separators=(',', ':'), ensure_ascii=True, allow_nan=False)


def _digest(value):
    return sha256(_json(value).encode('ascii')).hexdigest()


def _error(message):
    from app.storage.inspection_checkpoint_store import InspectionCheckpointError
    return InspectionCheckpointError(message)


class InspectionOperationReviewStoreMixin:
    @staticmethod
    def _upgrade_operation_reviews(db):
        db.execute('''CREATE TABLE inspection_operation_reviews (
            run_id TEXT NOT NULL REFERENCES inspection_runs(run_id), step_id TEXT NOT NULL,
            request_json TEXT NOT NULL, request_sha256 TEXT NOT NULL,
            decision_json TEXT, decision_sha256 TEXT,
            PRIMARY KEY(run_id, step_id)
        )''')
        db.execute('PRAGMA user_version = 13')

    @staticmethod
    def _downgrade_operation_reviews(db):
        if db.execute('SELECT 1 FROM inspection_operation_reviews LIMIT 1').fetchone():
            raise _error('Downgrade would discard report-review history.')
        db.execute('DROP TABLE inspection_operation_reviews')
        db.execute('PRAGMA user_version = 12')

    def _operation_reviews(self, db, run_id):
        if db.execute('PRAGMA user_version').fetchone()[0] < 13:
            return []
        result = []
        for row in db.execute('SELECT * FROM inspection_operation_reviews WHERE run_id = ? ORDER BY step_id', (run_id,)):
            try:
                request = json.loads(row['request_json'])
                keys = {'request_id', 'proposal_id', 'step_id', 'fingerprint', 'created_at', 'expires_at',
                        'subject_sha256', 'policy_fingerprint', 'supersedes_request_id'}
                run = db.execute('SELECT proposal_id, plan_fingerprint FROM inspection_runs WHERE run_id = ?', (run_id,)).fetchone()
                created, expires = datetime.fromisoformat(request['created_at']), datetime.fromisoformat(request['expires_at'])
                if (set(request) != keys or _digest(request) != row['request_sha256']
                        or request['proposal_id'] != run['proposal_id'] or request['fingerprint'] != run['plan_fingerprint']
                        or request['step_id'] != row['step_id'] or not is_digest(request['subject_sha256'])
                        or not is_digest(request['policy_fingerprint'])
                        or created.utcoffset() is None or expires.utcoffset() is None or created >= expires):
                    raise ValueError('Invalid report-review request')
                decision = json.loads(row['decision_json']) if row['decision_json'] is not None else None
                manifest = None
                if decision is not None:
                    decided = datetime.fromisoformat(decision['decided_at'])
                    if (set(decision) != {'request_id', 'proposal_id', 'step_id', 'status', 'fingerprint', 'decided_at'}
                            or _digest(decision) != row['decision_sha256']
                            or any(decision[key] != request[key] for key in ('request_id', 'proposal_id', 'step_id', 'fingerprint'))
                            or decision['status'] not in {'approved', 'rejected'}
                            or decided.utcoffset() is None or not created <= decided < expires):
                        raise ValueError('Invalid report-review decision')
                    if decision['status'] == 'approved':
                        manifest = _digest([row['request_sha256'], row['decision_sha256']])
                elif row['decision_sha256'] is not None:
                    raise ValueError('Missing report-review decision')
                result.append({'request': request, 'decision': decision, 'manifest_fingerprint': manifest,
                               'status': decision['status'] if decision else 'pending',
                               'can_authorize_execution': False, 'requires_fresh_review_on_resume': True})
            except (ValueError, TypeError, KeyError, AttributeError) as exc:
                raise _error('Saved report-review provenance is damaged.') from exc
        return result

    def _review_evidence(self, db, run_id):
        return {row['request']['step_id']: {
            'manifest_fingerprint': row['manifest_fingerprint'], 'recorded_at': row['decision']['decided_at'],
            'evidence_kind': 'review',
        } for row in self._operation_reviews(db, run_id) if row['manifest_fingerprint'] is not None}

    def record_operation_review_request(self, run_id, request, subject_sha256, policy_fingerprint):
        if (not isinstance(request, ApprovalRequest) or not is_digest(subject_sha256)
                or not is_digest(policy_fingerprint)):
            raise _error('A typed current report-review request is required.')
        with self._transaction(write=True, minimum_schema=13, existing_only=True) as db:
            self._require_schedule_live(db, run_id)
            schedule = self._schedule_read(db, run_id)
            step = next((s for s in schedule['steps'] if s['id'] == request.step_id), None)
            run = db.execute('SELECT * FROM inspection_runs WHERE run_id = ?', (run_id,)).fetchone()
            if (step is None or step['kind'] != 'review' or step['state'] != 'running'
                    or request.proposal_id != run['proposal_id'] or request.fingerprint != run['plan_fingerprint']):
                raise _error('Review request does not match a current started review step.')
            previous = None
            source = db.execute('SELECT refreshed_from_run_id FROM inspection_discovery_checkpoints WHERE run_id = ?', (run_id,)).fetchone()
            source_run = source[0] if source is not None else None
            if source_run is None:
                prior = db.execute('''SELECT previous.run_id FROM inspection_job_attempts current
                    JOIN inspection_job_attempts previous ON previous.job_id = current.job_id
                      AND previous.ordinal = current.ordinal - 1 WHERE current.run_id = ?''', (run_id,)).fetchone()
                source_run = prior[0] if prior is not None else None
            if source_run is not None:
                old = self._operation_reviews(db, source_run)
                if old:
                    previous = old[-1]['request']['request_id']
            payload = {'request_id': request.request_id, 'proposal_id': request.proposal_id,
                       'step_id': request.step_id, 'fingerprint': request.fingerprint,
                       'created_at': request.created_at.isoformat(), 'expires_at': request.expires_at.isoformat(),
                       'subject_sha256': subject_sha256, 'policy_fingerprint': policy_fingerprint,
                       'supersedes_request_id': previous}
            db.execute('INSERT INTO inspection_operation_reviews VALUES (?, ?, ?, ?, NULL, NULL)',
                       (run_id, request.step_id, _json(payload), _digest(payload)))
            # Validate the exact persisted shape in this same transaction;
            # malformed typed records cannot leave unreadable pending history.
            self._operation_reviews(db, run_id)

    def save_operation_review_decision(self, run_id, decision):
        if not isinstance(decision, ApprovalDecision):
            raise _error('A typed human review decision is required.')
        with self._transaction(write=True, minimum_schema=13, existing_only=True) as db:
            self._require_schedule_live(db, run_id)
            schedule = self._schedule_read(db, run_id)
            row = next((r for r in self._operation_reviews(db, run_id)
                        if r['request']['request_id'] == decision.request_id), None)
            if row is None or row['decision'] is not None:
                raise _error('Report review is unavailable or already decided.')
            request = row['request']
            if (any(getattr(decision, key) != request[key] for key in ('request_id', 'proposal_id', 'step_id', 'fingerprint'))
                    or decision.status not in {'approved', 'rejected'}
                    or decision.decided_at.utcoffset() is None
                    or not datetime.fromisoformat(request['created_at']) <= decision.decided_at < datetime.fromisoformat(request['expires_at'])):
                raise _error('Report decision does not match the reviewed request.')
            payload = {'request_id': decision.request_id, 'proposal_id': decision.proposal_id,
                       'step_id': decision.step_id, 'status': decision.status,
                       'fingerprint': decision.fingerprint, 'decided_at': decision.decided_at.isoformat()}
            db.execute('UPDATE inspection_operation_reviews SET decision_json = ?, decision_sha256 = ? WHERE run_id = ? AND step_id = ?',
                       (_json(payload), _digest(payload), run_id, decision.step_id))
            current = next(r for r in self._operation_reviews(db, run_id) if r['request']['request_id'] == decision.request_id)
            manifest = current['manifest_fingerprint']
            if decision.status == 'approved':
                self._schedule_append(db, run_id, schedule, decision.step_id, 'verified', manifest=manifest,
                                      recorded_at=decision.decided_at.isoformat())
            return manifest

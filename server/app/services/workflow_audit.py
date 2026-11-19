# ============================================================================
# ROBLOXAI | SOURCE-FREE WORKFLOW AUDIT EXPORT
# File: server/app/services/workflow_audit.py
# Purpose: Connect plan, policy, reviews, exact versions and actual receipts.
# Security: Explicit allowlist; no source/prompts/answers/credentials or grants.
# ============================================================================
from dataclasses import dataclass
import re

from app.services.source_redaction import redact_reference
from app.storage.workflow_job_store import WorkflowJobStore, digest


@dataclass(frozen=True)
class AuditExportPolicy:
    include_project_names: bool = False
    redact_literals: tuple[str, ...] = ()

    def __post_init__(self):
        if (type(self.include_project_names) is not bool or type(self.redact_literals) is not tuple
                or len(self.redact_literals) > 32 or any(type(v) is not str or not 1 <= len(v) <= 200 for v in self.redact_literals)):
            raise ValueError('Bounded operator audit redaction policy required')

    def text(self, value):
        result = redact_reference(value).text
        for secret in self.redact_literals:
            result = result.replace(secret, '[REDACTED]')
        return result


DETAILS = frozenset({'step_id', 'outcome', 'reason', 'repair', 'new_write_intent', 'call_id',
    'expected_sha256', 'proposed_sha256', 'observed_sha256', 'source_sha256', 'baseline_sha256',
    'module_sha256', 'suite_sha256', 'native_result_sha256', 'final_source_sha256', 'input_sha256',
    'provider_sha256', 'preview_id', 'transaction_id', 'backup_id', 'response_ref', 'source_ref',
    'request_id', 'context_sha256', 'predecessor', 'decision', 'answers_sha256', 'write_replayed',
    'original_command_verified', 'cleanup_confirmed', 'reservations_refunded'})


def export_job(store, job_id, *, policy=AuditExportPolicy()):
    if type(store) is not WorkflowJobStore or type(policy) is not AuditExportPolicy:
        raise TypeError('Trusted workflow store and operator export policy required')
    history = store.get(job_id)  # Validates immutable definition and receipt chains.
    definition = history['definition']
    events = []
    for event in history['events']:
        details = {}
        for key in DETAILS:
            value = event['payload'].get(key)
            if type(value) in (bool, int, float) or value is None and key in event['payload']:
                details[key] = value
            elif type(value) is str and re.fullmatch('[A-Za-z0-9_-]{1,120}', value):
                details[key] = policy.text(value)
        cases = event['payload'].get('cases')
        if type(cases) is list:
            details['cases'] = [{'ordinal':i+1, 'identity_sha256':digest(c.get('id')),
                'status': c['status'] if c.get('status') in ('passed','failed') else 'unknown',
                'assertions': c['assertions'] if type(c.get('assertions')) is int else 0}
                for i, c in enumerate(cases)]
        events.append({'sequence':event['sequence'], 'attempt_id':event['attempt_id'], 'kind':event['kind'],
            'origin':'model_proposal' if event['kind'] in ('draft_intent','drafted') else 'trusted_controller',
            'receipt_sha256':event['sha256'], 'previous_sha256':event['previous_sha256'], 'details':details})
    plan = definition.get('plan', {})
    result = {'schema':'robloxai-redacted-workflow-audit-v1', 'job_id':job_id,
        'intent_fingerprint':history['intent_fingerprint'], 'project_identity_sha256':digest(definition.get('project')),
        'target_identity_sha256':digest(definition.get('target')), 'policy_sha256':definition.get('policy_sha256'),
        'suite_sha256':definition.get('suite_sha256'), 'provider_sha256':definition.get('provider_sha256'),
        'controller_version':definition.get('controller_version'),
        'controller_source_sha256':definition.get('controller_source_sha256'),
        'plan':[{'id':s['id'],'kind':s['kind'],'depends_on':s['depends_on']} for s in plan.get('steps',[])],
        'attempts':[{k:r[k] for k in ('attempt_id','ordinal','status','started_at','finished_at','reason')}
                    for r in history['attempts']],
        'decisions':[{k:r[k] for k in ('request_id','attempt_id','subject','context_sha256','decision','predecessor')}
                     for r in history['decisions']],
        'events':events, 'runtime':history['runtime'], 'stop_requested':history['cancelled'],
        'text_policy':'omit_source_prompts_answers_and_free_text', 'names_included':policy.include_project_names,
        'cost_accounting':'reserved_output_tokens_and_input_characters_not_billed_cost',
        'evidence_trust':'local_controller_journals_under_choice_A', 'can_authorize_execution':False}
    if policy.include_project_names:
        result['project'] = policy.text(definition.get('project',''))
        result['target'] = [policy.text(v) for v in definition.get('target',[])]
    def scrub(value):
        if type(value) is str: return policy.text(value)
        if type(value) is list: return [scrub(v) for v in value]
        if type(value) is dict: return {k:scrub(v) for k,v in value.items()}
        return value
    # Literal rules apply even to IDs/hash strings when explicitly requested.
    # Local chain validation happened before projection/redaction; this export
    # is diagnostic evidence and is never imported as an execution grant.
    return scrub(result)

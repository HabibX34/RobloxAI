# ============================================================================
# ROBLOXAI | CONNECTION GATE RECEIPT REVIEW
# File: server/app/services/v2_connection_gate_report.py
# Purpose: Keep host facts, operator declarations and manual acceptance separate.
# Notes: Even complete coverage never automatically accepts a native/writer gate.
# ============================================================================

from datetime import datetime
import json
import os
from pathlib import Path
import re
import stat

from app.services.v2_connection_evidence import (
    ConnectionEvidenceError, SAFETY_FLAGS, SCENARIOS, SOURCE_PINS,
    canonical, checked_directory, checked_uuid, digest,
)

LIMIT = 65536
OBSERVATIONS = {
    'peer_kind': ('operator_declared_studio', 'synthetic', 'inconclusive'),
    'peer_source': ('reviewed_lab_copy', 'different_or_unknown', 'inconclusive'),
    'ui': ('paired_then_idle', 'never_paired', 'inconclusive'),
    'fault': ('observed', 'not_exercised', 'inconclusive'),
    'http_permissions': ('expected', 'not_prompted', 'unexpected', 'inconclusive'),
    'disabled_peer': ('disabled_no_http_observed', 'not_checked', 'inconclusive'),
    'pending_request': ('observed', 'not_observed', 'inconclusive'),
    'late_reply': ('no_revival_observed', 'not_exercised', 'inconclusive'),
}


def exact(value, keys):
    if type(value) is not dict or set(value) != set(keys):
        raise ConnectionEvidenceError('invalid_evidence_shape')


def integer(value, low, high):
    if type(value) is not int or not low <= value <= high:
        raise ConnectionEvidenceError('invalid_evidence_integer')


def booleans(value, keys):
    if any(type(value[key]) is not bool for key in keys):
        raise ConnectionEvidenceError('invalid_evidence_boolean')


def safety(value):
    if any(value.get(key) is not False for key in SAFETY_FLAGS):
        raise ConnectionEvidenceError('evidence_cannot_enable_authority')


def timestamp(value):
    try:
        if type(value) is not str or len(value) > 40:
            raise ValueError()
        parsed = datetime.fromisoformat(value)
        if parsed.utcoffset() is None:
            raise ValueError()
    except (ValueError, TypeError):
        raise ConnectionEvidenceError('invalid_evidence_timestamp') from None


def checked_host(value):
    boolean_keys = ('armed','read_pair_observed','v2_pair_observed','read_connection_lost',
                    'window_expired_observed','host_closed_observed')
    exact(value, {'schema','experiment_id','scenario','created_at','peer_window_seconds','elapsed_window_ms',
                  'max_idle_sequence','end_reason','summary','audit','restart','sources',*boolean_keys,*SAFETY_FLAGS})
    if value['schema'] != 'robloxai-step18-connection-host-v1' or value['scenario'] not in SCENARIOS:
        raise ConnectionEvidenceError('invalid_host_schema_or_scenario')
    checked_uuid(value['experiment_id']); timestamp(value['created_at']); booleans(value, boolean_keys); safety(value)
    integer(value['peer_window_seconds'],1,20); integer(value['elapsed_window_ms'],0,300000)
    integer(value['max_idle_sequence'],0,1000000)
    if value['end_reason'] not in ('setup_incomplete','operator_interrupted','window_expired','read_binding_lost','peer_or_protocol_closed','host_observation_incomplete'):
        raise ConnectionEvidenceError('invalid_host_stop_reason')
    exact(value['summary'], {'unresolved','state','last_sequence'})
    integer(value['summary']['unresolved'],0,1);integer(value['summary']['last_sequence'],0,1000000)
    if value['summary']['state'] not in ('empty','pending','correlated','unknown'):
        raise ConnectionEvidenceError('invalid_host_summary')
    audit=value['audit'];exact(audit, {'prototype','correlation','journal_modified','listener_started'})
    if audit['journal_modified'] is not False or audit['listener_started'] is not False:
        raise ConnectionEvidenceError('audit_must_be_read_only')
    for label in ('prototype','correlation'):
        row=audit[label];exact(row, {'rows','state','last_sequence'})
        integer(row['rows'],0,1);integer(row['last_sequence'],0,1000000)
        if row['state'] not in ('empty','pending','correlated','unknown'):
            raise ConnectionEvidenceError('invalid_journal_summary')
        if (row['rows']==0) != (row['state']=='empty'):
            raise ConnectionEvidenceError('inconsistent_journal_summary')
    if (audit['prototype']['state']=='correlated' or audit['prototype']['last_sequence']!=0
            or value['summary'] != {'unresolved':audit['correlation']['rows'],
                                   'state':audit['correlation']['state'], 'last_sequence':audit['correlation']['last_sequence']}
            or value['max_idle_sequence']!=value['summary']['last_sequence']):
        raise ConnectionEvidenceError('host_audit_mismatch')
    exact(value['restart'], {'attempted','refused_before_listener'});booleans(value['restart'],value['restart'])
    if value['restart']['refused_before_listener'] and not value['restart']['attempted']:
        raise ConnectionEvidenceError('unattempted_restart_claim')
    if value['sources'] != SOURCE_PINS:
        raise ConnectionEvidenceError('unreviewed_evidence_sources')
    if (value['max_idle_sequence'] > 0 and (not value['armed'] or not value['read_pair_observed'] or not value['v2_pair_observed'])
            or value['window_expired_observed'] and not value['armed']
            or value['end_reason']=='window_expired' and not value['window_expired_observed']):
        raise ConnectionEvidenceError('inconsistent_host_observations')
    return value


def operator_record(host, observations, studio_version):
    checked_host(host); exact(observations, OBSERVATIONS)
    for key, choices in OBSERVATIONS.items():
        if type(observations[key]) is not str or observations[key] not in choices:
            raise ConnectionEvidenceError('invalid_operator_enum')
    if observations['peer_kind']=='operator_declared_studio':
        if type(studio_version) is not str or re.fullmatch(r'\d{1,4}(?:\.\d{1,8}){1,4}',studio_version) is None:
            raise ConnectionEvidenceError('numeric_studio_version_required')
    elif studio_version != 'not_applicable':
        raise ConnectionEvidenceError('non_native_version_must_be_not_applicable')
    return {'schema':'robloxai-step18-connection-operator-v1','experiment_id':host['experiment_id'],
            'host_receipt_sha256':digest(host),'studio_version':studio_version,'observations':observations,
            'provenance':'operator_cli_declaration','can_authorize_execution':False,
            'independently_attested':False,'native_gate_accepted':False}


def checked_operator(host, value):
    exact(value, {'schema','experiment_id','host_receipt_sha256','studio_version','observations','provenance',
                  'can_authorize_execution','independently_attested','native_gate_accepted'})
    if any(value[key] is not False for key in ('can_authorize_execution','independently_attested','native_gate_accepted')):
        raise ConnectionEvidenceError('operator_record_cannot_enable_authority')
    rebuilt=operator_record(host,value['observations'],value['studio_version'])
    if value != rebuilt:
        raise ConnectionEvidenceError('operator_record_binding_mismatch')
    return value


def load_json(path):
    path=Path(path).absolute();checked_directory(path.parent)
    if (path.is_symlink() or not path.is_file() or not stat.S_ISREG(path.stat().st_mode)
            or path.stat().st_nlink!=1 or path.stat().st_size>LIMIT):
        raise ConnectionEvidenceError('regular_bounded_evidence_file_required')
    def pairs(items):
        result={}
        for key,value in items:
            if key in result:
                raise ConnectionEvidenceError('duplicate_evidence_key')
            result[key]=value
        return result
    def constant(_):
        raise ConnectionEvidenceError('nonfinite_evidence_json')
    try:
        value=json.loads(path.read_text(encoding='utf-8'),object_pairs_hook=pairs,parse_constant=constant)
        pending=[(value,0)]
        while pending:
            item,depth=pending.pop()
            if depth>24:
                raise ConnectionEvidenceError('evidence_nesting_limit')
            if type(item) is dict:pending.extend((v,depth+1) for v in item.values())
            elif type(item) is list:pending.extend((v,depth+1) for v in item)
        return value
    except (ValueError,UnicodeError,RecursionError):
        raise ConnectionEvidenceError('invalid_evidence_json') from None


def write_new(path, value):
    """Exclusive private metadata file; a partial crash file is never accepted.

    No overwrite or deletion recovery path exists. The JSON parser/report will
    refuse an incomplete file and original journals remain untouched.
    """
    path=Path(path).absolute();checked_directory(path.parent)
    if path.suffix!='.json' or path.is_symlink():
        raise ConnectionEvidenceError('new_json_evidence_file_required')
    raw=(canonical(value)+'\n').encode('ascii')
    if len(raw)>LIMIT:
        raise ConnectionEvidenceError('evidence_file_too_large')
    with os.fdopen(os.open(path,os.O_CREAT|os.O_EXCL|os.O_WRONLY,0o600),'wb') as stream:
        stream.write(raw);stream.flush();os.fsync(stream.fileno())


def aggregate(directory):
    """Coverage for MANUAL review; operator labels never become host proof."""
    root=checked_directory(directory); entries=[]
    for index,path in enumerate(root.iterdir()):
        if index>=128:
            raise ConnectionEvidenceError('evidence_inventory_limit')
        if path.name.endswith('.host.json'):
            identity=path.name[:-10];checked_uuid(identity)
            host=checked_host(load_json(path))
            if host['experiment_id']!=identity:
                raise ConnectionEvidenceError('host_filename_binding_mismatch')
            operator_path=root/(identity+'.operator.json')
            operator=checked_operator(host,load_json(operator_path)) if operator_path.exists() or operator_path.is_symlink() else None
            reasons=[]
            if (host['peer_window_seconds']!=20 or host['end_reason'] in ('operator_interrupted','host_observation_incomplete')
                    or not host['armed'] or not host['read_pair_observed'] or not host['v2_pair_observed']
                    or host['max_idle_sequence']<1 or not host['host_closed_observed']
                    or host['summary']['state']!='unknown' or host['summary']['unresolved']!=1
                    or not host['restart']['refused_before_listener']):
                reasons.append('host_connection_or_quarantine_evidence_incomplete')
            if operator is None:
                reasons.append('operator_observations_missing')
            else:
                obs=operator['observations']
                if obs['peer_kind']!='operator_declared_studio':reasons.append('native_peer_not_declared')
                if obs['peer_source']!='reviewed_lab_copy':reasons.append('reviewed_peer_not_declared')
                if obs['ui']!='paired_then_idle':reasons.append('native_ui_observation_incomplete')
                if obs['fault']!='observed':reasons.append('scenario_not_observed')
                if obs['http_permissions'] not in ('expected','not_prompted'):reasons.append('permission_observation_incomplete')
                if host['scenario'] in ('peer_unload','pending_expiry') and obs['late_reply']!='no_revival_observed':
                    reasons.append('no_revival_observation_missing')
                if host['scenario']=='pending_expiry' and obs['pending_request']!='observed':
                    reasons.append('pending_request_not_observed')
            scenario=host['scenario']
            if scenario in ('idle_timeout','pending_expiry') and not host['window_expired_observed']:
                reasons.append('window_expiry_not_observed')
            if scenario=='read_disconnect' and not host['read_connection_lost']:
                reasons.append('read_disconnect_not_host_observed')
            if scenario=='v2_disconnect' and (host['end_reason']!='peer_or_protocol_closed' or host['window_expired_observed']):
                reasons.append('early_peer_close_not_host_observed')
            entries.append({'experiment_id':identity,'scenario':scenario,'host_receipt_sha256':digest(host),
                'host_idle_sequence':host['max_idle_sequence'],'operator_record_present':operator is not None,
                'eligible_for_manual_review':not reasons,'incomplete_reasons':reasons})
    if len(entries)>16:
        raise ConnectionEvidenceError('experiment_count_limit')
    ids={e['experiment_id'] for e in entries}
    for path in root.iterdir():
        if path.name.endswith('.operator.json') and path.name[:-14] not in ids:
            raise ConnectionEvidenceError('orphan_operator_record')
    eligible={e['scenario'] for e in entries if e['eligible_for_manual_review']}
    disabled=False
    for entry in entries:
        if entry['eligible_for_manual_review']:
            op=load_json(root/(entry['experiment_id']+'.operator.json'))
            disabled=disabled or op['observations']['disabled_peer']=='disabled_no_http_observed'
    missing=[s for s in SCENARIOS if s not in eligible]
    complete=bool(entries) and not missing and disabled
    return {'schema':'robloxai-step18-connection-gate-report-v1','experiments':sorted(entries,key=lambda e:e['experiment_id']),
            'missing_scenarios':missing,'disabled_peer_observation_present':disabled,
            'coverage_complete_for_manual_review':complete,
            'status':'ready_for_manual_gate_review' if complete else 'incomplete',
            'operator_observations_are_declarations':True,
            'receipt_hashes_are_integrity_checks_not_attestation':True,
            **{key:False for key in SAFETY_FLAGS}}

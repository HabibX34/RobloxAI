# ============================================================================
# ROBLOXAI | CONNECTION EVIDENCE VALIDATION TESTS
# File: server/tests/test_v2_connection_evidence.py
# Purpose: Reject unsafe, malformed or misbound source-free evidence.
# Notes: Constructed fixtures are symbolic metadata, never native observations.
# ============================================================================

from copy import deepcopy
from datetime import datetime, timezone
import json
import os
from pathlib import Path
import tempfile
import unittest
from unittest.mock import patch
from uuid import uuid4

from app.services.v2_connection_evidence import (
    ConnectionEvidenceError, SCENARIOS, SAFETY_FLAGS, SOURCE_PINS,
    audit_journals, checked_directory, checked_sources, probe_restart,
)
from app.services.v2_connection_gate_report import (
    OBSERVATIONS, aggregate, checked_host, checked_operator, digest, load_json,
    operator_record, write_new,
)


def symbolic_host(scenario='idle_timeout'):
    """A clearly test-only constructed receipt; no host run is claimed."""
    return {'schema':'robloxai-step18-connection-host-v1','experiment_id':str(uuid4()),
        'scenario':scenario,'created_at':datetime.now(timezone.utc).isoformat(),
        'peer_window_seconds':20,'elapsed_window_ms':20001 if scenario in ('idle_timeout','pending_expiry') else 1000,
        'armed':True,'read_pair_observed':True,'v2_pair_observed':True,
        'read_connection_lost':scenario=='read_disconnect',
        'window_expired_observed':scenario in ('idle_timeout','pending_expiry'),
        'host_closed_observed':True,'max_idle_sequence':2,
        'end_reason':'window_expired' if scenario in ('idle_timeout','pending_expiry') else
                     'read_binding_lost' if scenario=='read_disconnect' else 'peer_or_protocol_closed',
        'summary':{'unresolved':1,'state':'unknown','last_sequence':2},
        'audit':{'prototype':{'rows':0,'state':'empty','last_sequence':0},
                 'correlation':{'rows':1,'state':'unknown','last_sequence':2},
                 'journal_modified':False,'listener_started':False},
        'restart':{'attempted':True,'refused_before_listener':True},'sources':dict(SOURCE_PINS),
        **{key:False for key in SAFETY_FLAGS}}


def declarations(kind='synthetic'):
    return {'peer_kind':kind,'peer_source':'reviewed_lab_copy','ui':'paired_then_idle',
            'fault':'observed','http_permissions':'expected','disabled_peer':'disabled_no_http_observed',
            'pending_request':'observed','late_reply':'no_revival_observed'}


class EvidenceValidationTests(unittest.TestCase):
    def setUp(self):
        self.tmp=tempfile.TemporaryDirectory();self.addCleanup(self.tmp.cleanup)
        self.root=Path(self.tmp.name)

    def save(self,host,operator=True,kind='synthetic'):
        write_new(self.root/(host['experiment_id']+'.host.json'),host)
        if operator:
            op=operator_record(host,declarations(kind),'0.700.1' if kind=='operator_declared_studio' else 'not_applicable')
            write_new(self.root/(host['experiment_id']+'.operator.json'),op)

    def test_reviewed_sources_match_without_editing_dependencies(self):
        self.assertEqual(checked_sources(),SOURCE_PINS)
        with patch('app.services.v2_connection_evidence.SOURCE_PINS',{'server/missing.py':'0'*64}):
            with self.assertRaises(ConnectionEvidenceError):checked_sources()

    def test_exact_receipt_shape_rejects_private_payload_and_authority(self):
        for key in (*SAFETY_FLAGS,'private_script_source'):
            with self.subTest(key=key):
                host=symbolic_host();host[key]=True if key in SAFETY_FLAGS else 'PRIVATE'
                with self.assertRaises(ConnectionEvidenceError):checked_host(host)

    def test_receipt_bounds_types_and_cross_field_mismatches(self):
        mutations=(('peer_window_seconds',True),('elapsed_window_ms',-1),('max_idle_sequence',3),
                   ('sources',{}),('created_at','2026-11-08'),('experiment_id','private'),('armed',False))
        for key,value in mutations:
            with self.subTest(key=key):
                host=symbolic_host();host[key]=value
                with self.assertRaises(ConnectionEvidenceError):checked_host(host)

    def test_operator_binding_and_enums_cannot_be_tampered(self):
        host=symbolic_host();op=operator_record(host,declarations(),'not_applicable')
        for key,value in (('host_receipt_sha256','f'*64),('experiment_id',str(uuid4())),
                          ('can_authorize_execution',True),('can_authorize_execution',0),('provenance','native_attestation')):
            with self.subTest(key=key):
                changed=deepcopy(op);changed[key]=value
                with self.assertRaises(ConnectionEvidenceError):checked_operator(host,changed)
        obs=declarations();obs['fault']='PRIVATE SOURCE'
        with self.assertRaises(ConnectionEvidenceError):operator_record(host,obs,'not_applicable')
        with self.assertRaises(ConnectionEvidenceError):operator_record(host,declarations('operator_declared_studio'),'private text')

    def test_json_rejects_duplicate_keys_nonfinite_deep_and_oversize(self):
        target=self.root/'input.json'
        for raw in ('{"x":1,"x":2}','{"x":NaN}','['*2000+']'*2000,'x'*65537):
            with self.subTest(length=len(raw)):
                target.write_text(raw)
                with self.assertRaises(ConnectionEvidenceError):load_json(target)

    def test_exclusive_write_retains_original(self):
        target=self.root/'receipt.json';write_new(target,{'ok':True});before=target.read_bytes()
        with self.assertRaises(FileExistsError):write_new(target,{'ok':False})
        self.assertEqual(before,target.read_bytes())
        self.assertEqual(load_json(target),{'ok':True})

    def test_linked_files_and_git_directories_are_refused(self):
        target=self.root/'original.json';write_new(target,{'ok':True})
        linked=self.root/'linked.json'
        try:os.link(target,linked)
        except (OSError,NotImplementedError):self.skipTest('hard links unavailable')
        with self.assertRaises(ConnectionEvidenceError):load_json(linked)
        git=self.root/'repo';git.mkdir();(git/'.git').mkdir()
        with self.assertRaises(ConnectionEvidenceError):checked_directory(git)
        symlink=self.root/'symlink.json'
        try:symlink.symlink_to(target)
        except (OSError,NotImplementedError):return
        with self.assertRaises(ConnectionEvidenceError):load_json(symlink)

    def test_empty_and_missing_audits_never_initialize_journals(self):
        before=list(self.root.iterdir())
        with self.assertRaises(ConnectionEvidenceError):audit_journals(self.root)
        self.assertEqual(list(self.root.iterdir()),before)
        report=aggregate(self.root)
        self.assertEqual(report['missing_scenarios'],list(SCENARIOS))
        self.assertFalse(report['coverage_complete_for_manual_review'])

    def test_synthetic_or_missing_operator_never_fills_native_coverage(self):
        for scenario in SCENARIOS:self.save(symbolic_host(scenario))
        report=aggregate(self.root)
        self.assertEqual(report['missing_scenarios'],list(SCENARIOS))
        self.assertTrue(all('native_peer_not_declared' in row['incomplete_reasons'] for row in report['experiments']))

    def test_full_declarations_remain_manual_review_without_acceptance(self):
        for scenario in SCENARIOS:self.save(symbolic_host(scenario),kind='operator_declared_studio')
        report=aggregate(self.root)
        self.assertEqual(report['status'],'ready_for_manual_gate_review')
        self.assertTrue(report['coverage_complete_for_manual_review'])
        self.assertTrue(report['operator_observations_are_declarations'])
        self.assertTrue(all(report[key] is False for key in SAFETY_FLAGS))

    def test_missing_native_observations_and_host_facts_stay_incomplete(self):
        host=symbolic_host('pending_expiry');host['window_expired_observed']=False
        host['end_reason']='operator_interrupted'
        write_new(self.root/(host['experiment_id']+'.host.json'),host)
        obs=declarations('operator_declared_studio');obs['pending_request']='not_observed';obs['late_reply']='not_exercised'
        write_new(self.root/(host['experiment_id']+'.operator.json'),operator_record(host,obs,'0.700.1'))
        row=aggregate(self.root)['experiments'][0]
        self.assertFalse(row['eligible_for_manual_review'])
        self.assertIn('pending_request_not_observed',row['incomplete_reasons'])
        self.assertIn('window_expiry_not_observed',row['incomplete_reasons'])
        self.assertIn('no_revival_observation_missing',row['incomplete_reasons'])

    def test_orphan_or_misnamed_records_are_refused(self):
        host=symbolic_host()
        write_new(self.root/(host['experiment_id']+'.operator.json'),operator_record(host,declarations(),'not_applicable'))
        with self.assertRaises(ConnectionEvidenceError):aggregate(self.root)

    def test_inventory_is_bounded(self):
        for i in range(129):(self.root/str(i)).touch()
        with self.assertRaises(ConnectionEvidenceError):aggregate(self.root)


if __name__=='__main__':unittest.main()

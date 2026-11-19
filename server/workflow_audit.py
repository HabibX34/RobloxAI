# ============================================================================
# ROBLOXAI | LOCAL AUDIT / DIAGNOSTIC RETENTION CONSOLE
# File: server/workflow_audit.py
# Purpose: Explicit redacted export and dry-run-first private maintenance.
# Security: No model/Studio/network calls and no source/recovery-state deletion.
# ============================================================================
import argparse
import json
from pathlib import Path

from app.services.local_editor_session import private_directory
from app.services.workflow_audit import AuditExportPolicy, export_job
from app.services.workflow_retention import DiagnosticRetention, WorkflowRetention, owned_file
from app.storage.workflow_job_store import WorkflowJobStore


def main(argv=None):
    parser=argparse.ArgumentParser(description='Local redacted workflow audit and explicit diagnostic retention.')
    parser.add_argument('--data-dir',type=Path)
    parser.add_argument('--job')
    parser.add_argument('--output',type=Path)
    parser.add_argument('--include-project-names',action='store_true')
    parser.add_argument('--redaction-file',type=Path,help='Private UTF-8 JSON array of literal strings to redact')
    parser.add_argument('--retention-days',type=int)
    parser.add_argument('--apply-retention',action='store_true')
    args=parser.parse_args(argv)
    if not args.job and args.retention_days is None:
        print('Workflow audit DISABLED; supply an explicit private directory and job or retention policy.')
        return 0
    if not args.data_dir or not args.data_dir.is_absolute():
        parser.error('Existing absolute private --data-dir required')
    if args.apply_retention and args.retention_days is None:
        parser.error('--apply-retention requires an explicit retention policy')
    root=private_directory(args.data_dir)
    literals=()
    if args.redaction_file:
        if not args.redaction_file.is_absolute(): parser.error('Absolute private redaction file required')
        raw,_=owned_file(args.redaction_file,args.redaction_file.parent,limit=8192)
        value=json.loads(raw.decode('utf-8',errors='strict'))
        if type(value) is not list: parser.error('Redaction file must contain a JSON string array')
        literals=tuple(value)
    policy=AuditExportPolicy(args.include_project_names,literals)
    result={}
    if args.job: result['audit']=export_job(WorkflowJobStore(root/'jobs'),args.job,policy=policy)
    if args.retention_days is not None:
        result['diagnostic_retention']=WorkflowRetention(root).prune(
            DiagnosticRetention(args.retention_days,True),apply=args.apply_retention)
    raw=json.dumps(result,ensure_ascii=True,allow_nan=False,indent=2)+'\n'
    if args.output:
        if not args.output.is_absolute(): parser.error('Absolute new output path required')
        with args.output.open('x',encoding='utf-8') as handle: handle.write(raw)
        print('Redacted workflow audit written to the selected new file.')
    else: print(raw,end='')
    return 0


if __name__=='__main__': raise SystemExit(main())

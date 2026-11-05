# ============================================================================
# ROBLOXAI | CONNECTION PEER SOURCE CHECK AND EXPLICIT LAB COPY
# File: server/try_v2_connection_peer_source.py
# Version: 0.1.0
# Purpose: Verify reviewed disabled bytes; optionally create one enabled copy.
# Notes: Never installs, loads, connects, overwrites or grants command authority.
# ============================================================================
import argparse
from hashlib import sha256
import json
from pathlib import Path

SOURCE = Path(__file__).resolve().parents[1]/'studio_plugin/RobloxAI_V2_Connection_Peer_Disabled.lua'
DISABLED = b'local ENABLE_CONNECTION_PEER = false'
ENABLED = b'local ENABLE_CONNECTION_PEER = true'
PIN = 'acb4292339962772fa1a972ac568462672cf093340c4e509deeb136ea514025c'


def checked_bytes(source=SOURCE):
    if source.is_symlink() or not source.is_file() or source.stat().st_size>65536:
        raise ValueError('source_unavailable')
    raw=source.read_bytes().replace(b'\r\n',b'\n')
    if sha256(raw).hexdigest()!=PIN or raw.count(DISABLED)!=1:
        raise ValueError('reviewed_source_drift')
    return raw


def create_lab_copy(destination,source=SOURCE):
    raw=checked_bytes(source).replace(DISABLED,ENABLED)
    destination=Path(destination).absolute()
    if any(parent.is_symlink() for parent in (destination,*destination.parents)):
        raise ValueError('symlink_refused')
    with destination.open('xb') as stream:stream.write(raw)
    return sha256(raw).hexdigest()


def main():
    parser=argparse.ArgumentParser(description='Offline source check; optional explicit enabled lab COPY')
    parser.add_argument('--make-lab-copy',type=Path)
    args=parser.parse_args()
    try:
        raw=checked_bytes()
        result={'source_matches':True,'disabled_lf_sha256':PIN,
                'lab_copy_lf_sha256':sha256(raw.replace(DISABLED,ENABLED)).hexdigest(),
                'copy_created':False,'plugin_installed':False,'studio_connected':False,
                'commands_enabled':False,'luau_execution_verified':False}
        if args.make_lab_copy:
            create_lab_copy(args.make_lab_copy);result['copy_created']=True
        print(json.dumps(result,sort_keys=True,indent=2));return 0
    except (ValueError,OSError):
        print(json.dumps({'source_matches':False,'reason':'source_drift_or_destination_refused'}));return 1


if __name__=='__main__':raise SystemExit(main())

# ============================================================================
# ROBLOXAI | CONNECTION-ONLY LAB LAUNCHER
# File: server/try_v2_connection_lab.py
# Version: 0.1.0
# Purpose: Default disabled; explicit short-lived read/peer setup for the user.
# Notes: Serve prints private setup credentials locally. Do not share them.
# ============================================================================
import argparse
import json
from pathlib import Path
import queue
import threading
import time
from app.services.v2_connection_lab import ConnectionLab


def bounded_arm_input(timeout=120):
    answers=queue.Queue(maxsize=1)
    def read():
        try:answers.put(input('Type ARM CONNECTION ONLY within 120 seconds: '))
        except (EOFError,OSError):answers.put('')
    threading.Thread(target=read,daemon=True).start()
    try:return answers.get(timeout=timeout)=='ARM CONNECTION ONLY'
    except queue.Empty:return False


def main():
    parser=argparse.ArgumentParser(description='Connection-only lab; no command/source operations')
    parser.add_argument('--serve',action='store_true')
    parser.add_argument('--journal-dir',type=Path)
    args=parser.parse_args()
    if not args.serve:
        if args.journal_dir:parser.error('--journal-dir requires --serve')
        print('ROBLOXAI CONNECTION LAB: DISABLED. No listeners, journals or Studio connection.');return 0
    if args.journal_dir is None:parser.error('--serve requires --journal-dir')
    try:
        with ConnectionLab(args.journal_dir) as lab:
            print('CONNECTION ONLY. Pair the existing read-only Bridge plugin at port 8765.')
            print('PRIVATE READ TOKEN (do not share):',lab.bridge.pairing_token,flush=True)
            deadline=time.monotonic()+120
            while not lab.bridge.connected and time.monotonic()<deadline:time.sleep(.1)
            if not lab.bridge.connected:raise RuntimeError('read_pair_timeout')
            print('Read peer paired. Prepare the reviewed connection-only widget before arming.')
            if not bounded_arm_input():raise RuntimeError('arm_not_received')
            token,challenge=lab.arm()
            print('PRIVATE V2 TOKEN (do not share):',token)
            print('V2 PAIR CHALLENGE:',challenge)
            print('20-second window at port 8769. No renewal. Pair the connection-only widget now.',flush=True)
            while not lab.finished():time.sleep(.1)
            print('LAB CLOSED. Source-free diagnostic summary:')
            print(json.dumps(lab.finish(),sort_keys=True,indent=2))
        return 0
    except KeyboardInterrupt:
        print('LAB STOPPED. Connections closed; any recorded transaction stays unresolved.');return 0
    except Exception:
        print('LAB REFUSED OR EXPIRED. No commands were available. Inspect local setup/journal quarantine.');return 1


if __name__=='__main__':raise SystemExit(main())

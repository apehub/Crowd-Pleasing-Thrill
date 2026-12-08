#!/usr/bin/env python3
"""Print Rizin's stdout recorded in a REA `--json` result (usage: python -I rea_out.py <file.json>).

Rizin's "Invalid instruction" lines come from linear analysis hitting data and are dropped.
With `--fn-size` (data on stdin), print the size of the first function in an `afij` result.
"""
import json
import sys

sys.stdout.reconfigure(encoding='utf-8', errors='replace')   # `python -I` ignores PYTHONIOENCODING; a cp932 string must not crash on a GBK console

d = json.load(sys.stdin if sys.argv[1] == '-' else open(sys.argv[1], encoding='utf-8'))
r = d.get('normalized_result') or {}
if len(sys.argv) > 2 and sys.argv[2] == '--fn-size':
    try:
        print(json.loads(r.get('stdout'))[0]['size'])
    except (ValueError, IndexError, KeyError, TypeError):
        sys.exit(1)
    sys.exit(0)
pm = d.get('parameters') or {}
print('evidence_id: %s | confidence: %s | %s | completion: %s | exit: %s | truncated: %s | artifact_changed: %s' % (
    d.get('evidence_id'), d.get('confidence'), pm.get('provider_version_banner'),
    r.get('completion_status'), r.get('exit_code'), r.get('output_truncated'), r.get('artifact_changed')))
err = [l for l in (r.get('stderr') or '').splitlines()
       if l.strip('\x1b[2K\r') and 'Invalid instruction' not in l]
if err:
    print('stderr: ' + '\n'.join(err)[:800])
sys.stdout.write(r.get('stdout') or '')

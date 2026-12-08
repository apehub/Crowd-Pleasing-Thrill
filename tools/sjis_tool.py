#!/usr/bin/env python3
"""Converts the Shift-JIS (cp932) text of assets_raw to UTF-8 in a mirror directory: the
133 parameter tables (.csv: game rules, scores, enemy and player parameters, with the
designers' Japanese comments) and the boxing setting.txt. The text is only re-encoded (line
breaks unchanged); the output starts with a UTF-8 BOM so that Excel and Unity read it right.

usage: sjis_tool.py check <assets_root>          (decodes everything, lists what fails)
       sjis_tool.py convert <assets_root> --out-dir <dir>
"""
import os
import sys

EXTENSIONS = ('.csv', '.txt')


def find(root):
    for dp, _, fns in os.walk(root):
        for fn in sorted(fns):
            if fn.lower().endswith(EXTENSIONS):
                src = os.path.join(dp, fn)
                yield src, os.path.relpath(src, root).replace(os.sep, '/')


def decode(d):
    """cp932, unless the file carries a UTF-16 mark; raises on undecodable bytes."""
    return d.decode('utf-16') if d[:2] in (b'\xff\xfe', b'\xfe\xff') else d.decode('cp932')


def cmd_check(args):
    good, bad = 0, []
    for src, rel in find(args.assets_root):
        try:
            decode(open(src, 'rb').read())
            good += 1
        except UnicodeDecodeError as e:
            bad.append('%s: %s' % (rel, e))
    print('%d files decode, %d fail' % (good, len(bad)))
    for line in bad:
        print('  ' + line)


def cmd_convert(args):
    root = os.path.abspath(args.assets_root)
    out = []
    for src, rel in find(root):
        try:
            out.append((rel, decode(open(src, 'rb').read())))
        except UnicodeDecodeError as e:
            print('skipped %s: %s' % (rel, e))
    exists = [rel for rel, _ in out if os.path.exists(os.path.join(args.out_dir, rel))]
    if exists:
        sys.exit('not overwriting %d existing files, e.g. %s' % (len(exists), exists[0]))
    for rel, text in out:
        dst = os.path.join(args.out_dir, rel)
        os.makedirs(os.path.dirname(dst), exist_ok=True)
        with open(dst, 'w', encoding='utf-8-sig', newline='') as fh:
            fh.write(text)
    print('%d files converted to %s (%s)' % (len(out), args.out_dir, ', '.join(
        '%d %s' % (sum(r.lower().endswith(e) for r, _ in out), e) for e in EXTENSIONS)))


def main():
    ap = __import__('argparse').ArgumentParser(description=__doc__.split('\n\n')[0])
    sub = ap.add_subparsers(dest='cmd', required=True)
    p = sub.add_parser('check')
    p.add_argument('assets_root')
    p.set_defaults(fn=cmd_check)
    p = sub.add_parser('convert')
    p.add_argument('assets_root')
    p.add_argument('--out-dir', required=True)
    p.set_defaults(fn=cmd_convert)
    args = ap.parse_args()
    args.fn(args)


if __name__ == '__main__':
    main()

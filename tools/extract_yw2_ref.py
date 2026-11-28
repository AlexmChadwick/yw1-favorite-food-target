#!/usr/bin/env python3
"""Unpack YW2 Psychic Specters' battle_u00_en.xa into a --yw2-ref directory.

Give it either the whole RomFS archive (yw2_a.fa, from your own YW2 dump) or the
already extracted data/menu/battle_u00_en.xa. Writes every sub file plus a PNG for
each texture (001.xi.png and 002.xi.png are the ones build.py uses).

  python3 tools/extract_yw2_ref.py --yw2-fa path/to/yw2_a.fa --out yw2_ref
  python3 tools/extract_yw2_ref.py --xa path/to/battle_u00_en.xa --out yw2_ref
"""
import argparse
import sys
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parent))
import arc0, l5img, require  # noqa: E402

XA_NAME = 'data/menu/battle_u00_en.xa'


def main():
    ap = argparse.ArgumentParser(description='Unpack YW2 battle_u00_en.xa for build.py --yw2-ref')
    src = ap.add_mutually_exclusive_group(required=True)
    src.add_argument('--yw2-fa', help='YW2 RomFS yw2_a.fa')
    src.add_argument('--xa', help='extracted battle_u00_en.xa')
    ap.add_argument('--out', required=True, help='output dir (pass it to build.py --yw2-ref)')
    a = ap.parse_args()
    if a.yw2_fa:
        require.require_file(a.yw2_fa, '--yw2-fa')
        raw = Path(a.yw2_fa).read_bytes()[:4]
        if raw != b'ARC0':
            require.die('%s is not a Level-5 ARC0 archive (expected yw2_a.fa)' % a.yw2_fa)
        arc = arc0.Arc0(a.yw2_fa)
        hit = [k for k, n, o, s in arc.listing() if n == XA_NAME]
        if not hit:
            require.die(XA_NAME + ' not found in ' + a.yw2_fa)
        xa = arc.read(hit[0])
    else:
        require.require_file(a.xa, '--xa')
        xa = Path(a.xa).read_bytes()
        if xa[:4] != b'XPCK':
            require.die(
                '%s is not a Level-5 XPCK archive (expected an unpacked battle_u00_en.xa)'
                % a.xa
            )
    out = Path(a.out)
    out.mkdir(parents=True, exist_ok=True)
    n = 0
    for nm, h, d in l5img.xpck(xa):
        p = out / (nm or '%08x' % h)
        p.write_bytes(d)
        if d[:4] == b'IMGC':
            im, fmt = l5img.imgc(d)
            im.save(str(p) + '.png')
        n += 1
    for need in ('001.xi.png', '002.xi.png'):
        if not (out / need).exists():
            sys.exit('missing ' + need + ' after unpacking; is this the right .xa?')
    print('unpacked %d files into %s' % (n, out))


if __name__ == '__main__':
    main()

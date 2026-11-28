#!/usr/bin/env python3
"""Build the YW1 (US v1.2) favorite-food-on-target mod from your own game files.

Inputs (bring your own, legally dumped):
  --yw1-code  decompressed ExeFS code.bin of the v1.2 UPDATE (SHA-256 checked)
  --yw1-fa    yw1_a.fa from the v1.2 UPDATE RomFS (SHA-256 checked)
  --yw2-ref   optional: dir with your unpacked YW2 battle_u00_en.xa (001.xi.png, 002.xi.png)
Outputs in --out (default ./dist):
  rankD/     and always_on/   each with luma/ and azahar/ install layouts
  build/     intermediates (used by verify.py)
"""
import argparse
import hashlib
import json
import os
import shutil
import struct
import subprocess
import sys
from pathlib import Path

HERE = Path(__file__).resolve().parent
REPO = HERE.parent
sys.path.insert(0, str(REPO / 'tools'))
sys.path.insert(0, str(HERE))
import ips, arc0, patch_battlemenu, make_foodtag, require  # noqa: E402

TID = '0004000000167700'
STOCK_CODE_SHA = 'e7297b83b81a78368599ed006cd80de2033f74f9826a230a3b31e6bd04785e01'
STOCK_FA_SHA = '987731b432d9a54e5eb4b347e662becf5bc669e7c8d3b68575668d64346e315b'
TEXT_CAVE = (0x4C0EC4, 0x4C1000)
RO_CAVE = (0x5BE900, 0x5BF000)
NATIVE_LIT = 0x497460
STOCK_HANDLER = 0x3EF908
XQ_NAME = 'seq/battle/BattleMenu_001e.xq'
FOODTAG_PATH = patch_battlemenu.IMG_PATH + '.xi'
VARIANTS = (('rankD', 1), ('always_on', 0))
LAYOUTS = {'luma/titles/%s' % TID: ('code.ips', 'romfs'),
           'azahar/load/mods/%s' % TID: ('exefs/code.ips', 'romfs')}


def sh(*a):
    subprocess.run([str(x) for x in a], check=True)


def sha256(p):
    h = hashlib.sha256()
    with open(p, 'rb') as f:
        for blk in iter(lambda: f.read(1 << 20), b''):
            h.update(blk)
    return h.hexdigest()


def nm_syms(elf):
    out = subprocess.run(['arm-none-eabi-nm', str(elf)], capture_output=True, text=True, check=True).stdout
    return {l.split()[2]: int(l.split()[0], 16) for l in out.splitlines() if len(l.split()) == 3}


def va(v):
    return v - 0x100000


def main():
    ap = argparse.ArgumentParser(description='Build the YW1 favorite-food Target mod.')
    ap.add_argument('--yw1-code', required=True, help='YW1 v1.2 update code.bin (decompressed)')
    ap.add_argument('--yw1-fa', required=True, help='YW1 v1.2 update yw1_a.fa')
    ap.add_argument('--yw2-ref', help='optional: unpacked YW2 battle_u00_en.xa dir for exact YW2 art')
    ap.add_argument('--font', help='bold .ttf for the default procedural labels')
    ap.add_argument('--out', default=str(REPO / 'dist'), help='output dir (default ./dist)')
    ap.add_argument('--delay', type=int, default=30, help='hover frames before the callout shows (default 30)')
    ap.add_argument('--skip-hash-check', action='store_true', help='do not require the exact v1.2 file hashes')
    a = ap.parse_args()
    require.require_file(a.yw1_code, '--yw1-code')
    require.require_file(a.yw1_fa, '--yw1-fa')
    require.require_binutils()
    if a.yw2_ref:
        require.require_yw2_ref(a.yw2_ref)
    if a.font:
        make_foodtag.find_font(a.font)
    elif not a.yw2_ref:
        make_foodtag.find_font()

    out = Path(a.out).resolve()
    B = out / 'build'
    B.mkdir(parents=True, exist_ok=True)
    if not a.skip_hash_check:
        if sha256(a.yw1_code) != STOCK_CODE_SHA:
            sys.exit('code.bin is not the decompressed US v1.2 update code (SHA-256 mismatch)')
        if sha256(a.yw1_fa) != STOCK_FA_SHA:
            sys.exit('yw1_a.fa is not the US v1.2 update archive (SHA-256 mismatch)')
    code = Path(a.yw1_code).read_bytes()

    # 1) ARM cave
    sh('arm-none-eabi-as', '-mcpu=mpcore', '-o', B / 'favfood_cave.o', HERE / 'favfood_cave.s')
    sh('arm-none-eabi-ld', '-T', HERE / 'cave.ld', '-o', B / 'favfood_cave.elf', B / 'favfood_cave.o')
    sh('arm-none-eabi-objcopy', '-O', 'binary', '-j', '.text', B / 'favfood_cave.elf', B / 'cave_text.bin')
    sh('arm-none-eabi-objcopy', '-O', 'binary', '-j', '.ffdata', B / 'favfood_cave.elf', B / 'cave_data.bin')
    text = (B / 'cave_text.bin').read_bytes()
    data = bytearray((B / 'cave_data.bin').read_bytes())
    syms = nm_syms(B / 'favfood_cave.elf')
    assert syms['ff_handler'] == TEXT_CAVE[0] and syms['ff_table'] == RO_CAVE[0]
    assert TEXT_CAVE[0] + len(text) <= TEXT_CAVE[1] and RO_CAVE[0] + len(data) <= RO_CAVE[1]
    assert code[va(NATIVE_LIT):va(NATIVE_LIT) + 4] == struct.pack('<I', STOCK_HANDLER)
    assert code[va(TEXT_CAVE[0]):va(TEXT_CAVE[1])] == bytes(TEXT_CAVE[1] - TEXT_CAVE[0])
    assert code[va(RO_CAVE[0]):va(RO_CAVE[1])] == bytes(RO_CAVE[1] - RO_CAVE[0])
    minrank_off = syms['min_rank'] - RO_CAVE[0]
    assert data[minrank_off] == 1

    # 2) code.ips per variant
    for name, rank in VARIANTS:
        dd = bytearray(data)
        dd[minrank_off] = rank
        p = ips.make([(va(NATIVE_LIT), struct.pack('<I', syms['ff_handler'])),
                      (va(TEXT_CAVE[0]), text), (va(RO_CAVE[0]), bytes(dd))])
        (B / f'code_{name}.ips').write_bytes(p)
        patched, _ = ips.apply(code, p)
        (B / f'code_{name}.bin').write_bytes(patched)

    # 3) RomFS: patched battle menu script + new callout atlas inside a copy of yw1_a.fa
    arc = arc0.Arc0(a.yw1_fa)
    idx = [k for k, n, o, s in arc.listing() if n == XQ_NAME][0]
    (B / 'BattleMenu_001e.stock.xq').write_bytes(arc.read(idx))
    patch_battlemenu.build(str(B / 'BattleMenu_001e.stock.xq'), str(B / 'BattleMenu_001e.xq'), a.delay)
    newxq = (B / 'BattleMenu_001e.xq').read_bytes()
    xi, atlas = make_foodtag.build(B / 'ff_foodtag.xi', B / 'ff_foodtag.png', a.yw2_ref, a.font)
    make_foodtag.preview(atlas, B / 'ff_foodtag_preview.png')
    cells = make_foodtag.ff_table_cells()
    for t in range(256):
        assert data[t] == cells.get(t, 0xFF), ('ff_table/atlas mismatch', t, data[t], cells.get(t))
    h = arc0.rebuild(a.yw1_fa, str(B / 'yw1_a.fa'), replace={XQ_NAME: newxq}, add={FOODTAG_PATH: xi})
    print('arc0 rebuild: files %d, data at 0x%x' % (h[8], h[5]))
    info = {'atlas_mode': 'yw2-ref' if a.yw2_ref else 'procedural',
            'yw2_ref': str(Path(a.yw2_ref).resolve()) if a.yw2_ref else None,
            'font': a.font, 'delay': a.delay}
    (B / 'build_info.json').write_text(json.dumps(info, indent=1))

    # 4) install layouts
    for name, _ in VARIANTS:
        vd = out / name
        if vd.exists():
            shutil.rmtree(vd)
        for base, (ipsrel, romrel) in LAYOUTS.items():
            root = vd / base
            (root / ipsrel).parent.mkdir(parents=True, exist_ok=True)
            shutil.copy(B / f'code_{name}.ips', root / ipsrel)
            (root / romrel).mkdir(parents=True, exist_ok=True)
            dst = root / romrel / 'yw1_a.fa'
            try:
                os.link(B / 'yw1_a.fa', dst)       # hardlink: same bytes, no extra disk
            except OSError:
                shutil.copy(B / 'yw1_a.fa', dst)
    print('built OK ->', out, '(atlas: %s)' % info['atlas_mode'])


if __name__ == '__main__':
    main()

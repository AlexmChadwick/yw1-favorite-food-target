"""Friendly prechecks: print a clear error, exit nonzero, and do not raise a traceback."""
import shutil
import sys
from pathlib import Path

BINUTILS = (
    'arm-none-eabi-as',
    'arm-none-eabi-ld',
    'arm-none-eabi-objcopy',
    'arm-none-eabi-nm',
    'arm-none-eabi-objdump',
)


def die(msg):
    print(msg, file=sys.stderr)
    raise SystemExit(1)


def require_file(path, what):
    p = Path(path)
    if not p.is_file():
        die('%s not found: %s' % (what, path))
    return p


def require_dir(path, what):
    p = Path(path)
    if not p.is_dir():
        die('%s not found or not a directory: %s' % (what, path))
    return p


def require_binutils():
    missing = [name for name in BINUTILS if shutil.which(name) is None]
    if missing:
        die(
            'required ARM GNU binutils not found on PATH: %s\n'
            'Install them, for example:\n'
            '  Debian/Ubuntu: sudo apt install gcc-arm-none-eabi\n'
            '  macOS: brew install --cask gcc-arm-embedded\n'
            'Or add your devkitARM bin/ directory to PATH.'
            % ', '.join(missing)
        )


def require_yw2_ref(path):
    p = require_dir(path, '--yw2-ref')
    for name in ('001.xi.png', '002.xi.png'):
        if not (p / name).is_file():
            die(
                '--yw2-ref %s is missing %s\n'
                'Unpack your own YW2 battle_u00_en.xa first, for example:\n'
                '  python3 tools/extract_yw2_ref.py --xa path/to/battle_u00_en.xa --out yw2_ref'
                % (path, name)
            )
    return p


def require_build_out(out):
    """verify.py: --out must be a completed build.py output directory."""
    root = Path(out)
    build = root / 'build'
    needed = (
        'build_info.json',
        'favfood_cave.elf',
        'cave_text.bin',
        'cave_data.bin',
        'code_rankD.ips',
        'code_always_on.ips',
        'code_rankD.bin',
        'code_always_on.bin',
        'yw1_a.fa',
        'BattleMenu_001e.xq',
        'BattleMenu_001e.stock.xq',
        'ff_foodtag.xi',
    )
    if not build.is_dir():
        die(
            'no build found at %s\n'
            'Run src/build.py first, and pass the same --out directory to verify.py.'
            % build
        )
    missing = [name for name in needed if not (build / name).is_file()]
    if missing:
        die(
            'incomplete build in %s (missing %s)\n'
            'Re-run src/build.py and pass the same --out directory to verify.py.'
            % (build, ', '.join(missing))
        )
    return root, build

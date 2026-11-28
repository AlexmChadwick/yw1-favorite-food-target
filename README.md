# Yo-kai Watch 1: Favorite Food on Target (YW2 style)

A mod for **Yo-kai Watch 1 (US, v1.2 update)** that shows an enemy Yo-kai's favorite food
while you aim the Target lens at it in battle, the same way Yo-kai Watch 2 does.

![In-game preview: "Bread" on Dulluma (left), "Rice Ball" on Mochismo (right)](docs/preview.png)

Preview of the `rankD` variant built with `--yw2-ref` (the live-tested path), taken in Azahar
on US v1.2. The save was at Watch Rank D or higher (the callout appeared under the rankD
gate; the exact rank letter was not recorded). The `always_on` variant was not live-tested.

## What it does

- In battle, open Target and hold the lens on an enemy Yo-kai for about 1 second (30 frames).
- A thin leader line grows out of the lower right of the lens (10 frames), then the
  favorite food name appears on it: Rice Ball, Bread, Candy, Milk, Juice, Hamburger, Ramen,
  Chinese Food, Veggies, Meat or Seafood.
- The callout hides as soon as the lens leaves the enemy, the target changes, the enemy is
  defeated, or Target closes.
- It never shows for wisps or extra objects, in boss battles, or for Yo-kai without a
  favorite food.
- Two variants are built:
  - `rankD`: shows only at Watch Rank D or higher (the YW2 rule).
  - `always_on`: shows from the start.

## Requirements

- Yo-kai Watch 1, US, title ID `0004000000167700`, with the **v1.2 update** installed.
- Your own decrypted dump of the **v1.2 update** title (`0004000E00167700`). You need two
  files from it:
  - `code.bin`: the ExeFS `.code`, **decompressed** (for example with
    `3dstool -xvtfu exefs exefs.bin --exefs-dir exefs`, or GodMode9).
  - `yw1_a.fa`: from the root of the update RomFS.
  - `build.py` checks both SHA-256 hashes so you know you have the right files.
- `arm-none-eabi-gcc` binutils (`arm-none-eabi-as`, `ld`, `objcopy`, `nm`, `objdump`).
  Debian/Ubuntu: `sudo apt install gcc-arm-none-eabi`. macOS: `brew install --cask gcc-arm-embedded`.
  devkitARM also works if its `bin/` is on `PATH`.
- Python 3.13 (the version used for the builds and `verify.py` runs described below) with
  `pip install -r requirements.txt` (Pillow, numpy, and Unicorn; Unicorn is only needed
  for `verify.py`). The pins in `requirements.txt` are the versions used in those runs.
- Default mode draws the labels with a local bold sans font. It prefers Liberation Sans
  Narrow Bold, then falls back through the list in `src/make_foodtag.py` (Liberation Sans
  Bold, DejaVu Sans Condensed Bold, Arial Bold, DejaVu Sans Bold). Pass
  `--font path/to/Bold.ttf` to pick one yourself. The rendered labels depend on the font
  file and version installed on your machine; check `dist/build/ff_foodtag_preview.png`.

## Build

`--yw2-ref` is the live-tested path and is recommended if you also own Yo-kai Watch 2
Psychic Specters. The default (YW1 only) path builds a procedural atlas and passes
`verify.py`, but that build has not been booted in Azahar or on hardware (see Tested).

### Recommended: exact YW2 art (`--yw2-ref`)

Unpack `data/menu/battle_u00_en.xa` from your own YW2 Psychic Specters RomFS, then build with it:

```sh
python3 tools/extract_yw2_ref.py --yw2-fa path/to/yw2_a.fa --out yw2_ref
#   or, if you already extracted the .xa: --xa path/to/battle_u00_en.xa
python3 src/build.py --yw1-code path/to/code.bin --yw1-fa path/to/yw1_a.fa --yw2-ref yw2_ref
python3 src/verify.py --yw1-code path/to/code.bin --yw1-fa path/to/yw1_a.fa
```

This composes the atlas from YW2's own `site_wk_dr` line and `site_wk_foodNN` labels, so it
matches YW2 pixel for pixel.

### Default (only YW1 needed)

```sh
python3 src/build.py --yw1-code path/to/code.bin --yw1-fa path/to/yw1_a.fa
python3 src/verify.py --yw1-code path/to/code.bin --yw1-fa path/to/yw1_a.fa
```

The callout art (leader line and the 11 labels) is drawn by `src/make_foodtag.py` in the
YW2 layout and style. Check `dist/build/ff_foodtag_preview.png` to see it.

### Options

| Option | Meaning |
| --- | --- |
| `--out DIR` | output folder (default `dist/`) |
| `--delay N` | hover frames before the callout shows (default `30`) |
| `--font TTF` | font for the default labels |
| `--yw2-ref DIR` | use your own YW2 art |

`verify.py` runs about 80 checks: IPS round trip and patch footprint, cave bounds, ARM
disassembly (branch targets, literal pool, register and stack discipline), ARC0 archive
integrity, XQ script structure, the atlas pixels, and Unicorn emulation of the hook with
every food type and edge case. It exits non-zero on any failure.

## Install

Use exactly **one** variant (`rankD` or `always_on`). Use the **base** title ID folder
(`0004000000167700`), not the update ID (`0004000E00167700`).

1. Back up your save with Checkpoint first.
2. Install the US v1.2 update CIA with FBI, if it is not already installed.
3. Build with `src/build.py` (it checks the v1.2 SHA-256 of your `code.bin` and `yw1_a.fa`).
4. Copy the files onto the SD card or into the Azahar user directory (paths below).
5. On a 3DS: hold Select while powering on to open the Luma config menu, enable
   "Enable game patching", then press Start to save.

**WARNING:** `code.ips` has no runtime version check. Installing it without the v1.2 update
(for example on a v1.0 cart or digital copy) will patch the wrong `code.bin` and will
corrupt code or crash. `build.py` checks the v1.2 hashes; Luma and Azahar do not.

**Luma3DS (3DS):** copy these two files:

```
dist/<variant>/luma/titles/0004000000167700/code.ips
    -> SD:/luma/titles/0004000000167700/code.ips
dist/<variant>/luma/titles/0004000000167700/romfs/yw1_a.fa
    -> SD:/luma/titles/0004000000167700/romfs/yw1_a.fa
```

**Azahar:** copy

```
dist/<variant>/azahar/load/mods/0004000000167700/exefs/code.ips
    -> <Azahar user dir>/load/mods/0004000000167700/exefs/code.ips
dist/<variant>/azahar/load/mods/0004000000167700/romfs/yw1_a.fa
    -> <Azahar user dir>/load/mods/0004000000167700/romfs/yw1_a.fa
```

To uninstall, delete the `0004000000167700` folder you copied
(`SD:/luma/titles/0004000000167700/` or `<Azahar user dir>/load/mods/0004000000167700/`).

`patches/<variant>/code.ips` holds prebuilt copies of the code patch (583 bytes of original
code and data only). The RomFS part (`yw1_a.fa`) has to be built from your own files.

## How it works

- **Code (`code.ips`, 3 records, all in unused zero padding):**
  - `0x00497460`: the native table entry for script op `15401` is repointed to the hook.
  - `0x004C0EC4`: the hook (`src/favfood_cave.s`), in the padding after `.text`.
  - `0x005BE900`: a small lookup table (food type to atlas cell, plus the minimum Watch
    Rank), in the padding after `.rodata`.
  - The hook adds a 2-argument form `op15401(unit, 0x7F00D000 + mode)` that returns the
    hovered enemy's favorite food type (mode 0) or its atlas cell x/y (modes 1/2). Every
    other call goes to the original handler with registers untouched.
- **RomFS (`romfs/yw1_a.fa`, a rebuilt copy of the update archive):**
  - `seq/battle/BattleMenu_001e.xq`: `BattleMenuTarget` gets the hover timer, the line grow
    animation and the label (one new sprite); the HUD texture loader loads the new texture.
  - `data/menu/ff_foodtag.xi` (new): 256x256 RGBA atlas with the line and the 11 labels.

## Tested

The recommended, live-tested path is `--yw2-ref`.

- Live in Azahar on US v1.2, `rankD` variant, `--yw2-ref` build (the resulting `yw1_a.fa` is
  byte-identical to that Azahar install): "Bread" on Dulluma, "Rice Ball" on Mochismo,
  switching targets clears the old label at once, moving off an enemy or pressing B hides
  it. The save used for these screenshots was at Watch Rank D or higher; the exact rank
  letter was not recorded. The `always_on` variant was not live-tested. No hardware (real
  3DS) run exists.
- Default (procedural, YW1 files only) build: `verify.py` passes all 80 checks, but it has
  not been booted in Azahar or on hardware. Its `ff_foodtag.xi` and therefore the rebuilt
  `yw1_a.fa` / arc0 layout differ from the `--yw2-ref` build (the code IPS and the patched
  battle-menu script are the same). Use `--yw2-ref` if you own Yo-kai Watch 2 Psychic
  Specters and want the tested art and layout.

## Legal

Bring your own legally dumped game files. This repository contains only original code,
scripts and documentation. It includes no Nintendo or LEVEL-5 code, game files, or ripped
assets; the build reads them from your own dump on your own machine. `docs/preview.png`
is a cropped gameplay screenshot used for illustration. Yo-kai Watch is a trademark of
LEVEL-5 Inc. This project is not affiliated with or endorsed by LEVEL-5 or Nintendo.

Licensed under the MIT License (see `LICENSE`).

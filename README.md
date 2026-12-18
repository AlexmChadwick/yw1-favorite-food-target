# Yo-kai Watch 1: Favorite Food & Friend Indicator on Target (YW2/YW3 style)

A mod for **Yo-kai Watch 1 (US, v1.2 update)** that upgrades the battle Target lens with:

- **Favorite food callout (bottom-right, YW2 style):** shows an enemy Yo-kai's favorite food
  on a leader line growing out of the lower right of the lens.
- **Already-befriended indicator (bottom-left, YW3 style):** shows a silver/grey Yo-kai
  Medal icon on a mirrored leader line growing out of the lower left of the lens if you have
  already registered that Yo-kai as befriended in your Medallium.

![In-game preview: Befriended Leadoni showing "Candy" and the bottom-left Yo-kai Medal (left), Unbefriended Cutta-nah showing "Juice" only (right)](docs/preview.png)

Preview of the `rankD` build (`--yw2-ref`), taken in Azahar on US v1.2: Leadoni (already
befriended in the Medallium) shows both "Candy" on the bottom-right and the silver/grey
Yo-kai Medal on the bottom-left; Cutta-nah (unbefriended) shows "Juice" only.

## What it does

- In battle, open Target and hold the lens on an enemy Yo-kai for about 1 second (30 frames).
- **Bottom-right (favorite food):** a thin leader line grows out of the lower right of the
  lens (10 frames), then the favorite food name appears on it: Rice Ball, Bread, Candy,
  Milk, Juice, Hamburger, Ramen, Chinese Food, Veggies, Meat or Seafood.
- **Bottom-left (already befriended):** if that Yo-kai species is already registered as
  befriended in your Medallium, a mirrored leader line grows out of the lower left of the
  lens (10 frames), then a 14x14 silver/grey Yo-kai Medal icon appears on it. Like Yo-kai
  Watch 3, the friend indicator is active from Watch Rank E in both variants and works even
  if the Yo-kai has no favorite food.
- Both callouts hide as soon as the lens leaves the enemy, the target changes, the enemy is
  defeated, or Target closes.
- Neither callout shows for wisps or extra objects, in boss battles, or for allies. The
  friend indicator also never shows for species not registered in the Medallium.
- Two variants are built:
  - `rankD`: favorite food shows at Watch Rank D or higher (the YW2 rule); the friend
    indicator shows from Watch Rank E (the YW3 rule).
  - `always_on`: both favorite food and friend indicator show from Watch Rank E.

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
- Default mode draws the food labels with a local bold sans font. It prefers Liberation Sans
  Narrow Bold, then falls back through the list in `src/make_foodtag.py` (Liberation Sans
  Bold, DejaVu Sans Condensed Bold, Arial Bold, DejaVu Sans Bold). Pass
  `--font path/to/Bold.ttf` to pick one yourself. The rendered labels depend on the font
  file and version installed on your machine; check `dist/build/ff_foodtag_preview.png`.
  The 14x14 silver/grey Yo-kai Medal icon is drawn procedurally in both build modes.

## Build

`--yw2-ref` uses your own Yo-kai Watch 2 Psychic Specters food labels and leader line,
while the default (YW1 only) path draws all art procedurally. Both paths draw the 14x14
befriended medal icon procedurally and pass all 85 `verify.py` checks (see Tested).

### Recommended: exact YW2 food art (`--yw2-ref`)

Unpack `data/menu/battle_u00_en.xa` from your own YW2 Psychic Specters RomFS, then build with it:

```sh
python3 tools/extract_yw2_ref.py --yw2-fa path/to/yw2_a.fa --out yw2_ref
#   or, if you already extracted the .xa: --xa path/to/battle_u00_en.xa
python3 src/build.py --yw1-code path/to/code.bin --yw1-fa path/to/yw1_a.fa --yw2-ref yw2_ref
python3 src/verify.py --yw1-code path/to/code.bin --yw1-fa path/to/yw1_a.fa
```

This composes the food callout from YW2's own `site_wk_dr` line and `site_wk_foodNN`
labels, mirrors the leader line for the bottom-left slot, and draws the 14x14 grey medal
procedurally.

### Default (only YW1 needed)

```sh
python3 src/build.py --yw1-code path/to/code.bin --yw1-fa path/to/yw1_a.fa
python3 src/verify.py --yw1-code path/to/code.bin --yw1-fa path/to/yw1_a.fa
```

All callout art (leader lines, the 11 food labels, and the 14x14 grey medal) is drawn by
`src/make_foodtag.py`. Check `dist/build/ff_foodtag_preview.png` to see it.

### Options

| Option | Meaning |
| --- | --- |
| `--out DIR` | output folder (default `dist/`) |
| `--delay N` | hover frames before the callout shows (default `30`) |
| `--font TTF` | font for the default labels |
| `--yw2-ref DIR` | use your own YW2 art for food labels and leader line |

`verify.py` runs 85 checks: IPS round trip and patch footprint, cave bounds, ARM
disassembly (branch targets, literal pool, register and stack discipline), ARC0 archive
integrity, XQ script structure for both sprites, all 14 atlas cells, and Unicorn emulation
of the hook with every food type, befriended state, null pointer, and edge case. It exits
non-zero on any failure.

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

`patches/<variant>/code.ips` holds prebuilt copies of the code patch (603 bytes of original
code and data only). The RomFS part (`yw1_a.fa`) has to be built from your own files.

## How it works

- **Code (`code.ips`, 3 records, all in unused zero padding):**
  - `0x00497460`: the native table entry for script op `15401` is repointed to the hook.
  - `0x004C0EC4`: the hook (`src/favfood_cave.s`, 316 bytes), in the padding after `.text`.
  - `0x005BE900`: a small lookup table (food type to atlas cell, plus the minimum Watch
    Rank), in the padding after `.rodata`.
  - The hook adds a 2-argument form `op15401(unit, 0x7F00D000 + mode)` that returns the
    hovered enemy's favorite food type (mode 0), its food atlas cell x/y (modes 1/2), or
    its Medallium befriended status via stock `GetGlobalCharaCompFlagCRC` (`0x002901FC`,
    mode 3, guarded against null singletons and not Watch-Rank gated). Every other call goes
    to the original handler with registers untouched.
- **RomFS (`romfs/yw1_a.fa`, a rebuilt copy of the update archive):**
  - `seq/battle/BattleMenu_001e.xq`: `BattleMenuTarget` gets the hover timer, both line
    grow animations, and the two sprites (`BTLTRG_Food` at `+(14,12)`, `BTLTRG_Frd` at
    `+(-40,12)`); the HUD texture loader loads the new texture.
  - `data/menu/ff_foodtag.xi` (new): 256x256 RGBA atlas with the bottom-right line + 11
    food labels and the mirrored bottom-left line + procedural 14x14 grey medal.

## Tested

- **Current friend-indicator update:** live-tested in Azahar on US v1.2 (`rankD` variant,
  `--yw2-ref` build): Leadoni (befriended) shows both bottom-right "Candy" and bottom-left
  silver Yo-kai Medal with mirrored leader line; Cutta-nah (unbefriended) shows bottom-right
  "Juice" only with no medal; moving off-enemy and pressing B Return clear both sprites
  cleanly with zero stuck artifacts. Both build modes (default procedural and `--yw2-ref`)
  and both variants (`rankD` and `always_on`) pass all 85 `verify.py` checks, including
  Unicorn ARM emulation of all 4 `op15401` modes and null/bounds edge cases. No hardware
  (real 3DS) run exists yet.
- **Previous favorite-food-only release:** live-tested in Azahar on US v1.2 (`rankD`
  variant, `--yw2-ref` build): "Bread" on Dulluma, "Rice Ball" on Mochismo, target switch
  clears the old label immediately, moving off an enemy or pressing B hides it.

## Legal

Bring your own legally dumped game files. This repository contains only original code,
scripts and documentation. It includes no Nintendo or LEVEL-5 code, game files, or ripped
assets; the build reads them from your own dump on your own machine. `docs/preview.png`
is a cropped gameplay screenshot used for illustration. Yo-kai Watch is a trademark of
LEVEL-5 Inc. This project is not affiliated with or endorsed by LEVEL-5 or Nintendo.

Licensed under the MIT License (see `LICENSE`).

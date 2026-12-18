#!/usr/bin/env python3
"""Build data/menu/ff_foodtag.xi, the Target-lens favorite-food and friend-indicator atlas.

Two modes:
  * default (YW1 only): every pixel is drawn here by code. A thin two-tone leader line
    plus a white, dark-outlined label for each of the 11 YW1 food categories (rendered
    with a locally installed bold sans font: Liberation Sans / DejaVu Sans / Arial...),
    and a procedurally drawn 14x14 silver/grey Yo-kai Medal icon on a mirrored
    bottom-left leader line (matching Yo-kai Watch 3's already-befriended indicator).
  * --yw2-ref DIR: compose the favorite-food labels and leader line from YOUR OWN
    unpacked Yo-kai Watch 2 Psychic Specters battle_u00_en.xa (DIR/001.xi.png and
    DIR/002.xi.png, see tools/extract_yw2_ref.py). The friend-indicator medal icon is
    always drawn procedurally in both modes.

Placement:
  * Favorite food (bottom-right, YW2 TargetInfoDraw slot 3): leader line box at
    lens +(16..38, 21..31), label at lens +(21,14).
  * Befriended indicator (bottom-left, YW3 Target HUD mirror): mirrored leader line
    box at lens +(-38..-16, 21..31), 14x14 grey medal at lens +(-36,14).

Atlas layout (256x256 RGBA8888), on the 32 px grid read by the op15401 cave
(x = col*32, y = row*32):
  cell (0,0)       bottom-right leader line only (food grow animation crops from left)
  cell (col,row)   bottom-right line + label for each YW1 FavoriteFoodItemType (CELLS)
  cell (0,6)       bottom-left leader line only (friend grow animation crops from right)
  cell (2,6)       bottom-left line + procedural 14x14 silver/grey Yo-kai Medal icon
"""
import argparse
import os
import sys
from pathlib import Path

from PIL import Image, ImageDraw, ImageFont

HERE = Path(__file__).resolve().parent
sys.path.insert(0, str(HERE.parent / 'tools'))
import l5img  # noqa: E402

ORG_X, ORG_Y = 14, 12          # food cell origin relative to the lens centre
CELL_W, CELL_H = 76, 20
LINE_UV = (106, 0, 22, 10)     # YW2 site_wk_dr in battle_u01 (only used with --yw2-ref)
LINE_AT = (16, 21)             # bottom-right leader line box, lens-relative
LABEL_AT = (21, 14)            # food label top-left, lens-relative
LABEL_MAX_W = CELL_W - (LABEL_AT[0] - ORG_X)   # 69
LABEL_MAX_H = CELL_H - (LABEL_AT[1] - ORG_Y)   # 18
LABEL_H = 17                   # procedural label canvas height
BASELINE = 13                  # procedural label baseline: text sits right on the leader line

# Bottom-left friend indicator (exact horizontal mirror of the food leader line)
FRIEND_ORG_X, FRIEND_ORG_Y = -40, 12   # friend cell origin relative to the lens centre
FRIEND_W, FRIEND_H = 26, 20            # covers lens +(-40..-14, 12..32)
FRIEND_LINE_AT = (-38, 21)             # mirrored 22x10 leader line box, lens-relative
FRIEND_MEDAL_AT = (-36, 14)            # 14x14 grey medal top-left, lens-relative
FRIEND_LINE_CELL = (0, 6)              # (0, 192)
FRIEND_ICON_CELL = (2, 6)              # (64, 192)

# YW1 FavoriteFoodItemType -> (label text, YW2 label uv in battle_u02 (x,y,w,h), atlas cell (col,row))
CELLS = {
    1: ('Rice Ball', (0, 0, 43, 14), (4, 0)),
    2: ('Bread', (0, 14, 42, 14), (0, 1)),
    3: ('Candy', (0, 28, 42, 14), (4, 1)),
    4: ('Milk', (0, 42, 42, 14), (0, 2)),
    5: ('Juice', (0, 56, 42, 14), (4, 2)),
    6: ('Hamburger', (0, 98, 60, 15), (0, 3)),
    8: ('Ramen', (0, 84, 43, 14), (4, 3)),
    10: ('Chinese Food', (0, 112, 65, 14), (0, 4)),
    12: ('Veggies', (42, 14, 43, 15), (4, 4)),
    13: ('Meat', (42, 28, 36, 14), (0, 5)),
    14: ('Seafood', (42, 42, 45, 14), (4, 5)),
}
LINE_CELL = (0, 0)

# Procedural style (default mode)
TEXT_FILL = (255, 255, 255, 255)
TEXT_OUTLINE = (32, 32, 40, 255)
LINE_MAIN = (255, 255, 255, 255)
LINE_ACCENT = (250, 130, 112, 255)
FONT_CANDIDATES = [
    '/usr/share/fonts/truetype/liberation/LiberationSansNarrow-Bold.ttf',
    '/usr/share/fonts/truetype/liberation/LiberationSans-Bold.ttf',
    '/usr/share/fonts/liberation-sans/LiberationSans-Bold.ttf',
    '/usr/share/fonts/truetype/liberation2/LiberationSans-Bold.ttf',
    '/usr/share/fonts/truetype/dejavu/DejaVuSansCondensed-Bold.ttf',
    '/usr/share/fonts/dejavu/DejaVuSansCondensed-Bold.ttf',
    '/System/Library/Fonts/Supplemental/Arial Bold.ttf',
    '/Library/Fonts/Arial Bold.ttf',
    'C:/Windows/Fonts/arialbd.ttf',
    '/usr/share/fonts/truetype/dejavu/DejaVuSans-Bold.ttf',
]


def crop(im, uv):
    x, y, w, h = uv
    return im.crop((x, y, x + w, y + h))


def find_font(path=None):
    if path:
        if not os.path.isfile(path):
            raise SystemExit('font not found: %s' % path)
        try:
            ImageFont.truetype(path, 12)
        except OSError as e:
            raise SystemExit('cannot load font %s: %s' % (path, e))
        return path
    for p in FONT_CANDIDATES:
        if os.path.isfile(p):
            try:
                ImageFont.truetype(p, 12)
            except OSError:
                continue
            return p
    raise SystemExit(
        'No bold sans font found. Install Liberation Sans Narrow Bold '
        '(preferred), Liberation Sans Bold, DejaVu Sans, or Arial, '
        'or pass --font /path/to/Bold.ttf'
    )


def procedural_line():
    """22x10 leader line in the line box: short diagonal coming out of the lens, then a
    horizontal underline. White core with a warm accent edge, 1 px wide each."""
    im = Image.new('RGBA', (LINE_UV[2], LINE_UV[3]), (0, 0, 0, 0))
    px = im.load()
    for k in range(6):                       # diagonal (1,1)..(6,6)
        px[1 + k, 1 + k] = LINE_ACCENT
        px[1 + k, 2 + k] = LINE_MAIN
    for x in range(7, 21):                   # horizontal run, rows 7-8
        px[x, 7] = LINE_ACCENT
        px[x, 8] = LINE_MAIN
    return im


def procedural_medal():
    """14x14 clean-room silver/grey Yo-kai Medal icon matching YW3's Target befriended
    indicator: dark outline, bevelled metallic silver rim, dark-grey recessed face, and
    a light-silver Yo-kai wisp emblem in the centre."""
    size = 14
    im = Image.new('RGBA', (size, size), (0, 0, 0, 0))
    px = im.load()
    cx = (size - 1) / 2.0
    cy = (size - 1) / 2.0
    for y in range(size):
        for x in range(size):
            dx = x - cx
            dy = y - cy
            r = (dx * dx + dy * dy) ** 0.5
            if r > 6.85:
                continue
            if r > 5.75:
                # Dark outer outline with gentle corner feathering
                a = 255 if r <= 6.35 else int(255 * max(0.0, (6.85 - r) / 0.5))
                px[x, y] = (24, 24, 30, a)
            elif r > 4.25:
                # Bevelled metallic silver-grey rim (brighter top-left, shaded bottom-right)
                shade = -(dx + dy) / 10.0
                v = int(max(138, min(232, 188 + shade * 42)))
                px[x, y] = (v, v, min(255, v + 4), 255)
            elif r > 3.65:
                # Inner rim groove
                px[x, y] = (64, 66, 74, 255)
            else:
                # Recessed dark-grey medal face
                shade = -(dx + dy) / 8.0
                v = int(max(74, min(116, 94 + shade * 16)))
                px[x, y] = (v, v, min(255, v + 4), 255)

    # Light-silver Yo-kai wisp/flame silhouette in the centre (crisp 14x14 pixel art)
    wisp_bright = (218, 220, 226, 255)
    wisp_mid = (182, 184, 192, 255)
    for (wx, wy), col in [
        ((7, 4), wisp_mid),
        ((6, 5), wisp_bright), ((7, 5), wisp_bright),
        ((5, 6), wisp_mid), ((6, 6), wisp_bright), ((7, 6), wisp_bright), ((8, 6), wisp_mid),
        ((5, 7), wisp_bright), ((6, 7), wisp_bright), ((7, 7), wisp_bright), ((8, 7), wisp_bright),
        ((5, 8), wisp_mid), ((6, 8), wisp_bright), ((7, 8), wisp_bright), ((8, 8), wisp_mid),
        ((6, 9), wisp_mid), ((7, 9), wisp_mid),
    ]:
        px[wx, wy] = col
    return im


def pick_font_size(font_path):
    names = [c[0] for c in CELLS.values()]
    for size in range(14, 6, -1):
        f = ImageFont.truetype(font_path, size)
        ok = True
        for n in names:
            l, t, r, b = f.getbbox(n, stroke_width=1, anchor='ls')
            if r + 1 > LABEL_MAX_W or BASELINE + t < 0 or BASELINE + b > LABEL_H:
                ok = False
                break
        if ok:
            return f
    raise SystemExit('font too wide for the %d px label slot' % LABEL_MAX_W)


def procedural_label(text, font, aa=True):
    im = Image.new('RGBA', (LABEL_MAX_W, LABEL_H), (0, 0, 0, 0))
    d = ImageDraw.Draw(im)
    if not aa:
        d.fontmode = '1'
    d.text((1, BASELINE), text, font=font, anchor='ls', fill=TEXT_FILL,
           stroke_width=1, stroke_fill=TEXT_OUTLINE)
    bb = im.getchannel('A').getbbox()
    return im.crop((0, 0, bb[2], LABEL_H))


def sources(yw2_ref=None, font_path=None):
    """Return (line image, {food type: label image}) for the chosen mode."""
    if yw2_ref:
        ref = Path(yw2_ref)
        u01 = Image.open(ref / '001.xi.png').convert('RGBA')
        u02 = Image.open(ref / '002.xi.png').convert('RGBA')
        line = crop(u01, LINE_UV).rotate(180)
        labels = {t: crop(u02, uv) for t, (nm, uv, cell) in CELLS.items()}
    else:
        line = procedural_line()
        font = pick_font_size(find_font(font_path))
        labels = {t: procedural_label(nm, font) for t, (nm, uv, cell) in CELLS.items()}
    return line, labels


def compose(line, label=None):
    c = Image.new('RGBA', (CELL_W, CELL_H), (0, 0, 0, 0))
    c.alpha_composite(line, (LINE_AT[0] - ORG_X, LINE_AT[1] - ORG_Y))
    if label is not None:
        assert LABEL_AT[0] - ORG_X + label.width <= CELL_W and LABEL_AT[1] - ORG_Y + label.height <= CELL_H
        c.alpha_composite(label, (LABEL_AT[0] - ORG_X, LABEL_AT[1] - ORG_Y))
    return c


def compose_friend(line, medal=None):
    """Compose a bottom-left friend indicator cell (26x20) using the horizontally mirrored
    leader line and optional procedural 14x14 grey medal."""
    line_dl = line.transpose(Image.FLIP_LEFT_RIGHT)
    c = Image.new('RGBA', (FRIEND_W, FRIEND_H), (0, 0, 0, 0))
    c.alpha_composite(line_dl, (FRIEND_LINE_AT[0] - FRIEND_ORG_X, FRIEND_LINE_AT[1] - FRIEND_ORG_Y))
    if medal is not None:
        mx = FRIEND_MEDAL_AT[0] - FRIEND_ORG_X
        my = FRIEND_MEDAL_AT[1] - FRIEND_ORG_Y
        assert mx >= 0 and my >= 0 and mx + medal.width <= FRIEND_W and my + medal.height <= FRIEND_H
        c.alpha_composite(medal, (mx, my))
    return c


def build(out_xi, out_png=None, yw2_ref=None, font_path=None):
    line, labels = sources(yw2_ref, font_path)
    medal = procedural_medal()
    atlas = Image.new('RGBA', (256, 256), (0, 0, 0, 0))
    atlas.alpha_composite(compose(line), (LINE_CELL[0] * 32, LINE_CELL[1] * 32))
    used = {LINE_CELL, FRIEND_LINE_CELL, FRIEND_ICON_CELL}
    for t, (nm, uv, (col, row)) in CELLS.items():
        assert (col, row) not in used
        used.add((col, row))
        assert col * 32 + CELL_W <= 256 and row * 32 + CELL_H <= 256
        atlas.alpha_composite(compose(line, labels[t]), (col * 32, row * 32))
    atlas.alpha_composite(compose_friend(line), (FRIEND_LINE_CELL[0] * 32, FRIEND_LINE_CELL[1] * 32))
    atlas.alpha_composite(compose_friend(line, medal), (FRIEND_ICON_CELL[0] * 32, FRIEND_ICON_CELL[1] * 32))
    xi = l5img.imgc_encode_rgba8(atlas)
    back, fmt = l5img.imgc(xi)
    assert fmt == 0 and back.tobytes() == atlas.tobytes(), 'IMGC round trip mismatch'
    Path(out_xi).write_bytes(xi)
    if out_png:
        atlas.save(out_png)
    return xi, atlas


def ff_table_cells():
    """cell bytes (row<<4)|col for the cave's ff_table, indexed by food type"""
    return {t: (row << 4) | col for t, (nm, uv, (col, row)) in CELLS.items()}


def preview(atlas, path, scale=4):
    bg = Image.new('RGBA', atlas.size, (40, 90, 50, 255))
    bg.alpha_composite(atlas)
    bg.crop((0, 0, 256, 224)).resize((256 * scale, 224 * scale), Image.NEAREST).save(path)


if __name__ == '__main__':
    sys.path.insert(0, str(HERE.parent / 'tools'))
    import require  # noqa: E402
    ap = argparse.ArgumentParser(description=__doc__.split('\n')[0])
    ap.add_argument('--out', default='ff_foodtag.xi', help='output .xi path')
    ap.add_argument('--png', help='also save the atlas as PNG')
    ap.add_argument('--preview', help='save a 4x enlarged preview PNG on a green background')
    ap.add_argument('--yw2-ref', help='dir with your own unpacked YW2 battle_u00_en.xa (001.xi.png, 002.xi.png)')
    ap.add_argument('--font', help='path to a bold .ttf for default procedural mode')
    a = ap.parse_args()
    if a.yw2_ref:
        require.require_yw2_ref(a.yw2_ref)
    if a.font:
        find_font(a.font)
    elif not a.yw2_ref:
        find_font()
    _, atlas = build(a.out, a.png, a.yw2_ref, a.font)
    if a.preview:
        preview(atlas, a.preview)
    print('wrote', a.out, '(mode: %s)' % ('yw2-ref' if a.yw2_ref else 'procedural'))

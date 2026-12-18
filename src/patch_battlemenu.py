"""Patch seq/battle/BattleMenu_001e.xq :: BattleMenuTarget to show:
  1) bottom-right: the targeted enemy's favorite food (YW2 Target-lens callout:
     leader line that grows out of the lens, then the white outlined food name).
  2) bottom-left: a YW3-style already-befriended indicator (mirrored leader line
     growing out of the lens, then a silver/grey Yo-kai Medal icon if the species
     is registered as befriended in the Medallium).

Pure data edit of the XQ32 script; both lookups use the op15401 extension in
favfood_cave.s (FF_MAGIC + 0..3).

Usage: patch_battlemenu.py IN.xq OUT.xq [--delay FRAMES]
"""
import sys,os,argparse
sys.path.insert(0,os.path.join(os.path.dirname(os.path.abspath(__file__)),'..','tools'))
from xq32_write import XQW,I,V,N,Fl,H,Hx

FF_MAGIC  = 0x7F00D000          # must match lit_magic in favfood_cave.s
ICON      = 'BTLTRG_Food'       # bottom-right favorite-food sprite
FICON     = 'BTLTRG_Frd'        # bottom-left befriended-medal sprite
IMG       = 'FF_FoodTag'        # callout atlas (see make_foodtag.py)
IMG_PATH  = 'data/menu/ff_foodtag'   # -> data/menu/ff_foodtag.xi added to the update yw1_a.fa
EMPTY     = 0xA90612C0          # 'Empty' update func (as BTLItem_ThrowIcon)
ORG_X,ORG_Y = 14,12             # food atlas cell top-left relative to the lens centre
CELL_W,CELL_H = 76,20
FRIEND_ORG_X,FRIEND_ORG_Y = -40,12   # friend atlas cell top-left relative to the lens centre
FRIEND_W,FRIEND_H = 26,20
FRIEND_LINE_X,FRIEND_LINE_Y = 0,192  # make_foodtag.FRIEND_LINE_CELL * 32
FRIEND_ICON_X,FRIEND_ICON_Y = 64,192 # make_foodtag.FRIEND_ICON_CELL * 32
FRIEND_RIGHT_X = FRIEND_ORG_X + FRIEND_W  # -14: fixed right edge at the lens during grow
# YW2 'site_wk_dr' grows over 9 frames (dr1..dr9 = 3,5,..,19 px from lens+16) then the full
# 22 px line; the cell starts at lens+14, so the visible crop width is 2 + that.
GROW_FRAMES = 10                # t = 0..9 line growth, t = 10 label & medal appear

def build(src,dst,delay,img_path=IMG_PATH):
    x=XQW(src); fn='BattleMenuTarget'
    f=x.func(fn); body=f['body']
    # --- sanity: the exact stock instructions we anchor on -------------------------
    def chk(i,op,ret,args=None):
        b=body[i-10]; assert b[0]==op and b[1]==ret and (args is None or b[2]==args),(i,b)
    chk(11,100,4010); chk(42,5202,1001); chk(157,5242,1001,[V(2004),V(2012),V(2013)])
    chk(158,5263,1001); chk(193,1220,1001)
    used={a[1] for b in body for a in b[2] if a[0]==4}|{b[1] for b in body}
    # Persistent hover state lives in NEW function-scope locals (2xxx). The 1xxx temps are
    # scratch: live testing showed they don't survive the per-frame loop.
    for v in (1006,1007,1008,1009): assert v not in used,v
    assert f['meta'][6]>=10            # temps 1000..1009 available
    TMR=2000+f['meta'][7]; PRV=TMR+1; FT=TMR+2; FX=TMR+3; FY=TMR+4; FR=TMR+5
    assert not {TMR,PRV,FT,FX,FY,FR}&used
    f['meta'][7]+=6
    sicon=x.add_str(ICON); S=(24,sicon)
    sficon=x.add_str(FICON); SF=(24,sficon)
    simg=x.add_str(IMG); SI=(24,simg); spath=x.add_str(img_path)
    hI=H(ICON); hF=H(FICON); hIMG=H(IMG)
    import zlib
    J=lambda op,lab,cond: ('J',op,lab,cond)
    def assemble(C):
        labs={}; out=[]
        for c in C:
            if isinstance(c,str): labs[c]=len(out); continue
            if c[0]=='J': c=I(c[1],1002,Hx(zlib.crc32(c[2].encode())),c[3])
            elif c[0]=='G': c=I(31,1001,Hx(zlib.crc32(c[1].encode())))
            out.append(c)
        return out,list(labs.items())
    # D) exit of target mode (label @007@ -> first new ins): remove both sprites
    x.insert(fn,193-10,[I(5001,1001,hI),I(5001,1001,hF)])
    # C) per-frame logic, right after the lens is positioned (stock ins 157)
    C=[
      # 1) both callouts hang off the lens: sprites sit at the lens centre, draw offsets
      #    set via op5247 -> food at +(14,12), friend at +(-40,12).
      I(5242,1001,hI,V(2012),V(2013)),
      I(5242,1001,hF,V(2012),V(2013)),
      # 2) which enemy is under the lens this frame (-1 = none / not eligible)
      I(100,1008,N(-1)),                         # cur = -1
      J(33,'@F0@',V(2015)),                      # !targetValid
      J(30,'@F0@',V(2016)),                      # wisp
      J(30,'@F0@',V(2017)),                      # extra object
      I(15454,1009,N(1024)),                     # boss battle?
      J(30,'@F0@',V(1009)),
      I(135,1009,V(4009),N(6)),                  # enemy slots are 6..11
      J(30,'@F0@',V(1009)),
      I(100,1008,V(4009)),                       # cur = hovered enemy
     '@F0@',
      # 3) hovered unit changed (incl. -> none): hide both at once and restart the timer.
      I(131,1009,V(1008),V(PRV)),
      J(33,'@F1@',V(1009)),
      I(100,PRV,V(1008)),
      I(100,TMR,N(0)),
      I(100,FT,N(0)),
      I(100,FR,N(0)),
      I(5008,1001,hI,N(0)),
      I(5102,1001,hI,Fl(0.0)),
      I(5008,1001,hF,N(0)),
      I(5102,1001,hF,Fl(0.0)),
     '@F1@',
      # 4) t = frames since the hover delay elapsed; nothing to do outside 0..GROW_FRAMES
      I(130,1009,V(1008),N(-1)),
      J(30,'@F2@',V(1009)),                      # nothing hovered
      I(240,TMR),                                # timer++
      I(151,1007,V(TMR),N(delay)),               # t = TMR - delay
      I(130,1009,V(1007),N(0)),
      J(33,'@F3@',V(1009)),                      # t != 0
      #    t == 0: look up food (rank-gated) and befriended flag (not rank-gated) once per hover
      I(15401,FT,V(1008),N(FF_MAGIC+0)),         # food type
      I(130,1009,V(FT),N(0)),
      J(30,'@F3A@',V(1009)),
      I(15401,FX,V(1008),N(FF_MAGIC+1)),         # atlas cell x px
      I(15401,FY,V(1008),N(FF_MAGIC+2)),         # atlas cell y px
      I(5202,1001,hI,Fl(1.0),Fl(1.0)),
      I(5102,1001,hI,Fl(1.0)),
      I(5008,1001,hI,N(1)),                      # visible (YW2 Obj_SeqLineDraw)
     '@F3A@',
      I(15401,FR,V(1008),N(FF_MAGIC+3)),         # 1 if befriended in Medallium, else 0
      I(130,1009,V(FR),N(0)),
      J(30,'@F3@',V(1009)),
      I(5202,1001,hF,Fl(1.0),Fl(1.0)),
      I(5102,1001,hF,Fl(1.0)),
      I(5008,1001,hF,N(1)),                      # visible (bottom-left friend line)
     '@F3@',
      I(135,1009,V(1007),N(0)),                  # op135 '<' (op134 '>', op132 '>=')
      J(30,'@F2@',V(1009)),                      # t < 0: still waiting
      I(130,1009,V(1007),N(GROW_FRAMES)),
      J(33,'@F4@',V(1009)),
      #    t == GROW_FRAMES: pop in food label (if FT) and grey medal (if FR)
      I(130,1009,V(FT),N(0)),
      J(30,'@F4A@',V(1009)),
      I(5437,1001,hI,hIMG,V(FX),V(FY),N(CELL_W),N(CELL_H)),
     '@F4A@',
      I(130,1009,V(FR),N(0)),
      J(30,'@F2@',V(1009)),
      I(5247,1001,hF,N(FRIEND_ORG_X),N(FRIEND_ORG_Y)),
      I(5437,1001,hF,hIMG,N(FRIEND_ICON_X),N(FRIEND_ICON_Y),N(FRIEND_W),N(FRIEND_H)),
      ('G','@F2@'),                              # goto (op31, as stock)
     '@F4@',
      I(134,1009,V(1007),N(GROW_FRAMES)),
      J(30,'@F2@',V(1009)),                      # t > GROW_FRAMES: already complete
      #    0 <= t < GROW_FRAMES: grow visible leader line(s): width 5+2t, last 24
      I(152,1006,V(1007),N(2)),
      I(150,1006,V(1006),N(5)),
      I(130,1009,V(1007),N(GROW_FRAMES-1)),
      J(33,'@F5@',V(1009)),
      I(100,1006,N(24)),
     '@F5@',
      I(130,1009,V(FT),N(0)),
      J(30,'@F5A@',V(1009)),
      I(5437,1001,hI,hIMG,N(0),N(0),V(1006),N(CELL_H)),
     '@F5A@',
      I(130,1009,V(FR),N(0)),
      J(30,'@F2@',V(1009)),
      #    mirror grow right-to-left: crop rightmost w px of FRIEND_LINE_CELL, anchor right edge at -14
      I(151,1008,N(FRIEND_W),V(1006)),           # src_x = FRIEND_W - w
      I(151,1009,N(FRIEND_RIGHT_X),V(1006)),     # off_x = -14 - w
      I(5247,1001,hF,V(1009),N(FRIEND_ORG_Y)),
      I(5437,1001,hF,hIMG,V(1008),N(FRIEND_LINE_Y),V(1006),N(FRIEND_H)),
     '@F2@',
    ]
    out,labs=assemble(C)
    x.insert(fn,158-10,out,labels=labs)
    # B) after the lens is created (stock ins 42): create both hidden sprites
    x.insert(fn,43-10,[
      I(5002,1001,S,N(0),N(121),N(14)),          # plain top-screen sprite on the lens layer
      I(5031,1001,hI,Hx(EMPTY)),
      I(5008,1001,hI,N(0)),                      # hidden until the hover delay
      I(5247,1001,hI,N(ORG_X),N(ORG_Y)),         # food cell top-left at lens + (14,12)
      I(5002,1001,SF,N(0),N(121),N(14)),         # friend indicator sprite on the lens layer
      I(5031,1001,hF,Hx(EMPTY)),
      I(5008,1001,hF,N(0)),                      # hidden until the hover delay
      I(5247,1001,hF,N(FRIEND_ORG_X),N(FRIEND_ORG_Y)), # friend cell top-left at lens + (-40,12)
    ])
    # A) init our locals at function entry (after stock ins 11)
    x.insert(fn,12-10,[I(100,PRV,N(-1)),I(100,FT,N(0)),I(100,FR,N(0))])
    # E) load our texture with the battle HUD textures (BattleMenuHPBar_B_LoadResource):
    #    same idiom as the stock IMG_HPBar load right after it.
    ld,ll=assemble([
      I(3407,1002,SI),
      I(120,1001,V(1002)),
      J(33,'@FFL@',V(1001)),
      I(3402,1001,SI,(24,spath)),
     '@FFL@',
    ])
    hb=x.func('BattleMenuHPBar_B_LoadResource')['body']
    assert hb[0]==I(3407,1002,(24,x.add_str('IMG_HPBar'))) and hb[3][0]==3402,hb
    x.insert('BattleMenuHPBar_B_LoadResource',0,ld,labels=ll)
    # F) and set it up where the HUD is created (BattleMenuHPBar_B_Create), like IMG_HPBar
    cb=x.func('BattleMenuHPBar_B_Create')['body']
    assert cb[0][0]==3430 and cb[1][0]==3432,cb[:2]
    x.insert('BattleMenuHPBar_B_Create',2,[I(3430,1001,SI,N(3)),I(3432,1001,SI,N(10))])
    out,_=x.serialize(); open(dst,'wb').write(out)
    return x
if __name__=='__main__':
    ap=argparse.ArgumentParser(); ap.add_argument('src'); ap.add_argument('dst'); ap.add_argument('--delay',type=int,default=30)
    a=ap.parse_args(); build(a.src,a.dst,a.delay); print('wrote',a.dst)

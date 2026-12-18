#!/usr/bin/env python3
"""Strict verification of a build made by build.py. Exits non-zero on any failure.

Usage: verify.py --yw1-code code.bin --yw1-fa yw1_a.fa [--out dist]
(the atlas mode, procedural or --yw2-ref, is read from <out>/build/build_info.json)"""
import argparse,hashlib,json,os,re,struct,subprocess,sys,zlib
from pathlib import Path
HERE=Path(__file__).resolve().parent; REPO=HERE.parent
sys.path.insert(0,str(REPO/'tools')); sys.path.insert(0,str(HERE))
import ips,arc0,level5_compress as L,require
ap=argparse.ArgumentParser(description='Verify a build of the YW1 favorite-food Target mod.')
ap.add_argument('--yw1-code',required=True,help='stock YW1 v1.2 update code.bin used for the build')
ap.add_argument('--yw1-fa',required=True,help='stock YW1 v1.2 update yw1_a.fa used for the build')
ap.add_argument('--out',default=str(REPO/'dist'),help='build output dir (default ./dist)')
A=ap.parse_args()
require.require_file(A.yw1_code,'--yw1-code')
require.require_file(A.yw1_fa,'--yw1-fa')
require.require_binutils()
require.require_build_out(A.out)
D=str(Path(A.out).resolve()); B=D+'/build'; TID='0004000000167700'
CODE=str(Path(A.yw1_code).resolve()); FA=str(Path(A.yw1_fa).resolve())
INFO=json.load(open(B+'/build_info.json'))
code=open(CODE,'rb').read()
fails=[]
def check(c,msg):
    print(('  [PASS] ' if c else '  [FAIL] ')+msg)
    if not c: fails.append(msg)
f=lambda va:va-0x100000
syms={l.split()[2]:int(l.split()[0],16) for l in subprocess.run(['arm-none-eabi-nm',B+'/favfood_cave.elf'],capture_output=True,text=True).stdout.splitlines() if len(l.split())==3}
text=open(B+'/cave_text.bin','rb').read(); data=open(B+'/cave_data.bin','rb').read()
print('== 1. IPS apply vs build, byte for byte; exact patch footprint')
for name,rank in (('rankD',1),('always_on',0)):
    p=open(f'{B}/code_{name}.ips','rb').read()
    patched,recs=ips.apply(code,p)
    check(patched==open(f'{B}/code_{name}.bin','rb').read(),f'{name}: IPS applied to stock code.bin == build/code_{name}.bin')
    check(len(patched)==len(code),f'{name}: size unchanged ({len(code):#x})')
    diff=[i for i in range(len(code)) if code[i]!=patched[i]]
    allowed=set(range(f(0x497460),f(0x497464)))|set(range(f(0x4C0EC4),f(0x4C1000)))|set(range(f(0x5BE900),f(0x5BF000)))
    check(set(diff)<=allowed,f'{name}: {len(diff)} changed bytes, all inside literal 0x497460 / .text cave / .rodata cave')
    check(recs==[(f(0x497460),4),(f(0x4C0EC4),len(text)),(f(0x5BE900),len(data))],f'{name}: IPS records {[(hex(o+0x100000),n) for o,n in recs]}')
    check(patched[f(0x497460):f(0x497464)]==struct.pack('<I',0x4C0EC4),f'{name}: native-table literal 0x497460 -> 0x004C0EC4')
    check(patched[f(0x4C0EC4):f(0x4C0EC4)+len(text)]==text and patched[f(0x5BE900):f(0x5BE900)+len(data)]==data[:syms["min_rank"]-0x5BE900]+bytes([rank])+data[syms["min_rank"]-0x5BE900+1:],f'{name}: cave bytes match ELF, min_rank={rank}')
    for dist in (f'{D}/{name}/luma/titles/{TID}/code.ips',f'{D}/{name}/azahar/load/mods/{TID}/exefs/code.ips'):
        check(open(dist,'rb').read()==p,f'{name}: {os.path.relpath(dist,D)} identical')
print('== 2. Caves were unused zero padding in stock')
check(code[f(0x4C0EC4):f(0x4C1000)]==bytes(0x13C),'.text tail 0x4C0EC4..0x4C1000 all zero (text size 0x3C0EC4 per exheader)')
check(code[f(0x5BE8C8):f(0x5BF000)]==bytes(0x738),'.rodata tail 0x5BE8C8..0x5BF000 all zero (ro size 0xFD8C8 per exheader)')
ptrs=[o+0x100000 for o in range(0,len(code)-3,4) if 0x4C0EC5<=struct.unpack_from('<I',code,o)[0]<0x4C1000 or 0x5BE8C9<=struct.unpack_from('<I',code,o)[0]<0x5BF000]
check(ptrs==[],'no stock word points strictly inside either cave (only end-markers: 0x5D9B24=.text end, 0x10386C/70=empty init_array)')
check(syms['ff_text_end']<=0x4C1000 and syms['ff_data_end']<=0x5BF000 and syms['ff_table']>=0x5BE900,f'cave sizes: text {len(text)}/0x13C, data {len(data)} bytes @0x5BE900')
print('== 3. Disassembly of patched sites + whole cave (objdump)')
pb=open(f'{B}/code_rankD.bin','rb').read()
open(B+'/patched_text_cave.bin','wb').write(pb[f(0x4C0EC4):f(0x4C1000)])
dis=subprocess.run(['arm-none-eabi-objdump','-D','-b','binary','-marm','--adjust-vma=0x4C0EC4',B+'/patched_text_cave.bin'],capture_output=True,text=True).stdout
open(B+'/cave.objdump.txt','w').write(dis)
open(B+'/site_literal.bin','wb').write(pb[f(0x496980):f(0x497470)])
sited=subprocess.run(['arm-none-eabi-objdump','-D','-b','binary','-marm','--adjust-vma=0x496980',B+'/site_literal.bin'],capture_output=True,text=True).stdout
sited='\n'.join(l for l in sited.splitlines() if re.match(r'\s*(4969[89a][0-9a-f]|4974[56][0-9a-f]):',l))
open(B+'/site.objdump.txt','w').write(sited)
lines=[l for l in dis.splitlines() if re.match(r'\s*4c[0-9a-f]+:',l)]
ins={int(l.split(':')[0],16):l for l in lines}
expect_calls={0x301C04:'GetArgInt',0x336DA4:'SetRetInt',0x2AD3A4:'BattleUnits',0x29F200:'Unit charaId->CharaParam',0x2A2D64:'GetYokaiInfo',0x2901FC:'CheckBefriended',0x3EF908:'stock 15401'}
targets=[]
for a,l in ins.items():
    m=re.search(r'\t(b\w*|bl\w*)\s+0x([0-9a-f]+)',l)
    if m: targets.append((a,m.group(1),int(m.group(2),16)))
ext=[(a,m,t) for a,m,t in targets if not (0x4C0EC4<=t<syms['ff_text_end'])]
loc=[(a,m,t) for a,m,t in targets if 0x4C0EC4<=t<syms['ff_text_end']]
check(all(t in expect_calls for a,m,t in ext),'every external branch hits a known helper: '+', '.join(f'{a:#x} {m} {expect_calls.get(t,hex(t))}' for a,m,t in ext))
check(all(t in ins and t< syms['lit_magic'] for a,m,t in loc),f'{len(loc)} internal branches land on cave instructions (not literals)')
check([m for a,m,t in ext if t==0x3EF908]==['blt','b'],'stock handler reached only by tail-branches (blt at entry, b after pop) - never bl')
# the 6 helpers: verify they still are what we think in stock code (prologue bytes)
proto={0x301C04:None,0x336DA4:None}
check(code[f(0x2AD3A4):f(0x2AD3A4)+12]==bytes.fromhex('000090e5460f80e21eff2fe1'),'0x2AD3A4 = ldr r0,[r0]; add r0,r0,#0x118; bx lr')
check(code[f(0x3EF908):f(0x3EF908)+4]==bytes.fromhex('70402de9'),'0x3EF908 stock handler starts with push {r4,r5,r6,lr}')
check(code[f(0x29F200):f(0x29F200)+8]==bytes.fromhex('68009fe510402de9'),'0x29F200 GetUnitParam starts with ldr r0,[pc,#0x68]; push {r4,lr}')
check(code[f(0x2901FC):f(0x2901FC)+8]==bytes.fromhex('6c109fe510402de9'),'0x2901FC CheckBefriended starts with ldr r1,[pc,#0x6c]; push {r4,lr}')
# literal pool values
lits={syms[k]:v for k,v in (('lit_magic',0x7F00D000),('lit_gamedata',0x5C7A40),('lit_table',0x5BE900))}
check(all(struct.unpack_from('<I',pb,f(a))[0]==v for a,v in lits.items()),'cave literals: '+', '.join(f'{a:#x}={v:#x}' for a,v in lits.items()))
ldr_pc=[l for l in lines if 'pc, #' in l and 'ldr' in l]
check(all(re.search(r'@ (0x[0-9a-f]+)',l) and int(re.search(r'@ (0x[0-9a-f]+)',l).group(1),16) in lits for l in ldr_pc),f'all {len(ldr_pc)} pc-relative loads hit the literal pool')
# register discipline: only r0-r8, sp, lr, pc touched; push/pop balanced
regs=set(re.findall(r'\b(r9|r10|r11|sl|fp|ip|sb)\b',' '.join(l.split('\t',2)[-1] for l in lines if int(l.split(':')[0],16)<syms['lit_magic'])))
check(regs==set(),'r9-r12 never touched')
pushes=[l for l in lines if 'push' in l or 'pop' in l or 'stmdb' in l or 'ldmia' in l]
print('     '+'\n     '.join(p.strip() for p in pushes))
check(any('push\t{r0, r1, r2, r3, r4, r5, r6, r7, r8, lr}' in p for p in pushes),'push 10 regs (40 bytes -> SP stays 8-aligned)')
check(any('pop\t{r4, r5, r6, r7, r8, pc}' in p for p in pushes) and any('add\tsp, sp, #16' in l for l in lines),'normal return: add sp,#16 ; pop {r4-r8,pc}')
check(any('pop\t{r0, r1, r2, r3, r4, r5, r6, r7, r8, lr}' in p for p in pushes),'passthrough: pop {r0-r8,lr} restores args + lr before b stock')
print(sited)
check(struct.unpack_from('<I',pb,f(0x497464))[0]==15401 and pb[f(0x496998):f(0x49699C)]==bytes.fromhex('c02a9fe5'),'site: ldr r2,[pc,#0xac0] @0x496998 loads 0x497460 (handler) paired with op 0x3C29=15401 @0x497464')
n_ref=0
for o in range(f(0x480000),f(0x4A2000),4):
    w=struct.unpack_from('<I',pb,o)[0]
    if (w&0x0F7F0000)==0x051F0000 and o+0x100000+8+(w&0xFFF)*(1 if w&0x800000 else -1)==0x497460: n_ref+=1
check(n_ref==1,'literal 0x497460 is loaded by exactly one ldr in the native-registration code')
print('== 4. RomFS archive (patched script + one NEW file data/menu/ff_foodtag.xi)')
import make_foodtag, l5img, patch_battlemenu
NEWF=patch_battlemenu.IMG_PATH+'.xi'; XQN='seq/battle/BattleMenu_001e.xq'
a0=arc0.Arc0(FA); a1=arc0.Arc0(B+'/yw1_a.fa')
H0,H1=a0.h,a1.h
check(set(i for i in range(len(H0)) if H0[i]!=H1[i])<={1,2,3,4,5,8,9,16} and H0[6:8]==H1[6:8] and H0[10:16]==H1[10:16] and H0[17:]==H1[17:],'header: only table offsets, file counts and table-size word changed (dir counts + unknown words kept)')
check(H1[8]==H0[8]+1 and H1[16]==H0[16]+1,f'fileEntryCount/fileCount {H0[8]} -> {H1[8]}')
check(a1.pre[a1.dH:a1.fE]==a0.pre[a0.dH:a0.fE],'directory hash table bytes identical')
check(a1.names==a0.names+NEWF.rsplit('/',1)[1].encode()+b'\0','name table = stock + "ff_foodtag.xi\\0" appended')
dn=NEWF.rsplit('/',1)[0]+'/'
di=[i for i,d in enumerate(a1.dirs) if a1.cstr(d[6])==dn][0]
l0={n:(k,o,sz) for k,n,o,sz in a0.listing()}; l1={n:(k,o,sz) for k,n,o,sz in a1.listing()}
check(set(l1)==set(l0)|{NEWF} and len(l1)==len(l0)+1,f'listing = all {len(l0)} stock paths + {NEWF}')
pos=l1[NEWF][0]
check(all((d1[:3]==d0[:3] and d1[5:]==d0[5:] and d1[4]==d0[4]+(i==di) and d1[3]==d0[3]+(1 if (i!=di and d0[3]>=pos) else 0)) for i,(d0,d1) in enumerate(zip(a0.dirs,a1.dirs))),f'dir table: only "{dn}" fileCount+1 and firstFileIndex+1 for dirs after slot {pos}')
check(all([a1.files[k][0] for k in range(d[3],d[3]+d[4])]==sorted(a1.files[k][0] for k in range(d[3],d[3]+d[4])) for d in a1.dirs),'every directory still crc-sorted (game bisects by crc32)')
check(a1.files[pos][0]==zlib.crc32(b'ff_foodtag.xi'),'new entry crc = crc32("ff_foodtag.xi")')
same=all(l1[n][1:]==l0[n][1:] for n in l0 if n!=XQN)
check(same,f'all {len(l0)-1} other stock entries keep (offset,size)')
newxq=open(B+'/BattleMenu_001e.xq','rb').read(); xi=open(B+'/ff_foodtag.xi','rb').read()
check(a1.read(l1[XQN][0])==newxq,'BattleMenu_001e.xq in archive == build/BattleMenu_001e.xq')
check(a1.read(pos)==xi,f'{NEWF} in archive == build/ff_foodtag.xi ({len(xi)} bytes @+{l1[NEWF][1]:#x})')
st=open(FA,'rb'); nw=open(B+'/yw1_a.fa','rb')
n=os.path.getsize(st.name)-a0.dO; st.seek(a0.dO); nw.seek(a1.dO)
xo,xs=l0[XQN][1],l0[XQN][2]; blk=1<<22; equal=True; pos_=0
while pos_<n:
    k=min(blk,n-pos_); x=bytearray(st.read(k)); y=bytearray(nw.read(k))
    lo,hi=max(xo,pos_),min(xo+xs,pos_+k)
    if lo<hi: x[lo-pos_:hi-pos_]=y[lo-pos_:hi-pos_]
    if x!=y: equal=False; break
    pos_+=k
check(equal,'stock file data region copied byte for byte (except the xq slot)')
check(min(l1[NEWF][1],l1[XQN][1] if l1[XQN][1]!=xo else 1<<40)>=n-0 or l1[NEWF][1]>=n,'new data appended after the stock data')
for name in ('rankD','always_on'):
    for p in (f'{D}/{name}/luma/titles/{TID}/romfs/yw1_a.fa',f'{D}/{name}/azahar/load/mods/{TID}/romfs/yw1_a.fa'):
        check(os.path.samefile(p,B+'/yw1_a.fa') or open(p,'rb').read()==open(B+'/yw1_a.fa','rb').read(),f'{os.path.relpath(p,D)} == build/yw1_a.fa')
print('== 4b. ff_foodtag.xi texture (%s atlas, 11 categories)'%INFO['atlas_mode'])
img,fmt=l5img.imgc(xi)
check(fmt==0 and img.size==(256,256) and xi[:4]==b'IMGC','IMGC format 0 (RGBA8888, as YW1 battle_parts), 256x256, decodes')
import tempfile
_,atlas=make_foodtag.build(os.path.join(tempfile.mkdtemp(),'ff_check.xi'),None,INFO['yw2_ref'],INFO['font'])
check(img.tobytes()==atlas.tobytes(),'decoded texture == freshly composed atlas (encoder round-trip exact, build is deterministic)')
from PIL import Image
line,labels=make_foodtag.sources(INFO['yw2_ref'],INFO['font'])
lx,ly=make_foodtag.LINE_AT[0]-make_foodtag.ORG_X,make_foodtag.LINE_AT[1]-make_foodtag.ORG_Y
tx,ty=make_foodtag.LABEL_AT[0]-make_foodtag.ORG_X,make_foodtag.LABEL_AT[1]-make_foodtag.ORG_Y
CW,CH=make_foodtag.CELL_W,make_foodtag.CELL_H
c0=img.crop((0,0,CW,CH))
ref0=Image.new('RGBA',(CW,CH)); ref0.alpha_composite(line,(lx,ly))
check(c0.tobytes()==ref0.tobytes() and c0.getchannel('A').getbbox()==(lx+1,ly+1,lx+21,ly+9),'cell (0,0): leader line only, pixel-exact, at lens+(16,21) (same box as YW2 site_wk_dr, grow crop relies on it)')
cells=make_foodtag.ff_table_cells(); cnt=0
for t,(nm,uv,(col,row)) in make_foodtag.CELLS.items():
    c=img.crop((col*32,row*32,col*32+CW,row*32+CH)); lab=labels[t]
    ok=(data[t]==cells[t]==(row<<4|col) and c.crop((tx,ty,tx+lab.width,ty+lab.height)).getchannel('A').getbbox() is not None)
    ok&=lab.width<=CW-tx and lab.height<=CH-ty and lab.getchannel('A').getbbox() is not None
    ref=Image.new('RGBA',(CW,CH)); ref.alpha_composite(line,(lx,ly)); ref.alpha_composite(lab,(tx,ty))
    ok&=c.tobytes()==ref.tobytes(); cnt+=ok
    check(ok,f'type {t:2d} -> {nm:13s} cell ({col},{row}) = ff_table 0x{data[t]:02X}; pixels == line + label ({lab.width}x{lab.height})')
check(cnt==11 and sum(1 for t in range(256) if data[t]!=0xFF)==11,'all 11 YW1 food categories covered, no other table entries')
FW,FH=make_foodtag.FRIEND_W,make_foodtag.FRIEND_H
flc,fic=make_foodtag.FRIEND_LINE_CELL,make_foodtag.FRIEND_ICON_CELL
fline_ref=make_foodtag.compose_friend(line,None)
ficon_ref=make_foodtag.compose_friend(line,make_foodtag.procedural_medal())
fc0=img.crop((flc[0]*32,flc[1]*32,flc[0]*32+FW,flc[1]*32+FH))
fc1=img.crop((fic[0]*32,fic[1]*32,fic[0]*32+FW,fic[1]*32+FH))
check(fc0.tobytes()==fline_ref.tobytes() and fc0.getchannel('A').getbbox() is not None,f'cell {flc}: mirrored bottom-left leader line only, pixel-exact ({FW}x{FH})')
check(fc1.tobytes()==ficon_ref.tobytes() and fc1.getchannel('A').getbbox() is not None,f'cell {fic}: mirrored bottom-left leader line + 14x14 silver/grey Yo-kai Medal, pixel-exact ({FW}x{FH})')
mask=Image.new('L',(256,256),0)
for (col,row) in [make_foodtag.LINE_CELL]+[v[2] for v in make_foodtag.CELLS.values()]:
    mask.paste(255,(col*32,row*32,col*32+CW,row*32+CH))
for (col,row) in (flc,fic):
    mask.paste(255,(col*32,row*32,col*32+FW,row*32+FH))
outside=Image.composite(Image.new('L',(256,256),0),img.getchannel('A'),mask)
check(outside.getbbox() is None,'no pixels outside the 14 cells')
print('== 5. XQ32 script')
r=subprocess.run([sys.executable,str(REPO/'tools'/'xq_semdiff.py'),B+'/BattleMenu_001e.stock.xq',B+'/BattleMenu_001e.xq'],capture_output=True,text=True)
print('     '+r.stdout.strip().replace('\n','\n     '))
m=re.search(r"changed: (\[.*?\])",r.stdout); chg=sorted(eval(m.group(1))) if m else None
check(r.returncode==0 and chg==['BattleMenuHPBar_B_Create','BattleMenuHPBar_B_LoadResource','BattleMenuTarget'],'only BattleMenuTarget + the HUD texture load/create funcs changed; func table order/crc intact; labels resolve')
from xq32 import XQ
x=XQ(B+'/BattleMenu_001e.xq'); xs=XQ(B+'/BattleMenu_001e.stock.xq')
def fnr(X,name): return [ff for ff in X.funcs if X.str(ff[0])==name][0]
def iargs(X,k): ao,ac=X.ins[k][0],X.ins[k][1]; return [X.args[ao+j] for j in range(ac)]
def body(X,name): f_=fnr(X,name); return [(X.ins[k][3],iargs(X,k)) for k in range(f_[2],f_[3])]
def strs(X,a): return [X.str(v) if t==24 else (v&0xffffffff) for t,v in a]
fn=fnr(x,'BattleMenuTarget'); fs=fnr(xs,'BattleMenuTarget')
used=[o for o,a in body(x,'BattleMenuTarget')]; sused=[o for o,a in body(xs,'BattleMenuTarget')]
HF=zlib.crc32(b'BTLTRG_Food'); HFR=zlib.crc32(b'BTLTRG_Frd'); HI=zlib.crc32(b'FF_FoodTag')
food=[(o,a) for o,a in body(x,'BattleMenuTarget') if any(t==2 and (v&0xffffffff)==HF for t,v in a)]
frd=[(o,a) for o,a in body(x,'BattleMenuTarget') if any(t==2 and (v&0xffffffff)==HFR for t,v in a)]
creates=[x.str(a[0][1]) for o,a in body(x,'BattleMenuTarget') if o==5002 and a[0][0]==24 and x.str(a[0][1]) in ('BTLTRG_Food','BTLTRG_Frd')]
check(used.count(15401)==4 and sused.count(15401)==0,'4x op15401(magic) added: food type, cell x, cell y, befriended flag')
check(creates==['BTLTRG_Food','BTLTRG_Frd'] and used.count(5002)==sused.count(5002)+2 and used.count(16500)==sused.count(16500),'exactly 2 new sprites created (5002 BTLTRG_Food + BTLTRG_Frd), no other new sprites')
check(used.count(5001)==sused.count(5001)+2 and [o for o,a in food if o==5001]==[5001] and [o for o,a in frd if o==5001]==[5001],'exactly 2 deletes, of BTLTRG_Food and BTLTRG_Frd (on Target exit)')
s5437=[a for o,a in food if o==5437]
f5437=[a for o,a in frd if o==5437]
check([o for o,a in food].count(5242)==1 and len(s5437)==2 and all((a[1][1]&0xffffffff)==HI for a in s5437),'BTLTRG_Food: one per-frame position (5242), two FF_FoodTag cell sets (growing line, final callout)')
check([o for o,a in frd].count(5242)==1 and len(f5437)==2 and all((a[1][1]&0xffffffff)==HI for a in f5437),'BTLTRG_Frd: one per-frame position (5242), two FF_FoodTag cell sets (mirrored growing line, final medal)')
check([a[1:] for o,a in food if o==5247]==[[(1,14),(1,12)]],'BTLTRG_Food draw offset (14,12): callout cell hangs off the lens like YW2 slot 3')
check([a[1:] for o,a in frd if o==5247][:1]==[[(1,-40),(1,12)]],'BTLTRG_Frd initial draw offset (-40,12): mirrored bottom-left callout cell')
check(strs(x,body(x,'BattleMenuHPBar_B_LoadResource')[3][1])==['FF_FoodTag','data/menu/ff_foodtag'] and body(x,'BattleMenuHPBar_B_LoadResource')[4:]==body(xs,'BattleMenuHPBar_B_LoadResource'),'LoadResource: FF_FoodTag loaded (op3407 guard + op3402), stock IMG_HPBar load untouched')
cb=body(x,'BattleMenuHPBar_B_Create'); cbs=body(xs,'BattleMenuHPBar_B_Create')
check([(o,strs(x,a)) for o,a in cb[2:4]]==[(3430,['FF_FoodTag',3]),(3432,['FF_FoodTag',10])] and cb[:2]+cb[4:]==cbs,'HPBar_B_Create: op3430/3432 FF_FoodTag set up like IMG_HPBar, rest untouched')
strs_new=set(x.crcmap.values())-set(xs.crcmap.values())
check(not any(n_ in strs_new for n_ in ('FFa','FFb','FFc','FFd')),'no debug test sprites in the script')
for k in range(len(x.funcs)-1): assert x.funcs[k][1]<x.funcs[k+1][1]
for nm in ('BattleMenuTarget','BattleMenuHPBar_B_LoadResource'):
    f_=fnr(x,nm); jb=[x.jumps[j][1] for j in range(f_[4],f_[4]+f_[5])]
    check(jb==sorted(jb) and len(set(jb))==len(jb),f'{nm} jump table sorted by crc, {len(jb)} unique labels')
r=subprocess.run([sys.executable,str(REPO/'tools'/'emu_test_cave.py'),B],capture_output=True,text=True)
print('== 6. Unicorn emulation of the cave (helpers stubbed, BattleUnits real)')
print('     '+'\n     '.join(l for l in r.stdout.splitlines() if 'FAIL' in l or 'ALL' in l or 'handler' in l))
check(r.returncode==0,'emulation: all scenarios pass, r4-r11/SP preserved, SP 8-aligned at every call, returns 1')
print('== 7. Committed patches/ match this build')
for name in ('rankD','always_on'):
    pp=REPO/'patches'/name/'code.ips'
    if pp.exists(): check(pp.read_bytes()==open(f'{B}/code_{name}.ips','rb').read(),f'patches/{name}/code.ips == freshly built code_{name}.ips ({pp.stat().st_size} bytes)')
    else: print(f'  [SKIP] patches/{name}/code.ips not present')
print('\nRESULT:', 'ALL CHECKS PASSED' if not fails else f'{len(fails)} FAILED: {fails}')
sys.exit(1 if fails else 0)

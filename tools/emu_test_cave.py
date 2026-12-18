"""Unicorn test of the op15401 cave in a patched code.bin, with the game helpers stubbed."""
import sys,struct
from unicorn import *
from unicorn.arm_const import *
MAGIC=0x7F00D000
STUBS={'GET_ARG_INT':0x301C04,'SET_RET_INT':0x336DA4,'GET_UNIT_PARAM':0x29F200,'GET_YOKAI_INFO':0x2A2D64,'CHECK_BEFRIENDED':0x2901FC,'STOCK':0x3EF908}
HANDLER_LIT=0x497460
R=[UC_ARM_REG_R0+i for i in range(13)]
def run(codebin,argv,world):
    mu=Uc(UC_ARCH_ARM,UC_MODE_ARM)
    mu.mem_map(0x100000,0x600000); mu.mem_write(0x100000,codebin)       # code+ro+data+bss area
    mu.mem_map(0x08000000,0x100000)                                     # heap for fake objects
    mu.mem_map(0x0FF00000,0x10000)                                      # stack
    HEAP=0x08000000
    # fake args (8 bytes each: type, value)
    args=HEAP+0x100
    for i,v in enumerate(argv): mu.mem_write(args+8*i,struct.pack('<Ii',1,v))
    ret=HEAP+0x40; ctx=HEAP+0x80
    # battle manager: [0x5C79E8] -> holder ; [holder] -> bdata ; units = bdata+0x118
    if world.get('mgr',True):
        holder=HEAP+0x1000; bdata=HEAP+0x2000
        mu.mem_write(0x5C79E8,struct.pack('<I',holder))
        mu.mem_write(holder,struct.pack('<I',bdata if world.get('bdata',True) else 0))
        for i in range(12): mu.mem_write(bdata+0x118+i*0x2C8+0x1A0,struct.pack('<I',0xC0DE0000+i))
    else: mu.mem_write(0x5C79E8,b'\0'*4)
    # game data watch rank
    gd=HEAP+0x4000; gd2=HEAP+0x5000
    mu.mem_write(0x5C7A40,struct.pack('<I',gd)); mu.mem_write(gd+0x10,struct.pack('<I',gd2))
    mu.mem_write(gd2+0x58,bytes([world.get('rank',1)]))
    # flag data & chara base manager singletons (guarded before CHECK_BEFRIENDED)
    mu.mem_write(0x5C7A18,struct.pack('<I',HEAP+0x8800 if world.get('charascale',True) else 0))
    mu.mem_write(0x5C7A38,struct.pack('<I',HEAP+0x8000 if world.get('flagdata',True) else 0))
    mu.mem_write(0x5C7A90,struct.pack('<I',HEAP+0x9000 if world.get('charabase',True) else 0))
    param=HEAP+0x6000; info=HEAP+0x7000
    mu.mem_write(param,struct.pack('<II',0xFA2A1D00,0xBA5E1D00)); mu.mem_write(info+0x1E,bytes([world.get('food',13)]))
    log=[]
    def hook(uc,addr,size,ud):
        r=lambda k:uc.reg_read(R[k])
        if addr==STUBS['GET_ARG_INT']:
            assert r(1)==ctx,'ctx not passed to GetArgInt'
            uc.reg_write(R[0],struct.unpack('<i',uc.mem_read(r(0)+4,4))[0]&0xffffffff)
        elif addr==STUBS['SET_RET_INT']:
            assert r(0)==ret; log.append(('ret',r(1))); uc.reg_write(R[0],1)
        elif addr==STUBS['GET_UNIT_PARAM']:
            cid=r(1); log.append(('unit',cid-0xC0DE0000)); uc.reg_write(R[0],0 if world.get('nobase') else param)
        elif addr==STUBS['GET_YOKAI_INFO']:
            assert r(1)==0xBA5E1D00; uc.reg_write(R[0],0 if world.get('noinfo') else info)
        elif addr==STUBS['CHECK_BEFRIENDED']:
            assert r(0)==0xFA2A1D00,'CharaParamID not passed to CheckBefriended'
            uc.reg_write(R[0],1 if world.get('befriended',False) else 0)
        elif addr==STUBS['STOCK']:
            log.append(('stock',tuple(r(k) for k in range(4)),uc.reg_read(UC_ARM_REG_SP),uc.reg_read(UC_ARM_REG_LR))); uc.reg_write(R[0],1)
        else: return
        # trash caller-saved regs like a real callee would
        for k in (1,2,3,12): uc.reg_write(R[k],0xDEAD0000+k)
        uc.reg_write(UC_ARM_REG_PC,uc.reg_read(UC_ARM_REG_LR))
    for a in STUBS.values(): mu.hook_add(UC_HOOK_CODE,hook,begin=a,end=a)
    handler=struct.unpack('<I',codebin[HANDLER_LIT-0x100000:HANDLER_LIT-0x100000+4])[0]
    SP=0x0FF08000
    mu.mem_map(0x0FF10000,0x1000)
    LR=0x0FF10000
    mu.reg_write(UC_ARM_REG_SP,SP); mu.reg_write(UC_ARM_REG_LR,LR)
    for k in range(4,12): mu.reg_write(R[k],0x11110000+k)
    mu.reg_write(R[0],ret); mu.reg_write(R[1],ctx); mu.reg_write(R[2],args); mu.reg_write(R[3],len(argv))
    # alignment check on every call made from the cave
    def chk_align(uc,addr,size,ud):
        if addr in STUBS.values(): assert uc.reg_read(UC_ARM_REG_SP)%8==0,'SP misaligned at call %x'%addr
    mu.hook_add(UC_HOOK_CODE,chk_align)
    mu.emu_start(handler,LR,count=2000)
    out={'r0':mu.reg_read(R[0]),'sp':mu.reg_read(UC_ARM_REG_SP),'saved':[mu.reg_read(R[k]) for k in range(4,12)],'log':log}
    assert out['sp']==SP,'SP not restored'
    assert out['saved']==[0x11110000+k for k in range(4,12)],'callee-saved regs clobbered'
    assert out['r0']==1,'handler must return 1'
    return out,handler,(ret,ctx,args,SP,LR)
def rets(o): return [x[1] for x in o['log'] if x[0]=='ret']
if __name__=='__main__':
    ok=True
    for variant,minrank in (('rankD',1),('always_on',0)):
        code=open(sys.argv[1]+f'/code_{variant}.bin','rb').read()
        def T(desc,argv,world,expect):
            global ok
            o,h,(ret,ctx,args,SP,LR)=run(code,argv,world)
            if expect=='stock':
                st=[x for x in o['log'] if x[0]=='stock']
                good=len(st)==1 and st[0][1]==(ret,ctx,args,len(argv)) and st[0][2]==SP and st[0][3]==LR and not rets(o)
            else: good=rets(o)==[expect] and not [x for x in o['log'] if x[0]=='stock']
            ok&=good; print(f'  [{"PASS" if good else "FAIL"}] {variant:9s} {desc:44s} -> {rets(o) or [x[0] for x in o["log"]]}')
        print(f'{variant}: handler @ {hex(run(code,[1],{})[1])}')
        T('argc=1 (stock call)',[7],{},'stock')
        T('argc=2, 2nd arg not magic',[7,3],{},'stock')
        T('argc=2, 2nd arg MAGIC+4',[7,MAGIC+4],{},'stock')
        T('argc=2, 2nd arg MAGIC-1',[7,MAGIC-1],{},'stock')
        T('argc=3 magic (extra arg ignored)',[7,MAGIC,99],{},13)
        T('food type, meat(13), rank D',[7,MAGIC],{'rank':1},13)
        T('cell x  meat -> col 0',[7,MAGIC+1],{'rank':1},0)
        T('cell y  meat -> row 5*32',[7,MAGIC+2],{'rank':1},160)
        T('rank E (0)',[7,MAGIC],{'rank':0},0 if minrank else 13)
        T('rank S (5)',[7,MAGIC],{'rank':5},13)
        T('rice balls (1) cell x=4*32',[6,MAGIC+1],{'food':1},128)
        T('rice balls (1) type',[6,MAGIC],{'food':1},1)
        T('seafood (14) cell x',[11,MAGIC+1],{'food':14},128)
        T('seafood (14) cell y',[11,MAGIC+2],{'food':14},160)
        T('milk (4) cell y',[8,MAGIC+2],{'food':4},64)
        for ft,(cx,cy) in {1:(128,0),2:(0,32),3:(128,32),4:(0,64),5:(128,64),6:(0,96),8:(128,96),10:(0,128),12:(128,128),13:(0,160),14:(128,160)}.items():
            T(f'all 11: type {ft} -> type',[9,MAGIC],{'food':ft},ft)
            T(f'all 11: type {ft} -> cell x {cx}',[9,MAGIC+1],{'food':ft},cx)
            T(f'all 11: type {ft} -> cell y {cy}',[9,MAGIC+2],{'food':ft},cy)
        T('food type 0 (none)',[7,MAGIC],{'food':0},0)
        T('food type 7 (no category)',[7,MAGIC],{'food':7},0)
        T('food type 200 (garbage)',[7,MAGIC+1],{'food':200},0)
        T('unit idx 12 (out of range)',[12,MAGIC],{},0)
        T('unit idx -1',[-1,MAGIC],{},0)
        T('battle mgr null',[7,MAGIC],{'mgr':False},0)
        T('battle data null',[7,MAGIC],{'bdata':False},0)
        T('no base info',[7,MAGIC],{'nobase':True},0)
        T('no yokai info',[7,MAGIC],{'noinfo':True},0)
        # Mode 3: Medallium befriended indicator (YW3-style, never Watch-Rank gated)
        T('befriended=True (rank D)',[7,MAGIC+3],{'befriended':True,'rank':1},1)
        T('befriended=False (rank D)',[7,MAGIC+3],{'befriended':False,'rank':1},0)
        T('befriended=True (rank E, not gated)',[7,MAGIC+3],{'befriended':True,'rank':0},1)
        T('befriended=True (food=0 none)',[7,MAGIC+3],{'befriended':True,'food':0},1)
        T('befriended=True (flagdata null)',[7,MAGIC+3],{'befriended':True,'flagdata':False},0)
        T('befriended=True (charabase null)',[7,MAGIC+3],{'befriended':True,'charabase':False},0)
        T('befriended=True (nobase)',[7,MAGIC+3],{'befriended':True,'nobase':True},0)
        T('befriended=True (unit idx 12)',[12,MAGIC+3],{'befriended':True},0)
        T('befriended=True (unit idx -1)',[-1,MAGIC+3],{'befriended':True},0)
        T('befriended=True (mgr null)',[7,MAGIC+3],{'befriended':True,'mgr':False},0)
        T('befriended=True (bdata null)',[7,MAGIC+3],{'befriended':True,'bdata':False},0)
        o,_,_=run(code,[9,MAGIC],{}); u=[x[1] for x in o['log'] if x[0]=='unit']
        good=u==[9]; ok&=good; print(f'  [{"PASS" if good else "FAIL"}] {variant:9s} reads unit 9 charaId (stride 0x2C8, +0x1A0) -> {u}')
    print('ALL PASS' if ok else 'FAILURES'); sys.exit(0 if ok else 1)

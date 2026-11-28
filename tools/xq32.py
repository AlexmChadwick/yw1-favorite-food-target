import os,sys,struct,zlib
sys.path.insert(0,os.path.dirname(os.path.abspath(__file__)))
import level5_compress as L
class XQ:
    def __init__(s,path):
        d=open(path,'rb').read(); s.raw=d
        h=struct.unpack_from('<4s10H',d,0); s.h=h
        s.funcs_b=L.decompress(d[h[2]*4:]); s.jumps_b=L.decompress(d[h[3]*4:])
        s.ins_b=L.decompress(d[h[5]*4:]); s.args_b=L.decompress(d[h[7]*4:]); s.strs=L.decompress(d[h[10]*4:])
        s.funcs=[struct.unpack_from('<IIHHHHHHI',s.funcs_b,i*24) for i in range(h[1])]
        s.jumps=[struct.unpack_from('<III',s.jumps_b,i*12) for i in range(h[4])]
        s.ins=[struct.unpack_from('<HHHHI',s.ins_b,i*12) for i in range(h[6])]
        s.args=[struct.unpack_from('<Ii',s.args_b,i*8) for i in range(h[8])]
        s.crcmap={}
        for o in range(len(s.strs)):
            if o==0 or s.strs[o-1]==0:
                e=s.strs.find(b'\0',o); st=s.strs[o:e]
                s.crcmap[zlib.crc32(st)]=st.decode('latin1')
    def str(s,o):
        e=s.strs.find(b'\0',o); return s.strs[o:e].decode('latin1')
    def fmtarg(s,t,v):
        if t in (24,25): return repr(s.str(v))
        if t==3: return '%gf'%struct.unpack('<f',struct.pack('<i',v))[0]
        if t==4: return 'v%d'%v
        if t==1: return '%d'%v
        if t==2: 
            return 'h:%08X'%(v&0xffffffff)+('('+s.crcmap[v&0xffffffff]+')' if (v&0xffffffff) in s.crcmap else '')
        return 't%d:%d'%(t,v)
    def dump_func(s,i,out=sys.stdout):
        f=s.funcs[i]
        print(f'FUNC {i} {s.str(f[0])} ins[{f[2]}:{f[3]}] jumps[{f[4]}+{f[5]}] locals={f[6]} objs={f[7]} params={f[8]}',file=out)
        labels={}
        for j in range(f[4],f[4]+f[5]):
            labels.setdefault(s.jumps[j][2],[]).append(s.str(s.jumps[j][0]))
        for k in range(f[2],f[3]):
            if k in labels: print('  '+','.join(labels[k])+':',file=out)
            ao,ac,rp,ty,z=s.ins[k]
            a=[s.fmtarg(*s.args[ao+x]) for x in range(ac)]
            print(f'    {k:5d} op{ty:<4d} ret={rp:<5d} '+', '.join(a),file=out)
if __name__=='__main__':
    x=XQ(sys.argv[1])
    if len(sys.argv)>2 and sys.argv[2]=='list':
        for i,f in enumerate(x.funcs): print(i,x.str(f[0]),f[2],f[3])
    else:
        for i in range(len(x.funcs)):
            if len(sys.argv)<3 or any(p in x.str(x.funcs[i][0]) for p in sys.argv[2:]): x.dump_func(i)

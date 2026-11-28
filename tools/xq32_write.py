"""XQ32 (Level-5 script) editor: load -> edit instruction lists per function -> serialize."""
import os,struct,sys,zlib
sys.path.insert(0,os.path.dirname(os.path.abspath(__file__)))
import level5_compress as L, lz10
F_ARG={'int':1,'hash':2,'float':3,'var':4,'str':24}
class XQW:
    def __init__(s,path):
        d=open(path,'rb').read(); h=struct.unpack_from('<4s10H',d,0); s.h=list(h)
        dec=lambda i: L.decompress(d[h[i]*4:])
        fb,jb,ib,ab,s.strs=dec(2),dec(3),dec(5),dec(7),bytearray(dec(10))
        s.globals=h[9]
        s.funcs=[list(struct.unpack_from('<IIHHHHHHI',fb,i*24)) for i in range(h[1])]
        jumps=[struct.unpack_from('<III',jb,i*12) for i in range(h[4])]
        ins=[struct.unpack_from('<HHHHI',ib,i*12) for i in range(h[6])]
        args=[struct.unpack_from('<Ii',ab,i*8) for i in range(h[8])]
        # explode into per-function structures
        s.fn=[]
        for f in s.funcs:
            body=[[op,ret,[args[ao+k] for k in range(ac)]] for (ao,ac,ret,op,z) in ins[f[2]:f[3]]]
            labs=[[j[0],j[1],j[2]-f[2]] for j in jumps[f[4]:f[4]+f[5]]]
            s.fn.append({'name':s.cstr(f[0]),'meta':f,'body':body,'labels':labs})
        s.raw_tables=(fb,jb,ib,ab,bytes(s.strs))
    def cstr(s,o):
        e=s.strs.find(b'\0',o); return s.strs[o:e].decode('latin1')
    def add_str(s,t):
        b=t.encode('latin1')+b'\0'
        o=s.strs.find(b'\0'+b)
        if o>=0: return o+1
        o=len(s.strs); s.strs+=b; return o
    def func(s,name):
        return next(f for f in s.fn if f['name']==name)
    def insert(s,fname,pos,instrs,labels=(),label_at_pos_moves=False):
        """Insert instrs before local index pos. Labels at index > pos shift; labels == pos
        stay on pos (i.e. now point at the first inserted instruction) unless label_at_pos_moves.
        labels: [(name, local_index_relative_to_insert_start)]"""
        f=s.func(fname); n=len(instrs)
        for l in f['labels']:
            if l[2]>pos or (l[2]==pos and label_at_pos_moves): l[2]+=n
        f['body'][pos:pos]=instrs
        for nm,rel in labels:
            no=s.add_str(nm); crc=zlib.crc32(nm.encode())
            assert all(l[1]!=crc for l in f['labels']),nm
            f['labels'].append([no,crc,pos+rel])
        f['labels'].sort(key=lambda l:l[1])
    def serialize(s):
        fb=bytearray(); jb=bytearray(); ib=bytearray(); ab=bytearray()
        ni=nj=na=0
        metas={}
        for f in sorted(s.fn,key=lambda f:(f['meta'][2],f['meta'][3])):   # source (instruction) order
            m=list(f['meta']); m[2]=ni
            for op,ret,a in f['body']:
                ib+=struct.pack('<HHHHI',na,len(a),ret,op,0)
                for t,v in a: ab+=struct.pack('<Ii',t,v); na+=1
                ni+=1
            m[3]=ni; metas[id(f)]=m
        for f in sorted(s.fn,key=lambda f:(f['meta'][4],f['meta'][5])):   # original jump-table order
            m=metas[id(f)]; m[4]=nj; m[5]=len(f['labels'])
            for l in f['labels']: jb+=struct.pack('<III',l[0],l[1],m[2]+l[2])
            nj+=len(f['labels'])
        for f in s.fn: fb+=struct.pack('<IIHHHHHHI',*metas[id(f)])   # crc-sorted func table
        assert na<65536 and ni<65536
        secs=[lz10.compress_optimal(bytes(x)) for x in (fb,jb,ib,ab,bytes(s.strs))]
        off=0x20; offs=[]
        for c in secs: offs.append(off); off+=len(c)
        assert off//4<65536
        hdr=struct.pack('<4s10H',b'XQ32',len(s.fn),offs[0]//4,offs[1]//4,nj,offs[2]//4,ni,offs[3]//4,na,s.globals,offs[4]//4)
        out=hdr+b'\0'*(0x20-len(hdr))+b''.join(secs)
        return out,(bytes(fb),bytes(jb),bytes(ib),bytes(ab),bytes(s.strs))
# instruction builders
def I(op,ret,*a): return [op,ret,list(a)]
def V(n): return (4,n)
def N(n): return (1,n&0xffffffff if n>=0 else n)
def Fl(x): return (3,struct.unpack('<i',struct.pack('<f',x))[0])
def H(name): v=zlib.crc32(name.encode()); return (2,struct.unpack('<i',struct.pack('<I',v))[0])
def Hx(v): return (2,struct.unpack('<i',struct.pack('<I',v))[0])

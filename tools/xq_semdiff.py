"""Semantic diff of two XQ32 files: per function, compare instruction streams with labels
resolved to names and instruction indices made function-relative."""
import os,sys,zlib;sys.path.insert(0,os.path.dirname(os.path.abspath(__file__)))
from xq32 import XQ
def norm(x):
    out={}
    for f in x.funcs:
        name=x.str(f[0]); labs={}
        for j in range(f[4],f[4]+f[5]):
            jj=x.jumps[j]; assert zlib.crc32(x.str(jj[0]).encode())==jj[1]; assert f[2]<=jj[2]<=f[3],(name,jj)
            labs.setdefault(jj[2]-f[2],[]).append(x.str(jj[0]))
        lines=[]
        for k in range(f[2],f[3]):
            if k-f[2] in labs: lines.append('LABEL '+','.join(sorted(labs[k-f[2]])))
            ao,ac,rp,ty,z=x.ins[k]; lines.append(f'op{ty} ret={rp} '+', '.join(x.fmtarg(*x.args[ao+i]) for i in range(ac)))
        if f[3]-f[2] in labs: lines.append('LABEL(end) '+','.join(labs[f[3]-f[2]]))
        out[name]=(f[1],f[6],f[7],f[8],lines)
    return out,[f[1] for f in x.funcs]
a,ao=norm(XQ(sys.argv[1])); b,bo=norm(XQ(sys.argv[2]))
assert ao==bo and ao==sorted(ao), 'function table order/crc changed'
assert set(a)==set(b)
changed=[n for n in a if a[n]!=b[n]]
print('functions:',len(a),'changed:',changed)
for n in changed:
    print('meta stock',a[n][:4],'patched',b[n][:4])

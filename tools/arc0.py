"""Level-5 ARC0 (.fa) reader + single-file replacer."""
import os,struct,sys,zlib
sys.path.insert(0,os.path.dirname(os.path.abspath(__file__)))
import level5_compress as L
HDR='<4s5i2hi10I'
class Arc0:
    def __init__(s,path):
        s.path=path; f=open(path,'rb'); s.f=f
        s.hdrraw=f.read(0x48); h=struct.unpack(HDR,s.hdrraw); s.h=list(h)
        _,s.dE,s.dH,s.fE,s.nO,s.dO,s.dEc,s.dHc,s.fEc=h[:9]
        f.seek(0); s.pre=f.read(s.dO)
        s.dirs=[struct.unpack_from('<IhhHhii',L.decompress(s.pre[s.dE:]),i*20) for i in range(s.dEc)]
        fb=L.decompress(s.pre[s.fE:]); s.fileraw=fb
        s.files=[list(struct.unpack_from('<IIII',fb,i*16)) for i in range(s.fEc)]
        s.names=L.decompress(s.pre[s.nO:])
    def cstr(s,o):
        e=s.names.find(b'\0',o); return s.names[o:e].decode('latin1')
    def listing(s):
        out=[]
        for (crc,fdi,dc,ffi,fc,fno,dno) in s.dirs:
            dn=s.cstr(dno)
            for k in range(ffi,ffi+fc):
                fe=s.files[k]; out.append((k,dn+s.cstr(fno+fe[1]),fe[2],fe[3]))
        return out
    def read(s,idx):
        fe=s.files[idx]; s.f.seek(s.dO+fe[2]); return s.f.read(fe[3])
if __name__=='__main__':
    a=Arc0(sys.argv[1])
    for k,n,o,sz in a.listing():
        if len(sys.argv)<3 or sys.argv[2] in n: print(k,n,hex(o),sz)

def replace_file(src_path, dst_path, inner_name, new_data):
    """Write a copy of the archive with one file's contents replaced. The new data is
    appended (4-byte aligned) after the last file; only that file's FileEntry (offset,size)
    changes. The FileEntry table is re-compressed with LZ10 and written in place if it
    fits its original slot, otherwise the following tables/data are shifted and the
    header offsets updated. Decompressed table sizes never change."""
    import lz10, shutil, os
    a=Arc0(src_path)
    idx=[k for k,n,o,sz in a.listing() if n==inner_name]; assert len(idx)==1,idx; idx=idx[0]
    total=os.path.getsize(src_path); data_len=total-a.dO
    end=max(f[2]+f[3] for f in a.files); new_off=(max(end,data_len)+3)&~3
    old_off,old_size=a.files[idx][2],a.files[idx][3]
    inplace=len(new_data)<=old_size
    if inplace: new_off=old_off           # overwrite in place, archive size unchanged
    files=[list(f) for f in a.files]; files[idx][2]=new_off; files[idx][3]=len(new_data)
    fe_raw=b''.join(struct.pack('<IIII',*f) for f in files); assert len(fe_raw)==len(a.fileraw)
    fe_c=lz10.compress(fe_raw)
    if len(fe_c)>a.nO-a.fE: fe_c=lz10.compress_optimal(fe_raw)
    assert L.decompress(fe_c)==fe_raw
    slot=a.nO-a.fE
    h=list(a.h); pre=bytearray(a.pre)
    if len(fe_c)<=slot:
        pre[a.fE:a.nO]=fe_c+b'\0'*(slot-len(fe_c))
    else:
        grow=(len(fe_c)-slot+3)&~3
        pre=bytearray(pre[:a.fE]+fe_c+b'\0'*(slot+grow-len(fe_c))+pre[a.nO:])
        h[4]+=grow; h[5]+=grow
        pre[:0x48]=struct.pack(HDR,*h)
    if inplace:
        assert len(fe_c)<=slot
        shutil.copyfile(src_path,dst_path)
        with open(dst_path,'r+b') as o:
            o.seek(0); o.write(pre)
            o.seek(a.dO+old_off); o.write(new_data+bytes(old_size-len(new_data)))
        return idx,new_off,len(fe_c),slot
    with open(dst_path,'wb') as o:
        o.write(pre)
        with open(src_path,'rb') as i:
            i.seek(a.dO); shutil.copyfileobj(i,o,1<<22)
        o.write(b"\0"*(len(pre)+new_off-o.tell()))
        assert o.tell()==len(pre)+new_off,(o.tell(),len(pre),new_off)
        o.write(new_data)
        while o.tell()%4: o.write(b'\0')
    return idx,new_off,len(fe_c),slot

def rebuild(src_path, dst_path, replace=None, add=None):
    """Write a copy of the archive with files replaced and/or NEW files added.
    replace: {inner_name: data}  - overwritten in place when it fits, else appended.
    add:     {inner_name: data}  - the directory must already exist. The FileEntry is
             inserted at its crc32-sorted slot inside that directory (the game bisects by
             crc), the file name is appended to the name table, every directory whose
             firstFileIndex is at/after the slot is bumped, and fileEntryCount/fileCount and
             the table-size word follow. Existing file data is copied byte for byte; new data
             is appended 4-byte aligned. Dir-hash table bytes are kept verbatim; the other
             tables are re-compressed with LZ10 (Level-5 method 1, accepted by the game)."""
    import lz10, shutil
    replace=replace or {}; add=add or {}
    a=Arc0(src_path)
    dirs=[list(d) for d in a.dirs]; files=[list(f) for f in a.files]; names=bytearray(a.names)
    total=a.f.seek(0,2); data_len=total-a.dO
    appended=[]                                   # (fileentry ref, data)
    end=(max(max(f[2]+f[3] for f in files),data_len)+3)&~3
    lst={n:k for k,n,o,sz in a.listing()}
    inplace=[]
    for name,data in replace.items():
        k=lst[name]
        if len(data)<=files[k][3]: inplace.append((files[k][2],files[k][3],data)); files[k][3]=len(data)
        else: appended.append((files[k],data))
    for name,data in add.items():
        assert name not in lst, name
        dn,fn=name.rsplit('/',1); dn+='/'
        di=[i for i,d in enumerate(dirs) if a.cstr(d[6])==dn]; assert len(di)==1,(dn,di); di=di[0]
        d=dirs[di]; crc=zlib.crc32(fn.encode('latin1'))
        cur=[files[k][0] for k in range(d[3],d[3]+d[4])]; assert crc not in cur
        pos=d[3]+sum(1 for c in cur if c<crc)
        noff=len(names)-d[5]; names+=fn.encode('latin1')+b'\0'
        fe=[crc,noff,0,len(data)]; files.insert(pos,fe)
        for j,e in enumerate(dirs):
            if j!=di and e[3]>=pos: e[3]+=1
        d[4]+=1; appended.append((fe,data))
    off=end
    for fe,data in appended:
        fe[2]=off; off=(off+len(data)+3)&~3
    al=lambda n:(n+3)&~3
    de_raw=b''.join(struct.pack('<IhhHhii',*d) for d in dirs)
    fe_raw=b''.join(struct.pack('<IIII',*f) for f in files)
    dh_c=a.pre[a.dH:a.fE]
    de_c,fe_c,nm_c=(lz10.compress(x) for x in (de_raw,fe_raw,bytes(names)))
    assert L.decompress(de_c)==de_raw and L.decompress(fe_c)==fe_raw and L.decompress(nm_c)==bytes(names)
    h=list(a.h)
    h[1]=0x48; h[2]=al(h[1]+len(de_c)); h[3]=h[2]+len(dh_c); assert h[3]%4==0
    h[4]=al(h[3]+len(fe_c)); h[5]=al(h[4]+len(nm_c))
    h[8]=len(files); h[16]=len(files)
    h[9]=a.h[9]+(al(len(fe_raw))+al(len(names)))-(al(len(a.fileraw))+al(len(a.names)))
    pre=bytearray(h[5])
    pre[0:0x48]=struct.pack(HDR,*h); pre[h[1]:h[1]+len(de_c)]=de_c; pre[h[2]:h[3]]=dh_c
    pre[h[3]:h[3]+len(fe_c)]=fe_c; pre[h[4]:h[4]+len(nm_c)]=nm_c
    with open(dst_path,'wb') as o:
        o.write(pre)
        a.f.seek(a.dO); shutil.copyfileobj(a.f,o,1<<22)
        for doff,dsz,data in inplace:
            o.seek(h[5]+doff); o.write(data+bytes(dsz-len(data)))
        o.seek(0,2); o.write(b'\0'*(h[5]+end-o.tell()))
        for fe,data in appended:
            assert o.tell()==h[5]+fe[2]; o.write(data)
            while o.tell()%4: o.write(b'\0')
    return h

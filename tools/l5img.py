"""Level-5 3DS XPCK (.xa/.xc) unpacker and IMGC (.xi) -> PNG decoder."""
import struct,sys,os
sys.path.insert(0,os.path.dirname(__file__))
import level5_compress as L
import numpy as np
from PIL import Image

def xpck(data):
    assert data[:4]==b'XPCK'
    fc=data[4]|((data[5]&0xF)<<8)
    io,no,do,isz,nsz=[x<<2 for x in struct.unpack_from('<5H',data,6)]
    names=L.decompress(data[no:no+nsz])
    out=[]
    for i in range(fc):
        h,noff,olo,slo,oz,sz=struct.unpack_from('<IHHHBB',data,io+i*12)
        off=((oz<<16)|olo)<<2; size=(sz<<16)|slo
        e=names.find(b'\0',noff); nm=names[noff:e].decode('latin1')
        out.append((nm,h,data[do+off:do+off+size]))
    return out

Z=[0]*64
for i in range(64):
    x=y=0
    for b in range(3):
        x|=((i>>(2*b))&1)<<b; y|=((i>>(2*b+1))&1)<<b
    Z[i]=(x,y)

def _etc1_block(lo,hi):
    # 3DS stores the 64-bit block little-endian: hi word = colors/flags, lo = pixel indices
    tbl=[[2,8,-2,-8],[5,17,-5,-17],[9,29,-9,-29],[13,42,-13,-42],[18,60,-18,-60],[24,80,-24,-80],[33,106,-33,-106],[47,183,-47,-183]]
    diff=(hi>>1)&1; flip=hi&1
    t1=(hi>>5)&7; t2=(hi>>2)&7
    if diff:
        def c5(v): return (v<<3)|(v>>2)
        r1=(hi>>27)&31; g1=(hi>>19)&31; b1=(hi>>11)&31
        def s3(v): return v-8 if v&4 else v
        r2=r1+s3((hi>>24)&7); g2=g1+s3((hi>>16)&7); b2=b1+s3((hi>>8)&7)
        C1=(c5(r1),c5(g1),c5(b1)); C2=(c5(r2&31),c5(g2&31),c5(b2&31))
    else:
        c4=lambda v:(v<<4)|v
        C1=(c4((hi>>28)&15),c4((hi>>20)&15),c4((hi>>12)&15)); C2=(c4((hi>>24)&15),c4((hi>>16)&15),c4((hi>>8)&15))
    px=np.zeros((4,4,3),np.uint8)
    for x in range(4):
        for y in range(4):
            i=x*4+y
            sub=(y>=2) if flip else (x>=2)
            C=C2 if sub else C1; t=tbl[t2 if sub else t1]
            idx=((lo>>i)&1)|(((lo>>(i+16))&1)<<1)
            m=[0,1,2,3][idx]; d=[t[0],t[1],t[2],t[3]][[0,1,2,3][idx]]
            # idx mapping: msb,lsb -> 0:+small 1:+large 2:-small 3:-large
            d={0:t[0],1:t[1],2:t[2],3:t[3]}[idx]
            px[y,x]=[max(0,min(255,c+d)) for c in C]
    return px

def imgc(data):
    assert data[:4]==b'IMGC'
    fmt=data[0xA]; w,h=struct.unpack_from('<HH',data,0x10)
    to=struct.unpack_from('<I',data,0x1C)[0]
    ts,tsp,ds=struct.unpack_from('<III',data,0x34)
    tbl=L.decompress(data[to:to+ts]); img=L.decompress(data[to+tsp:to+tsp+ds])
    if tbl[:2]==b'\x53\x04': ent=struct.unpack_from('<%dI'%((len(tbl)-8)//4),tbl,8); blank=0xFFFFFFFF
    else: ent=struct.unpack_from('<%dH'%(len(tbl)//2),tbl); blank=0xFFFF
    bpt={0:256,1:128,2:128,3:192,4:128,0xB:128,0xC:64,0xD:64,0xE:32,0xF:64,0x10:32,0x1B:32,0x1C:64}[fmt]
    tw=(w+7)//8; th=(h+7)//8
    out=np.zeros((tw*8,th*8,4),np.uint8)
    for ti,e in enumerate(ent):
        if ti>=tw*th: break
        tx,ty=ti%tw,ti//tw
        if e==blank: continue
        t=img[e*bpt:(e+1)*bpt]
        tile=np.zeros((8,8,4),np.uint8)
        if fmt in(0x1B,0x1C):
            k=0
            for by in range(2):
                for bx in range(2):
                    if fmt==0x1C:
                        a=int.from_bytes(t[k:k+8],'little'); k+=8
                    lo,hi=struct.unpack_from('<II',t,k); k+=8
                    px=_etc1_block(lo,hi)
                    tile[by*4:by*4+4,bx*4:bx*4+4,:3]=px
                    if fmt==0x1C:
                        for x in range(4):
                            for y in range(4):
                                v=(a>>((x*4+y)*4))&15; tile[by*4+y,bx*4+x,3]=v*17
                    else: tile[by*4:by*4+4,bx*4:bx*4+4,3]=255
        else:
            for i in range(64):
                x,y=Z[i]
                if fmt==0: a,b,g,r=t[i*4:i*4+4]; p=(r,g,b,a)
                elif fmt==1: v=t[i*2]|(t[i*2+1]<<8); p=(((v>>12)&15)*17,((v>>8)&15)*17,((v>>4)&15)*17,(v&15)*17)
                elif fmt==2: v=t[i*2]|(t[i*2+1]<<8); p=(((v>>11)&31)*255//31,((v>>6)&31)*255//31,((v>>1)&31)*255//31,255 if v&1 else 0)
                elif fmt==3: b,g,r=t[i*3:i*3+3]; p=(r,g,b,255)
                elif fmt==4: v=t[i*2]|(t[i*2+1]<<8); p=(((v>>11)&31)*255//31,((v>>5)&63)*255//63,(v&31)*255//31,255)
                elif fmt==0xB: a,l=t[i*2],t[i*2+1]; p=(l,l,l,a)
                elif fmt==0xC: v=t[i]; p=((v>>4)*17,)*3+((v&15)*17,)
                elif fmt==0xD: l=t[i]; p=(l,l,l,255)
                elif fmt==0xE: v=(t[i//2]>>((i&1)*4))&15; p=(v*17,)*3+(255,)
                elif fmt==0xF: p=(255,255,255,t[i])
                elif fmt==0x10: v=(t[i//2]>>((i&1)*4))&15; p=(255,255,255,v*17)
                tile[y,x]=p
        out[tx*8:tx*8+8,ty*8:ty*8+8]=tile
    # tiles were placed column-major; the decoded picture is transposed (x<->y)
    out=np.ascontiguousarray(out.transpose(1,0,2))
    return Image.fromarray(out[:h,:w],'RGBA'),fmt

if __name__=='__main__':
    src,dst=sys.argv[1],sys.argv[2]; os.makedirs(dst,exist_ok=True)
    for nm,h,d in xpck(open(src,'rb').read()):
        p=os.path.join(dst,nm or '%08x'%h); open(p,'wb').write(d)
        if d[:4]==b'IMGC':
            im,fmt=imgc(d); im.save(p+'.png'); print(nm,'IMGC fmt',hex(fmt),im.size)

def imgc_encode_rgba8(im):
    """Encode a PIL RGBA image (power-of-two sides) as a YW1-style IMGC (format 0 RGBA8888),
    the exact inverse of imgc(): identical 8x8 tiles are de-duplicated through the tile table,
    and both tables are LZ10-compressed (Level-5 method 1), as in the stock files."""
    import lz10
    w,h=im.size; assert w&(w-1)==0 and h&(h-1)==0 and w>=8 and h>=8
    a=np.array(im.convert('RGBA'))
    tw,th=w//8,h//8
    tiles=[]; index={}; table=[]
    for ti in range(tw*th):
        tx,ty=ti%tw,ti//tw
        b=bytearray(256)
        for i in range(64):
            xx,yy=Z[i]
            r,g,bb,al=a[ty*8+xx, tx*8+yy]          # inverse of the transposed placement in imgc()
            b[i*4:i*4+4]=bytes((al,bb,g,r))
        b=bytes(b)
        if b not in index: index[b]=len(tiles); tiles.append(b)
        table.append(index[b])
    assert len(tiles)<0xFFFF
    traw=struct.pack('<%dH'%len(table),*table); draw=b''.join(tiles)
    tc=lz10.compress(traw); dc=lz10.compress(draw)
    assert L.decompress(tc)==traw and L.decompress(dc)==draw
    tpad=(len(tc)+3)&~3
    hdr=bytearray(0x48)
    hdr[0:4]=b'IMGC'; hdr[4:8]=b'00\0\0'
    struct.pack_into('<H',hdr,8,0x30); hdr[0xA]=0; hdr[0xB]=1; hdr[0xC]=1; hdr[0xD]=0x20
    struct.pack_into('<HHH',hdr,0xE,256,w,h)
    struct.pack_into('<IIII',hdr,0x14,0x30,0x00010030,0x48,3)
    struct.pack_into('<III',hdr,0x34,len(tc),tpad,len(dc))
    return bytes(hdr)+tc+b'\0'*(tpad-len(tc))+dc

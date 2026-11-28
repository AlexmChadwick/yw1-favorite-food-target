"""Level-5 LZ10 compressor (method 1), the exact inverse of level5_compress._lz10."""
import struct
def compress(src: bytes) -> bytes:
    n=len(src); out=bytearray(struct.pack('<I',(n<<3)|1))
    heads={}; i=0
    while i<n:
        flag_pos=len(out); out.append(0); flags=0
        for bit in range(8):
            if i>=n: break
            best_len=0; best_d=0
            if i+3<=n:
                key=src[i:i+3]
                for p in reversed(heads.get(key,())):
                    d=i-p
                    if d>4096: break
                    l=3; m=min(18,n-i)
                    while l<m and src[p+l]==src[i+l]: l+=1
                    if l>best_len: best_len,best_d=l,d
                    if l==18: break
            if best_len>=3:
                out.append(((best_len-3)<<4)|((best_d-1)>>8)); out.append((best_d-1)&0xFF)
                flags|=0x80>>bit; adv=best_len
            else:
                out.append(src[i]); adv=1
            for k in range(i,min(i+adv,n-2)):
                lst=heads.setdefault(src[k:k+3],[]); lst.append(k)
                if len(lst)>256: del lst[:128]
            i+=adv
        out[flag_pos]=flags
    while len(out)%4: out.append(0)
    return bytes(out)

def compress_optimal(src: bytes, chain=4096) -> bytes:
    """Optimal-parse LZ10 (min bits: literal 9, match 17) - same format as compress()."""
    n=len(src); best=[(0,0)]*n; heads={}
    for i in range(n):
        if i+3<=n:
            key=src[i:i+3]; bl=0; bd=0
            for p in reversed(heads.get(key,())):
                d=i-p
                if d>4096: break
                l=3; m=min(18,n-i)
                while l<m and src[p+l]==src[i+l]: l+=1
                if l>bl: bl,bd=l,d
                if l==18: break
            best[i]=(bl,bd)
            lst=heads.setdefault(key,[]); lst.append(i)
            if len(lst)>chain: del lst[:chain//2]
    cost=[0]*(n+1); choice=[0]*n
    for i in range(n-1,-1,-1):
        c=9+cost[i+1]; ch=1; bl,bd=best[i]
        for l in range(3,bl+1):
            v=17+cost[i+l]
            if v<c: c=v; ch=l
        cost[i]=c; choice[i]=ch
    out=bytearray(struct.pack('<I',(n<<3)|1)); i=0
    while i<n:
        fp=len(out); out.append(0); flags=0
        for bit in range(8):
            if i>=n: break
            l=choice[i]
            if l>=3:
                d=best[i][1]; out.append(((l-3)<<4)|((d-1)>>8)); out.append((d-1)&0xFF); flags|=0x80>>bit; i+=l
            else: out.append(src[i]); i+=1
        out[fp]=flags
    while len(out)%4: out.append(0)
    return bytes(out)

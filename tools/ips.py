"""Minimal IPS writer/applier (no RLE on write; applier supports RLE)."""
import struct
def make(patches):
    out=bytearray(b'PATCH')
    for off,data in sorted(patches):
        for i in range(0,len(data),0xFFFF):
            o=off+i; chunk=data[i:i+0xFFFF]
            assert o<0x1000000 and o!=0x454F46
            out+=o.to_bytes(3,'big')+len(chunk).to_bytes(2,'big')+chunk
    return bytes(out+b'EOF')
def apply(base,ips):
    b=bytearray(base); assert ips[:5]==b'PATCH'; i=5; recs=[]
    while True:
        if ips[i:i+3]==b'EOF' and i+3==len(ips): break
        o=int.from_bytes(ips[i:i+3],'big'); n=int.from_bytes(ips[i+3:i+5],'big'); i+=5
        if n==0:
            r=int.from_bytes(ips[i:i+2],'big'); v=ips[i+2:i+3]*r; i+=3
        else: v=ips[i:i+n]; i+=n
        assert o+len(v)<=len(b),'IPS writes past end of file'
        b[o:o+len(v)]=v; recs.append((o,len(v)))
    return bytes(b),recs

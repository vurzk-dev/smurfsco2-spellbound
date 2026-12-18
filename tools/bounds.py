"""Measure every library symbol: registration offset, pixel size and frame count -> data/bounds.json
The client crops each symbol to its bounds, so the original metadata had to say where the crop sits on the tile."""
import sys,os,json,struct
H=os.path.dirname(os.path.abspath(__file__));sys.path.insert(0,H);import swfabc
class B:
    def __init__(s,d,o=0):s.d=d;s.p=o*8
    def u(s,n):
        v=0
        for _ in range(n):v=v<<1|(s.d[s.p>>3]>>(7-(s.p&7)))&1;s.p+=1
        return v
    def s(s,n):
        v=s.u(n);return v-(1<<n) if n and v>>(n-1) else v
    def rect(s):n=s.u(5);a=[s.s(n) for _ in range(4)];return a[0],a[2],a[1],a[3]
    def matrix(s):
        sx=sy=1.0;r0=r1=0.0
        if s.u(1):n=s.u(5);sx=s.s(n)/65536;sy=s.s(n)/65536
        if s.u(1):n=s.u(5);r0=s.s(n)/65536;r1=s.s(n)/65536
        n=s.u(5);return sx,r0,r1,sy,s.s(n),s.s(n)
def union(a):
    a=[x for x in a if x]
    return (min(x[0] for x in a),min(x[1] for x in a),max(x[2] for x in a),max(x[3] for x in a)) if a else None
def apply(m,r):
    if not r:return None
    P=[(m[0]*x+m[2]*y+m[4],m[1]*x+m[3]*y+m[5]) for x in(r[0],r[2]) for y in(r[1],r[3])]
    return min(p[0] for p in P),min(p[1] for p in P),max(p[0] for p in P),max(p[1] for p in P)
def subtags(d,o):
    while o<len(d):
        h=struct.unpack_from('<H',d,o)[0];o+=2;l=h&63
        if l==63:l=struct.unpack_from('<I',d,o)[0];o+=4
        yield h>>6,d[o:o+l];o+=l
def place(t,d):
    f=d[0];o=1;f2=0
    if t==70:f2=d[1];o=2
    dep=struct.unpack_from('<H',d,o)[0];o+=2;ch=m=None
    if t==70 and (f2&8 or (f2&16 and f&2)):o=d.index(0,o)+1
    if f&2:ch=struct.unpack_from('<H',d,o)[0];o+=2
    if f&4:m=B(d,o).matrix()
    return dep,ch,m
def measure(path):
    shapes={};sprites={};names={}
    for t,d in swfabc.tags(swfabc.body(path)[1]):
        if t in(2,22,32,83,46,84):shapes[struct.unpack_from('<H',d)[0]]=B(d,2).rect()
        elif t==39:sprites[struct.unpack_from('<H',d)[0]]=d
        elif t==76:
            o=2
            for _ in range(struct.unpack_from('<H',d)[0]):
                c=struct.unpack_from('<H',d,o)[0];o+=2;e=d.index(0,o);names[d[o:e].decode()]=c;o=e+1
    memo={}
    def first(c):
        """bounds of a character on its first frame, plus its first child sprite id"""
        if c in shapes:return shapes[c]
        if c not in sprites:return None
        if c in memo:return memo[c]
        memo[c]=None;L={}
        for t,d in subtags(sprites[c],4):
            if t in(26,70):
                dep,ch,m=place(t,d);old=L.get(dep,(None,(1,0,0,1,0,0)));L[dep]=(ch if ch is not None else old[0],m or old[1])
            elif t==1:break
        memo[c]=union([apply(m,first(ch)) for ch,m in L.values() if ch is not None]);return memo[c]
    def seen(c):
        """some animals carry an invisible sheet behind them, as big as the whole picture: the box of the animal without it"""
        L=[]
        for t,d in subtags(sprites[c],4):
            if t in(26,70):
                dep,ch,m=place(t,d)
                if ch is not None:L.append((ch,m or (1,0,0,1,0,0)))
            elif t==1:break
        if len(L)==1 and L[0][0] in sprites:r=seen(L[0][0]);return r and apply(L[0][1],r)
        boxes=[(ch,apply(m,first(ch))) for ch,m in L];whole=first(c)
        rest=[b for ch,b in boxes if not(ch in shapes and b and all(abs(p-q)<2 for p,q in zip(b,whole)))]
        return union(rest) if len(rest)<len(boxes) and len(rest)>2 else None
    def frames(c):
        n=struct.unpack_from('<H',sprites[c],2)[0]
        for t,d in subtags(sprites[c],4):
            if t in(26,70):
                ch=place(t,d)[1]
                if ch in sprites:return struct.unpack_from('<H',sprites[ch],2)[0]
                return n
            if t==1:break
        return n
    out={}
    for n,c in names.items():
        if c in sprites and (r:=first(c)):out[n]=[round(r[0]/20,1),round(r[1]/20,1),round((r[2]-r[0])/20,1),round((r[3]-r[1])/20,1),frames(c)]
        if n in out and n.startswith('Creature_') and not n.endswith('Icon') and (v:=seen(c)):out[n]+=[round((v[0]-r[0])/20,1),round((v[1]-r[1])/20,1),round((v[2]-v[0])/20,1),round((v[3]-v[1])/20,1)]
    return out
if __name__=='__main__':
    R=H+'/..';A=json.load(open(R+'/data/artindex.json',encoding='utf8'));nat=lambda s:[int(x) if x.isdigit() else x for x in __import__('re').split(r'(\d+)',s)]
    cache={};out={};bad=[]
    for n,fs in A.items():
        f=max(fs,key=nat)
        if f.startswith('Sound_'):continue
        if f not in cache:
            p=next(q for r in('Spellbound','sspp') if os.path.exists(q:=f'{R}/extracted/{r}/static/library/{f}'))
            try:cache[f]=measure(p)
            except Exception as e:cache[f]={};bad.append((f,repr(e)))
        if n in cache[f]:out[n]=cache[f][n]
    json.dump(out,open(R+'/data/bounds.json','w',encoding='utf8'));print(len(out),'measured',len(bad),'failed',bad[:5])

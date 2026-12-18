import sys,zlib,lzma,struct,re
def body(p):
    d=open(p,'rb').read()
    if d[:3]==b'CWS': return d[3],zlib.decompress(d[8:])
    if d[:3]==b'ZWS':
        return d[3],lzma.LZMADecompressor(lzma.FORMAT_RAW,filters=[lzma._decode_filter_properties(lzma.FILTER_LZMA1,d[12:17])]).decompress(d[17:])
    return d[3],d[8:]
def tags(b):
    o=(5+4*(b[0]>>3)+7)//8+4
    while o<len(b):
        h=struct.unpack_from('<H',b,o)[0];o+=2;l=h&63
        if l==63:l=struct.unpack_from('<I',b,o)[0];o+=4
        yield h>>6,b[o:o+l];o+=l
class A:
    def __init__(s,d):
        s.d=d;s.o=4;u=s.u
        s.INT=[0]
        for _ in range(max(0,u()-1)):
            v=u()&0xffffffff;s.INT.append(v-(1<<32) if v>>31 else v)
        s.UINT=[0]
        for _ in range(max(0,u()-1)):s.UINT.append(u()&0xffffffff)
        n=max(0,u()-1);s.DBL=[float('nan')]+list(struct.unpack_from('<%dd'%n,d,s.o));s.o+=8*n; s.S=['']
        for _ in range(max(0,u()-1)): n=u();s.S.append(d[s.o:s.o+n].decode('utf8','replace'));s.o+=n
        s.N=[('',0)]
        for _ in range(max(0,u()-1)): k=d[s.o];s.o+=1;s.N.append((s.S[u()],k))
        s.NS=[[]]
        for _ in range(max(0,u()-1)): s.NS.append([u() for _ in range(u())])
        s.M=['*']
        for _ in range(max(0,u()-1)):
            k=d[s.o];s.o+=1
            if k in(7,13): a=s.N[u()][0];n=s.S[u()];s.M.append((a+'.' if a else '')+n)
            elif k in(15,16): s.M.append(s.S[u()])
            elif k in(17,18): s.M.append('rt')
            elif k in(9,14): s.M.append(s.S[u()]);u()
            elif k in(27,28): u();s.M.append('late')
            elif k==29: q=u();s.M.append(('g',q,[u() for _ in range(u())]))
            else: raise Exception(k)
        s.ME=[]
        for _ in range(u()):
            n=u();r=u();P=[u() for _ in range(n)];nm=u();f=d[s.o];s.o+=1
            if f&8:
                for _ in range(u()):u();s.o+=1
            if f&128:
                for _ in range(n):u()
            s.ME.append((r,P))
        s.MD=[]
        for _ in range(u()):
            n=s.S[u()];c=u();K=[u() for _ in range(c)];V=[u() for _ in range(c)];s.MD.append((n,[(s.S[a],s.S[b]) for a,b in zip(K,V)]))
        n=u();s.I=[];s.CI=[];s.SI=[]
        for _ in range(n):
            nm=u();su=u();f=d[s.o];s.o+=1
            if f&8:u()
            for _ in range(u()):u()
            s.CI.append(u());s.I.append((s.m(nm),s.m(su),s.tr()))
        s.C=[]
        for _ in range(n):s.SI.append(u());s.C.append(s.tr())
    def u(s):
        r=0
        for i in range(5):
            b=s.d[s.o];s.o+=1;r|=(b&127)<<7*i
            if b<128:break
        return r
    def m(s,i):
        x=s.M[i]
        return s.m(x[1])+'<'+','.join(s.m(j) for j in x[2])+'>' if isinstance(x,tuple) else x
    def tr(s):
        R=[];u=s.u
        for _ in range(u()):
            n=u();k=s.d[s.o];s.o+=1;t=k&15
            if t in(0,6):
                u();ty=u();v=u()
                if v:s.o+=1
                R.append(('var',s.m(n),s.m(ty)))
            else:
                u();i=u()
                R.append((['','method','get','set','class','func'][t],s.m(n),i))
            if k&64:
                R[-1]+=([s.MD[u()] for _ in range(u())],)
        return R
def load(p):
    v,b=body(p);T=[];L=[]
    for t,d in tags(b):
        T.append((t,len(d)))
        if t==82: L.append(A(d[d.index(b'\0',4)+1:]))
    return v,T,L

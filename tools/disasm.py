"""AVM2 disassembler: python disasm.py file.swf outdir  -> one .txt per class."""
import sys,os,struct,re
sys.path.insert(0,os.path.dirname(os.path.abspath(__file__)))
import swfabc
OPS={}
def op(s,args=''):
    for p in s.split():
        c,n=p.split(':');OPS[int(c,16)]=(n,args)
op('01:bkpt 02:nop 03:throw 07:dxnslate 09:label 1c:pushwith 1d:popscope 1e:nextname 1f:hasnext 20:pushnull 21:pushundefined 23:nextvalue 26:pushtrue 27:pushfalse 28:pushnan 29:pop 2a:dup 2b:swap 30:pushscope 47:returnvoid 48:returnvalue 57:newactivation 64:getglobalscope 70:convert_s 71:esc_xelem 72:esc_xattr 73:convert_i 74:convert_u 75:convert_d 76:convert_b 77:convert_o 78:checkfilter 82:coerce_a 85:coerce_s 87:astypelate 90:negate 91:increment 93:decrement 95:typeof 96:not 97:bitnot a0:add a1:subtract a2:multiply a3:divide a4:modulo a5:lshift a6:rshift a7:urshift a8:bitand a9:bitor aa:bitxor ab:equals ac:strictequals ad:lessthan ae:lessequals af:greaterthan b0:greaterequals b1:instanceof b3:istypelate b4:in c0:increment_i c1:decrement_i c4:negate_i c5:add_i c6:subtract_i c7:multiply_i d0:getlocal0 d1:getlocal1 d2:getlocal2 d3:getlocal3 d4:setlocal0 d5:setlocal1 d6:setlocal2 d7:setlocal3')
op('04:getsuper 05:setsuper 59:getdescendants 5d:findpropstrict 5e:findproperty 60:getlex 61:setproperty 66:getproperty 68:initproperty 6a:deleteproperty 80:coerce 86:astype b2:istype','m')
op('45:callsuper 46:callproperty 4a:constructprop 4c:callproplex 4e:callsupervoid 4f:callpropvoid','mn')
op('06:dxns 2c:pushstring f1:debugfile','s');op('2d:pushint','i');op('2e:pushuint','U');op('2f:pushdouble','d');op('31:pushnamespace','n')
op('08:kill 62:getlocal 63:setlocal 92:inclocal 94:declocal c2:inclocal_i c3:declocal_i 41:call 42:construct 49:constructsuper 53:applytype 55:newobject 56:newarray 5a:newcatch 6c:getslot 6d:setslot 6e:getglobalslot 6f:setglobalslot f0:debugline f2:bkptline 25:pushshort','n')
op('40:newfunction','f');op('58:newclass','c');op('43:callmethod 44:callstatic 32:hasnext2','nn');op('24:pushbyte 65:getscopeobject','b')
op('0c:ifnlt 0d:ifnle 0e:ifngt 0f:ifnge 10:jump 11:iftrue 12:iffalse 13:ifeq 14:ifne 15:iflt 16:ifle 17:ifgt 18:ifge 19:ifstricteq 1a:ifstrictne','j');op('1b:lookupswitch','L');op('ef:debug','D')
def bodies(a):
    u=a.u
    for _ in range(u()):u();a.tr()
    B={}
    for _ in range(u()):
        m=u();[u() for _ in range(4)];n=u();B[m]=a.d[a.o:a.o+n];a.o+=n
        for _ in range(u()):[u() for _ in range(5)]
        a.tr()
    return B
def dis(a,code,ind='    '):
    o=0;R=[];d=code
    def u():
        nonlocal o
        r=0
        for i in range(5):
            b=d[o];o+=1;r|=(b&127)<<7*i
            if b<128:break
        return r
    def s24():
        nonlocal o
        v=d[o]|d[o+1]<<8|d[o+2]<<16;o+=3
        return v-(1<<24) if v>>23 else v
    while o<len(d):
        st=o;c=d[o];o+=1
        if c not in OPS: R.append(f'{ind}{st}: ?? {c:02x}');continue
        n,A=OPS[c];x=[]
        for k in A:
            if k=='m':x.append(a.m(u()))
            elif k=='s':x.append(repr(a.S[u()]))
            elif k=='i':x.append(a.INT[u()])
            elif k=='U':x.append(a.UINT[u()])
            elif k=='d':x.append(a.DBL[u()])
            elif k=='n':x.append(u())
            elif k=='f':x.append(f'm{u()}')
            elif k=='c':x.append(a.I[u()][0])
            elif k=='b':x.append(d[o]);o+=1
            elif k=='j':t=s24();x.append(f'->{o+t}')
            elif k=='L':
                z=[s24()];q=u();z+=[s24() for _ in range(q+1)];x.append([st+t for t in z])
            elif k=='D':o+=1;u();o+=1;u()
        if n.startswith('debug') or n in('label','nop'):continue
        R.append(f'{ind}{st}: {n} '+', '.join(map(str,x)))
    return R
def main(swf,out):
    os.makedirs(out,exist_ok=True)
    for a in swfabc.load(swf)[2]:
        B=bodies(a)
        for i,(n,su,t) in enumerate(a.I):
            L=[f'class {n} extends {su}']
            def meth(i,title,ind='  ',seen=()):
                r,P=a.ME[i];L.append(f'{ind}{title}({", ".join(a.m(p) for p in P)}): {a.m(r)}  #m{i}')
                if i in B:
                    q=dis(a,B[i],ind+'  ');L.extend(q)
                    for z in q:
                        g=re.search(r'newfunction m(\d+)',z)
                        if g and int(g[1]) not in seen: meth(int(g[1]),'closure',ind+'    ',seen+(i,))
            meth(a.CI[i],'constructor');meth(a.SI[i],'static-init')
            for pre,T in(('',t),('static ',a.C[i])):
                for x in T:
                    if x[0] in('method','get','set'):meth(x[2],pre+x[0]+' '+x[1])
                    else:L.append(f'  {pre}{x[0]} {x[1]}: {x[2]}')
            f=re.sub(r'[^\w.]','_',n)[:150]
            open(os.path.join(out,f+'.txt'),'w',encoding='utf8').write('\n'.join(L))
if __name__=='__main__':main(*sys.argv[1:3])

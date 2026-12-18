"""Pseudo-code view of the client. python pseudo.py ClassShortName [method-regex]"""
import sys,os,re,glob
D=os.path.join(os.path.dirname(os.path.abspath(__file__)),'..','disasm','45008')
BIN=dict(add='+',subtract='-',multiply='*',divide='/',modulo='%',equals='==',strictequals='===',lessthan='<',lessequals='<=',greaterthan='>',greaterequals='>=',bitand='&',bitor='|',lshift='<<',rshift='>>',add_i='+',subtract_i='-',multiply_i='*',instanceof=' instanceof ',istypelate=' is ',astypelate=' as ')
BIN['in']=' in '
CMP=dict(ifeq='==',ifne='!=',iflt='<',ifle='<=',ifgt='>',ifge='>=',ifnlt='!<',ifnle='!<=',ifngt='!>',ifnge='!>=',ifstricteq='===',ifstrictne='!==')
sh=lambda n:re.sub(r'^(com\.ubisoft\.\w+|mx|flash|spark|http:[^ ]*builtin)\.([\w.]*\.)?','',n)
def meth(lines):
    S=[];O=[];T=set(int(x) for l in lines for x in re.findall(r'->(\d+)',l)+sum([re.findall(r'\d+',z) for z in re.findall(r'lookupswitch \[(.*)\]',l)],[]))
    pop=lambda:S.pop() if S else '?'
    def args(n):
        r=[pop() for _ in range(n)];return ', '.join(r[::-1])
    for l in lines:
        m=re.match(r'\s*(\d+): (\S+) ?(.*)',l)
        if not m:continue
        at,o,a=int(m[1]),m[2],m[3]
        if at in T:
            if S:O.append('  ~stack '+' ; '.join(S))
            O.append(f' L{at}:')
        e=lambda s:O.append('  '+s)
        if o in('pushscope','popscope','label','kill') or o.startswith(('coerce','convert')):
            if o=='pushscope':pop()
        elif o=='getlocal0':S.append('this')
        elif re.match(r'getlocal\d',o):S.append('v'+o[-1])
        elif o=='getlocal':S.append('v'+a)
        elif re.match(r'setlocal\d',o):e(f'v{o[-1]} = {pop()}')
        elif o=='setlocal':e(f'v{a} = {pop()}')
        elif o in('getlex','findpropstrict','findproperty'):S.append(sh(a) if o=='getlex' else '')
        elif o.startswith('push'):S.append(dict(pushnull='null',pushtrue='true',pushfalse='false',pushnan='NaN',pushundefined='undefined').get(o,a))
        elif o=='getproperty' or o=='getdescendants':
            i='['+pop()+']' if a in('late','') else None;b=pop();S.append(b+i if i else (b+'.' if b else '')+sh(a))
        elif o in('setproperty','initproperty'):
            v=pop();i='['+pop()+']' if a=='late' else None;b=pop();e((b+i if i else (b+'.' if b else '')+sh(a))+' = '+v)
        elif o=='getslot':b=pop();S.append('s'+a)
        elif o=='setslot':v=pop();pop();e(f's{a} = {v}')
        elif o in('getscopeobject','getglobalscope','newactivation','newcatch'):S.append('scope')
        elif o.startswith(('callprop','constructprop','callsuper')):
            n,c=a.rsplit(', ',1);ar=args(int(c));i='['+pop()+']' if n=='late' else None;b=pop()
            x=('new ' if o[1]=='o' else '')+(b+i if i else (b+'.' if b else '')+('super.' if 'super' in o else '')+sh(n))+f'({ar})'
            e(x) if 'void' in o else S.append(x)
        elif o=='constructsuper':args(int(a));pop()
        elif o=='construct':x=args(int(a));S.append(f'new {pop()}({x})')
        elif o=='call':x=args(int(a));pop();S.append(f'{pop()}({x})')
        elif o=='applytype':x=args(int(a));S.append(f'{pop()}<{x}>')
        elif o=='newarray':S.append('['+args(int(a))+']')
        elif o=='newobject':
            r=[pop() for _ in range(2*int(a))][::-1];S.append('{'+', '.join(f'{r[i]}:{r[i+1]}' for i in range(0,len(r),2))+'}')
        elif o=='newfunction':S.append('<fn '+a+'>')
        elif o in BIN:b=pop();x=pop();S.append(f'({x}{BIN[o]}{b})')
        elif o in CMP:b=pop();x=pop();e(f'if({x} {CMP[o]} {b}) goto L{a[2:]}')
        elif o=='iftrue':e(f'if({pop()}) goto L{a[2:]}')
        elif o=='iffalse':e(f'if(!{pop()}) goto L{a[2:]}')
        elif o=='jump':
            e(f'goto L{a[2:]}')
        elif o=='lookupswitch':e(f'switch({pop()}) {a}')
        elif o=='dup':S.append(S[-1] if S else '?')
        elif o=='swap':
            b=pop();x=pop();S+=[b,x]
        elif o=='pop':
            x=pop()
            if '(' in x:e(x)
        elif o=='returnvalue':e('return '+pop())
        elif o=='returnvoid':e('return')
        elif o=='throw':e('throw '+pop())
        elif o=='not':S.append('!'+pop())
        elif o in('increment','increment_i'):S.append(pop()+'+1')
        elif o in('decrement','decrement_i'):S.append(pop()+'-1')
        elif o in('inclocal_i','inclocal'):e(f'v{a}++')
        elif o=='negate':S.append('-'+pop())
        elif o=='typeof':S.append(f'typeof {pop()}')
        elif o=='hasnext2':S.append(f'hasnext({a})')
        elif o in('nextname','nextvalue'):i=pop();S.append(f'{o}({pop()})')
        elif o in('astype','istype'):S.append(f'({pop()} {o[:2]} {sh(a)})')
        else:e(f'{o} {a}')
    if O and O[-1]=='  return':O.pop()
    return O
def show(f,rx):
    P=[];cur=None
    for l in open(f,encoding='utf8'):
        l=l.rstrip('\n')
        if re.match(r'\s*\d+: ',l):cur[1].append(l)
        else:cur=[l,[]];P.append(cur)
    print(re.sub(r'com\.ubisoft\.','',P[0][0]));k=False
    for h,L in P[1:]:
        s=h.strip()
        if not s.startswith('closure'):k=re.search(rx,s) if rx else 'static-init' not in s and not s.startswith(('get ','set ')) or len(L)>14
        if not k or any('propertyChange' in z for z in L) and s.startswith('set '):continue
        print(re.sub(r'com\.ubisoft\.\w+\.([\w]+\.)*','',s))
        for x in meth(L):print(x)
if __name__=='__main__':
    fs=[f for f in glob.glob(D+'/*.txt') if re.search(r'(^|[.\\/])'+sys.argv[1]+r'\.txt$',f)]
    for f in fs:show(f,sys.argv[2] if len(sys.argv)>2 else '')

"""Summarise client errors since the last page load."""
import os,re,collections,sys
t=open(sys.argv[1] if len(sys.argv)>1 else os.path.join(os.path.dirname(os.path.abspath(__file__)),'..','server','server.log'),encoding='utf8').read()
t=t[t.rfind('GET /cdn/Smurfs2.swf'):]
E=re.split(r'\n(?=\d\d:\d\d:\d\d )',t);C=collections.Counter();keep=[]
for e in E:
    if 'Error' in e or 'WARN' in e or '404' in e[:14] or 'UNHANDLED' in e:
        e=re.sub(r'%c|color:.*|^\S+ CLIENT \w+ ','',e);C['\n'.join(x[:200] for x in e.split('\n')[:9])]+=1
for k,v in C.most_common(14):print(f'[{v}x] {k}')
print('AMF:',[e.split('\n')[0][13:90] for e in E if ' AMF ' in e[:14]][-8:],'| 404:',sum(' 404' in e[:14] or e.startswith('404') or re.match(r'\S+ 404',e) is not None for e in E))

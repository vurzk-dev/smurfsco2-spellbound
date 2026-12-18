"""Extract value-object schema (wire name -> type, inheritance) to data/schema.json"""
import sys,os,re,json
sys.path.insert(0,os.path.dirname(os.path.abspath(__file__)));import swfabc
sys.path.insert(0,os.path.join(os.path.dirname(os.path.abspath(__file__)),'..','server'));from paths import GAME
R=os.path.join(os.path.dirname(os.path.abspath(__file__)),'..')
O={}
for a in swfabc.load(GAME+'/Spellbound/main/45008/Smurfs2.swf')[2]:
    for n,su,t in a.I:
        if not re.search(r'\.vo\.|clientvo',n):continue
        F={};al=None
        for x in t:
            if x[0]=='var':
                q=re.sub(r'^_\d+(?=[A-Za-z_])','',x[1])
                if ':' not in q:F[q]=x[2]
        for x in t:
            if x[0]=='set' and x[1] not in F:F[x[1]]=a.m(a.ME[x[2]][1][0])
        O[n]=dict(ext=su,fields=F)
os.makedirs(R+'/data',exist_ok=True);json.dump(O,open(R+'/data/schema.json','w'),indent=1)
s=lambda x:x.split('.')[-1]
for w in sys.argv[1:]:
    for n,c in O.items():
        if re.fullmatch(w,s(n)):print(n,'<',s(c['ext']),{k:s(v) for k,v in c['fields'].items()})

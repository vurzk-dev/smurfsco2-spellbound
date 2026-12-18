"""Rebuild the lost artClass/soundClass lookup tables from the exported symbols of every library SWF."""
import sys,os,glob,json,struct
sys.path.insert(0,os.path.dirname(os.path.abspath(__file__)));import swfabc
sys.path.insert(0,os.path.join(os.path.dirname(os.path.abspath(__file__)),'..','server'));from paths import GAME
R=os.path.join(os.path.dirname(os.path.abspath(__file__)),'..');I={};err=[];n=0
for root in('sspp','Spellbound'):
    for p in sorted(glob.glob(f'{GAME}/{root}/static/library/*.swf')):
        f=os.path.basename(p);n+=1
        try:
            for t,d in swfabc.tags(swfabc.body(p)[1]):
                if t==76:
                    o=2
                    for _ in range(struct.unpack_from('<H',d)[0]):
                        o+=2;e=d.index(0,o);I.setdefault(d[o:e].decode(),{})[f]=1;o=e+1
        except Exception as x:err.append((f,str(x)))
L={k:sorted(v) for k,v in I.items()};json.dump(L,open(R+'/data/artindex.json','w'),indent=0)
print(n,'files',len(L),'classes; multi',sum(len(v)>1 for v in L.values()),'err',len(err),err[:5])

from pathlib import Path
import json,sys,hashlib
h=Path(__file__).resolve().parent
sys.path.insert(0,str(h/'modules'))
from fiction_lab import make,parse
from fiction_lab.r2 import brief
read=lambda p:p.read_text(encoding='utf-8-sig')
get=lambda p:json.loads(read(p))
for line in read(h/'SHA256SUMS').splitlines():
    sha,name=line.split('  ',1)
    assert hashlib.sha256((h/name).read_bytes()).hexdigest()==sha,name
f=h/'F1'
assert get(f/'author.json')['decision']=={'X':None,'Y':None}
assert get(f/'preflight.json')['native']['missing']
cases=[]
for arm,fn in [('X',make),('Y',brief)]:
    for slot in ['learn','1','2']:
        m=get(f/(arm+slot+'.json'))
        req,res=m['request'],m['response']
        stage='learn' if slot=='learn' else 'invent'
        assert req['model']==res['model']=='gemini-4-neon'
        assert req['max_tokens']==32000 and res['status']=='200' and res['finish']=='stop'
        data=json.loads(req['messages'][1]['content'])
        assert fn(stage,data)==req['messages']
        out=parse(stage,data,read(f/m['output']))
        if stage=='learn':
            transfer=out['迁移']
            cases.append(data)
        else:
            assert transfer==data['迁移']
            cases.append([data['新题'],data['作者约定']])
            assert all(t in read(f/'anonymous.txt') for t in out.values())
assert cases[0]==cases[3] and cases[1]==cases[2]==cases[4]==cases[5]
for n,prefix,count in [('01','K',8),('02','H',10),('04','J',9)]:
    assert len(list((h/'evidence'/n).glob(prefix+'*.txt')))==count
print('OK: hashes, six calls, four directions, author stop, 8+10+9 historical texts')

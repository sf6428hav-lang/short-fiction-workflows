import json, unittest, tempfile
from pathlib import Path
from types import SimpleNamespace
from collections import Counter
from fiction_lab import *
from fiction_lab.probe import BANK,prepare,variants,trial
from fiction_lab.web import router,one_shot
from fastapi import FastAPI,Header,HTTPException
from fastapi.testclient import TestClient

ex=json.loads(Path(__file__).with_name('example.json').read_text(encoding='utf-8'))
def fake(k):return lambda msg:ex[k]
def build():
    d=Draft(ex['背景'])
    for k in ('learn','invent','lead'):d.step(k,fake(k))
    d.confirm(d.ready['导语'])
    for k in ('plan_pre','before','bridge','after'):
        d.step(k,fake(k),章节约定='按本节安排写')
    return d
class TestFiction(unittest.TestCase):
    def test_chain(self):
        d=build()
        self.assertEqual(d.full(),'\n\n'.join(ex[x] for x in ['lead','before','after']))
        d.step('read',fake('read'))
        self.assertEqual(len(d.receipts),8)
        self.assertEqual(list(json.loads(make('read',d.ready)[1]['content'])),['匿名全文','读者范围'])
    def test_isolation(self):
        d=build()
        for k in SPECS:
            s={**d.ready,'别版':'X_SECRET','匿名全文':d.full(),'章节约定':'短','稿件来源':'X_ORIGINAL'}
            self.assertNotIn('X_SECRET',str(make(k,s)))
            self.assertNotIn('X_ORIGINAL',str(make(k,s)))
            if k!='learn':
                self.assertNotIn('原作批注',make(k,s)[1]['content'])
                self.assertNotIn('木匠',make(k,s)[1]['content'])
        with self.assertRaises(Invalid):make('lead',{})
    def test_edit(self):
        d=build()
        d.edit('卡前正文','内容经过编辑')
        self.assertNotIn('卡后正文',d.ready)
        self.assertNotIn('接缝原句',d.ready)
        self.assertIn('确认导语',d.ready)
        d=build()
        d.edit('新题','另一篇文')
        self.assertNotIn('确认导语',d.ready)
        self.assertNotIn('卡前安排',d.ready)
        self.assertNotIn('卡后正文',d.ready)
        d=build()
        d.confirm('新导语')
        self.assertNotIn('卡前正文',d.ready)
    def test_bridge(self):
        d=build()
        with self.assertRaises(Invalid):parse('bridge',d.ready,ex['bridge'].replace('那爸怎么回你的','不存在'))
        with self.assertRaises(Invalid):parse('bridge',d.ready,ex['bridge'].replace('哪个笑话','哪个小品'))
        with self.assertRaises(Invalid):parse('learn',{},'无格式')
        with self.assertRaises(Invalid):parse('lead',{},'')
        d.edit('待定','计划冲突')
        with self.assertRaises(Invalid):d.step('after',fake('after'))
    def test_probes(self):
        self.assertEqual(len(prepare()),8)
        for k in BANK:
            v=variants(k)
            self.assertEqual(Counter(v['by_case'].splitlines()),Counter(v['by_decision'].splitlines()))
            self.assertNotEqual(v['by_case'],v['by_decision'])
        for item in prepare():
            log=[]
            outputs=iter([ex['learn'],ex['invent'],ex['lead']])
            self.assertEqual(trial(item,lambda _:next(outputs),lambda *x:log.append(x)),ex['lead'])
            self.assertEqual(len(log),9)
            for i in (3,6):
                self.assertNotIn('甲·',str(log[i]))
                self.assertNotIn(item['study']['参考稿'],str(log[i]))
    def test_compare(self):
        from fiction_lab.compare import compare
        with tempfile.TemporaryDirectory() as tmp:
            for extra in [False,True]:
                root=Path(tmp)/str(extra)
                responses=iter([ex[k] for k in ['learn','invent','lead']]*4)
                blind=compare(lambda _:next(responses),root,{'model':'fixture'},extra=extra)
                self.assertEqual(blind.read_text(encoding='utf8').count('## '),4)
                self.assertEqual(len(list(root.glob('*/*_returned.json'))),12)
                self.assertNotIn('by_decision',blind.read_text(encoding='utf8'))
                self.assertNotIn('木匠',blind.read_text(encoding='utf8'))
            fail=Path(tmp)/'failed'
            with self.assertRaises(Invalid):compare(lambda x:'格式不对',fail,{'model':'fixture'})
            self.assertTrue((fail/'1/learn_returned.json').exists())
            self.assertFalse((fail/'匿名试读.md').exists())
    def test_hidden(self):
        from fiction_lab.compare import compare
        hidden=prepare(hidden=True)
        self.assertEqual(len(hidden),4)
        for j in hidden:
            for word in ('因子｜','差别｜','原则｜','取舍｜','功能参照','判断被改写','误会改变选择'):
                self.assertNotIn(word,str(j['study']))
            self.assertNotIn(j['write']['新题'],str(j['study']))
        with tempfile.TemporaryDirectory() as tmp:
            seq=iter([ex[k] for k in ['learn','invent','lead']]*4)
            blind=compare(lambda _:next(seq),Path(tmp)/'hidden',{'model':'fixture'},hidden=True)
            self.assertTrue(blind.exists())
    def test_access(self):
        api=FastAPI()
        def user(authorization:str=Header('')):
            if authorization!='test':raise HTTPException(401)
            return 'first'
        def write(u,k,m):
            self.assertEqual(u,'first')
            return ex[k]
        api.include_router(router(user,write))
        with TestClient(api) as client:
            path='/api/lab/fiction/'
            self.assertEqual(client.get(path+'catalog').status_code,401)
            client.headers['authorization']='test'
            self.assertEqual(client.get(path+'catalog').status_code,200)
            self.assertEqual(client.post(path+'run/lead',json={'data':{}}).status_code,422)
            d=build()
            m={**d.ready,'章节约定':'例','匿名全文':d.full()}
            self.assertEqual(client.post(path+'run/plan_pre',json={'data':m}).status_code,409)
            for k in SPECS:
                r=client.post(path+'run/'+k,json={'data':m,'approved_lead_hash':d.approved})
                self.assertEqual(r.status_code,200,(k,r.text[:90]))
                self.assertEqual(r.json()['raw'],ex[k])
            self.assertEqual(client.post(path+'run/unknown',json={'data':m}).status_code,404)
    def test_provider(self):
        def fakecall(**kw):
            self.assertFalse(kw['stream'])
            return SimpleNamespace(choices=[SimpleNamespace(message=SimpleNamespace(content='正文'),finish_reason=kw['model'])])
        mock=SimpleNamespace(chat=SimpleNamespace(completions=SimpleNamespace(create=fakecall)))
        for finish in ('length','error'):
            with self.assertRaises(RuntimeError):one_shot(mock,finish,[])
        self.assertEqual(one_shot(mock,'stop',[]),'正文')
if __name__=='__main__':unittest.main(verbosity=2)


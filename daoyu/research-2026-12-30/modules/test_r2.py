"""All provider replies are fixtures. No creative quality claims."""
import tempfile,unittest,json,sys
from pathlib import Path
from contextlib import contextmanager
from fastapi import FastAPI
from fastapi.testclient import TestClient
from fiction_lab import ROOT,SPECS
from fiction_lab.r2 import *
from fiction_lab.r2.study import *
from fiction_lab.r2.controls import *
from fiction_lab.r2.site import router
EX=get(ROOT.parent/'example.json')
SOURCE={**EX['背景'],'参考稿':'分析侧专属材料','案例':'仅供学习侧使用'}
SET={'model':'simulator'}
def f(s):
    return lambda _:EX[s]
def simulator(msg):
    sysmsg=msg[0]['content']
    for s in MODULES:
        for path in [ROOT,HERE]:
            if (path/'prompts'/(s+'.md')).read_text(encoding='utf8').strip()==sysmsg:return EX[s]
    raise RuntimeError('unexpected')
def flow():
    b=Book(SOURCE)
    for s in WRITING:b.sound(s,example(s,'近身'))
    b.step('learn',f('learn'))
    d=b.step('invent',f('invent'))
    b.select(d['id'])
    b.step('lead',f('lead'))
    b.confirm(EX['lead'])
    for s in ['plan_pre','before','bridge','after']:b.step(s,f(s),chapters='占位')
    return b
def demo(path):
    freeze(path,SOURCE,SET)
    for phase in (1,2,3):
        file=run_phase(path,phase,simulator)
        if phase==1:choose(path,{g:{'id':'1','edit':{}} for g in 'XY'})
        if phase==2:accept(path,get(file))
    return file

class TestR2(unittest.TestCase):
    def setUp(self):
        t=tempfile.TemporaryDirectory()
        self.addCleanup(t.cleanup)
        self.tmp=Path(t.name)/'case'
    def test_catalog(self):
        self.assertEqual(set(SPECS),set(MODULES))
        self.assertEqual(len(MODULES),8)
        self.assertIn('文风',SPECS['bridge']['needs'])
        self.assertNotIn('文风',MODULES['bridge']['needs'])
    def test_provenance(self):
        a=sample('before','A','前文\n样段测试\n后文','样段测试','节奏')
        self.assertEqual(a['span'],[3,7])
        with self.assertRaises(Invalid):sample('before','A','句一。句二。','不存在','节奏')
        with self.assertRaises(Invalid):voice_input('after',a)
        with self.assertRaises(Invalid):voice_input('before',{**a,'quote':'改动'})
    def test_no_leak(self):
        a=example('lead','近身')
        d={**SOURCE,**{k:'临时设定' for k in DESIGN},'迁移':'独立材料','原作批注':'被拦截','语言样段':'被拦截'}
        self.assertEqual(set(json.loads(brief('invent',d)[1]['content'])),{'迁移','新题','作者约定'})
        payload=json.loads(brief('lead',d,a)[1]['content'])
        self.assertEqual(list(payload)[-1],'语言样段')
        self.assertNotIn('被拦截',str(payload))
        self.assertNotIn('分析侧',str(payload))
        self.assertNotIn('研究者自写',str(payload))
        with self.assertRaises(Invalid):brief('invent',d,a)
    def test_artist(self):
        b=Book(SOURCE)
        b.step('learn',f('learn'))
        for _ in range(2):b.step('invent',f('invent'))
        with self.assertRaises(Invalid):b.step('lead',f('lead'))
        b.select('D002',{'后程':'修改过的后程'})
        self.assertEqual(b.steps['invent']['后程'],'修改过的后程')
        b.step('lead',f('lead'))
        with self.assertRaises(Invalid):b.step('plan_pre',f('plan_pre'),chapters='约定')
        b.decline()
        self.assertFalse(b.selected)
    def test_validity(self):
        b=flow()
        with self.assertRaises(Invalid):b.step('read',f('read'),readers='作者')
        b.feedback('试读原话')
        b.step('read',f('read'),readers='作者')
        b.sound('after',example('after','闲话'))
        self.assertNotIn('after',b.steps)
        self.assertNotIn('read',b.steps)
        self.assertIn('bridge',b.steps)
        b.sound('lead',None)
        self.assertIsNone(b.confirmed)
        self.assertEqual(set(b.steps),{'learn','invent'})
    def test_matching(self):
        b=flow()
        d={**SOURCE,**b.steps['invent']}
        pair=style_pair('lead',d,b.anchors['lead'])
        a,c=[json.loads(k[1]['content']) for k in pair.values()]
        self.assertEqual(set(a)-set(c),{'语言样段'})
        self.assertEqual(c,{k:a[k] for k in c})
    def test_history(self):
        prefix='很早的事\\n'+('屋里在下雨\\n'*150)+'屋外的事'
        d={**SOURCE,**flow().steps['invent'],'确认导语':'共用导语','卡前安排':'共用安排','续写依据':'禁止偷渡','接缝原句':'禁止偷渡','声音原句':'禁止偷渡'}
        br={'待定':'无','续写依据':'摘要事实'}
        for stage in ('before','after'):
            out=stage_context(stage,d,prefix,br,example(stage,'闲话'))
            p={k:json.loads(v[1]['content']) for k,v in out.items()}
            self.assertEqual(p['full'].pop('前文'),prefix)
            self.assertEqual(p['summary'].pop('前文'),'摘要事实')
            tail=p['local'].pop('前文')
            self.assertTrue(prefix.endswith(tail))
            self.assertLessEqual(len(tail),480)
            self.assertNotIn('很早的事',tail)
            self.assertEqual(p['full'],p['summary'])
            self.assertEqual(p['summary'],p['local'])
            self.assertNotIn('禁止偷渡',str(out))
    def test_full(self):
        page=demo(self.tmp)
        raw=page.read_text(encoding='utf8')
        self.assertNotIn('研究者自写',raw)
        self.assertNotIn('分析侧专属材料',raw)
        with self.assertRaises(Invalid):trace(self.tmp)
        rows=get(self.tmp/'vault/key.json')['rows']
        note={'batch':digest(rows_for_reader(rows)),'choice':'都不选','notes':{k:{'use':'放弃','why':'回放用'} for k in rows}}
        with self.assertRaises(Invalid):release(self.tmp,{**note,'batch':'wrong'})
        release(self.tmp,note)
        self.assertEqual({z['组'] for z in trace(self.tmp).values()},{'old','new'})
        self.assertEqual(len(list((self.tmp/'vault').glob('*/*.sent'))),16)
        run_phase(self.tmp,3,lambda _:self.fail('重复生成'))
    def test_abstain(self):
        freeze(self.tmp,SOURCE,SET)
        run_phase(self.tmp,1,simulator)
        choose(self.tmp,{'X':None,'Y':None})
        with self.assertRaises(Invalid):choose(self.tmp,{'X':None} )
        self.assertFalse((self.tmp/'vault/accepted.json').exists())
    def test_failure(self):
        freeze(self.tmp,SOURCE,SET)
        with self.assertRaises(Invalid):run_phase(self.tmp,1,lambda _:None)
        with self.assertRaises(Invalid):run_phase(self.tmp,1,lambda _:self.fail('不应重试'))
    def test_cross(self):
        root=self.tmp
        cross(root,simulator,SET,{'M':'教学场面一','N':'教学场面二'},SOURCE,example('lead','近身'))
        self.assertEqual(len(list((root/'vault').glob('*/*.sent'))),6)
        self.assertNotIn('教学场面',str(get(root/'vault/N/invent.json')))
    def test_control_run(self):
        d={**SOURCE,**flow().steps['invent']}
        pair=style_pair('lead',d,example('lead','近身'))
        freeze_set(self.tmp,'lead',pair,SET)
        self.assertTrue(execute(self.tmp,simulator).exists())
    def test_external(self):
        common=dict(题面='题',确认方法='手选',模型设置='A',旧版本='甲',新版本='乙',篇幅与卡点='9')
        a=dict(题面='题',模型设置='A',来源记录='甲',确认导语='一',卡前正文='二',卡后正文='三')
        with self.assertRaises(Invalid):reference_pair(self.tmp,a,a,common)
        self.assertTrue(reference_pair(self.tmp,a,{**a,'来源记录':'乙','卡后正文':'四'},common).exists())
    def test_context_dispatch(self):
        book=flow()
        d={**SOURCE,**book.steps['invent'],'卡前安排':'记得见面'}
        for s in ['before','after']:
            t=self.tmp/s
            prepare_context(t,s,d,book.confirmed,EX['before'],book.anchors[s],SET,simulator,100)
            view=get(t/'vault/comparison.json')
            m=json.loads(view['inputs']['full'][1]['content'])
            self.assertEqual(m['前文'],EX['before'] if s=='before' else book.confirmed+'\n\n'+EX['before'])
            self.assertTrue(execute(t,simulator).exists())
    def test_real_material_interface(self):
        from fiction_lab.r2.start import prepare_pair, transfer
        from fiction_lab.r2.author import receive
        testfile=self.tmp.parent/'material.json'
        put(testfile,{'common':SET,'fresh':{'F1':SOURCE,'F2':SOURCE},'languages':{'F1':'近身','F2':'闲话'},
             'transfer':{'N2':{'groups':{'M':'a','N':'b'},'source':SOURCE,'criterion':'不传给构思的答案'}}})
        prepare_pair(testfile,self.tmp)
        a=self.tmp/'F1'
        self.assertEqual(private(a)[1]['arms'],private(self.tmp/'F2')[1]['arms'][::-1])
        ans=run_phase(a,1,simulator)
        self.assertTrue(ans.with_suffix('.html').exists())
        f=self.tmp/'answered.json'
        put(f,dict(phase=1,batch=digest(get(ans)),answers={k:{'id':'2','edit':{}} for k in 'XY'}))
        receive(a,f)
        self.assertTrue(run_phase(a,2,simulator).exists())
        transfer(testfile,self.tmp,'N2',simulator)
        self.assertNotIn('不传给构思的答案',str(get(self.tmp/'N2/vault/M/learn.json')))
    def test_site(self):
        class Store:
            states={}
            @contextmanager
            def locked(self,user,work):
                yield self.states.setdefault((user,work),{})
        app=FastAPI()
        app.include_router(router(lambda:'U',Store(),lambda u,s,msg:simulator(msg),lambda u,k:'听一小句'))
        c=TestClient(app)
        def send(verb,n,**kw):
            return c.post('/api/lab/r2/works/1/'+verb,json=dict(revision=n,**kw))
        self.assertEqual(send('start',0,input=SOURCE).status_code,200)
        self.assertEqual(send('run',0,stage='learn').status_code,200)
        self.assertEqual(send('run',0,stage='invent').status_code,409)
        self.assertEqual(send('run',1,stage='invent').json()['id'],'D001')
        self.assertEqual(send('run',2,stage='lead').status_code,409)
        self.assertEqual(send('choose',2,id='D001').status_code,200)
        self.assertEqual(send('sound',3,stage='lead',source='A',excerpt='不存在',focus='声音').status_code,409)
        self.assertEqual(send('sound',3,stage='lead',source='A',excerpt='一小句',focus='声音').status_code,200)
if __name__=='__main__':
    unittest.main()

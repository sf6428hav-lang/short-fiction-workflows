"""Second research branch. No network, no model selection. Original package is read-only."""
import json, re, copy
from pathlib import Path
from .. import SPECS, Invalid, digest, assemble, parse

HERE=Path(__file__).parent
VERSION='0.2-research'
MODULES=copy.deepcopy(SPECS)
MODULES['bridge']['needs'].remove('文风')
MODULES['after']['needs']=['设定','后程','前文','章节约定','文风']
MODULES['read']['needs'].append('作者原话')
WRITING=('lead','before','after')
EXAMPLES=json.loads((HERE/'examples.json').read_text(encoding='utf8'))

def check(ok,msg):
    if not ok: raise Invalid(msg)

def text(value):
    return isinstance(value,str) and bool(value.strip())

def sample(stage, source_id, manuscript, excerpt, focus):
    """Only the server may resolve the source, after checking its owner's consent."""
    check(stage in WRITING and all(text(x) for x in (source_id,manuscript,excerpt,focus)),'需要来源、连续原句和听法')
    check(excerpt in manuscript,'样段与来源不符')
    pos=manuscript.index(excerpt)
    return dict(stage=stage,source_id=source_id,source_digest=digest(manuscript),span=[pos,pos+len(excerpt)],
                quote=excerpt,focus=focus,checksum=digest([stage,excerpt,focus]))

def example(stage,name):
    focus,raw=EXAMPLES[name][stage]
    return sample(stage,'研究者自写·'+name+'·'+stage,raw,raw,focus)

def voice_input(stage, anchor):
    if anchor is None:return {}
    check(stage in WRITING and stage==anchor.get('stage'),'样段环节不匹配')
    raw,focus=anchor['quote'],anchor['focus']
    check(anchor.get('checksum')==digest([stage,raw,focus]),'样段已变，请重新指定')
    return {'只听写法':focus,'语言样段':raw}

def brief(stage,data,anchor=None):
    check(stage in MODULES,'未知模块')
    keys=MODULES[stage]['needs']
    missing=[k for k in keys if not text(data.get(k))]
    check(not missing,'缺少 '+'、'.join(missing))
    payload={k:data[k] for k in keys}
    if stage=='before' and text(data.get('前文')):payload['前文']=data['前文']
    payload.update(voice_input(stage,anchor))
    instruction=(HERE/'prompts'/(stage+'.md')).read_text(encoding='utf8').strip()
    return [{'role':'system','content':instruction},
            {'role':'user','content':json.dumps(payload,ensure_ascii=False)}]

def history(mode, body, bridge=None, size=480):
    """No sibling channel is appended in the three controlled conditions."""
    check(text(body),'无上文')
    if mode=='full':return body
    if mode=='local':
        check(isinstance(size,int) and 0<size<len(body),'局部样本须短于全文')
        start=len(body)-size
        boundary=body.find('\n',start)
        return body[boundary+1:] if boundary>=0 and text(body[boundary+1:]) else body[start:]
    check(mode in ('summary','combined') and bridge and text(bridge.get('续写依据')),'缺少上文摘要')
    check(bridge.get('待定')=='无','作者尚未处理实稿冲突')
    if mode=='summary':return bridge['续写依据']
    return '\n'.join(k+'｜'+bridge[k] for k in ('续写依据','接缝原句','声音原句'))

def dispatch(stage,data,writer,anchor=None):
    msgs=brief(stage,data,anchor)
    raw=writer(msgs)
    return {'stage':stage,'version':VERSION,'input_hash':digest(msgs),
            'result':parse(stage,data,raw),'raw':raw}

class Book:
    """One branch per author/work. Only explicit decisions cross a checkpoint."""
    def __init__(self, source):
        self.source={k:source[k] for k in ('参考稿','案例','作者意见','新题','作者约定','篇幅','文风')}
        self.steps={}
        self.directions={}
        self.anchors={}
        self.selected=None
        self.confirmed=None
        self.votes=None
        self.revision=0
        self.record=[]

    def document(self):
        return copy.deepcopy(self.__dict__)

    @classmethod
    def restore(cls,snapshot):
        b=cls(snapshot['source'])
        b.__dict__.update(copy.deepcopy(snapshot))
        return b

    def _change(self,event,details):
        self.revision+=1
        self.record.append([self.revision,event,copy.deepcopy(details)])

    def _discard(self,stage):
        order=['learn','invent','lead','plan_pre','before','bridge','after','read']
        for s in order[order.index(stage):]:self.steps.pop(s,None)
        if stage in ('learn','invent','lead'):self.confirmed=None
        if stage=='learn':
            self.selected=None
            self.directions.clear()
        if stage!='read':self.votes=None

    def select(self,label,edited=None):
        check(label in self.directions,'请先选择已生成的故事方向')
        chosen=dict(self.directions[label])
        if edited is not None:
            check(set(edited)<=set(chosen) and all(text(x) for x in edited.values()),'改稿字段不符')
            chosen.update(edited)
        self._discard('invent')
        self.steps['invent']=chosen
        self.selected=label
        self._change('作者选择',[label,chosen])

    def decline(self):
        self._discard('invent')
        self.selected=None
        self._change('本批都不选',list(self.directions))

    def confirm(self,lead):
        check(self.selected and self.steps.get('lead') and text(lead),'请先选方向并核对导语')
        self._discard('plan_pre')
        self.confirmed=lead
        self._change('作者确认导语',lead)

    def sound(self,stage,anchor):
        check(stage in WRITING,'语言样段只发写手')
        voice_input(stage,anchor)
        if self.anchors.get(stage)!=anchor:
            self._discard(stage)
            self.anchors[stage]=copy.deepcopy(anchor)
            self._change('切换样段',[stage,anchor])

    def full(self):
        return assemble(self.confirmed,self.steps.get('before',{}).get('卡前正文'),self.steps.get('after',{}).get('卡后正文'))

    def feedback(self,note):
        check(text(note),'未录入读者原话')
        self.votes={'hash':digest(self.full()),'note':note}
        self._discard('read')
        self._change('作者已读',self.votes)

    def step(self,stage,writer,chapters=None,mode='combined',readers=None):
        check(stage in MODULES,'未知模块')
        payload=dict(self.source)
        for rec in self.steps.values():payload.update(rec)
        if stage=='lead':check(self.selected,'等待作者选方向')
        if stage in ('plan_pre','before','bridge','after'):
            check(self.confirmed,'等待作者确认导语')
            payload['确认导语']=self.confirmed
        if stage=='after':
            check(payload.get('待定')=='无','交接缺失或有待定事项')
            payload['前文']=history(mode,payload['卡前正文'],self.steps['bridge'])
        if stage=='read':
            check(self.votes and self.votes['hash']==digest(self.full()),'等待作者匿名试读')
            payload.update(匿名全文=self.full(),作者原话=self.votes['note'],读者范围=readers)
        payload['章节约定']=chapters
        anchor=self.anchors.get(stage)
        result=dispatch(stage,payload,writer,anchor)
        if stage=='invent':
            label='D%03d'%(len(self.directions)+1)
            self.directions[label]=dict(result['result'])
            result['id']=label
        else:
            self._discard(stage)
            self.steps[stage]=dict(result['result'])
        self._change(stage,result)
        return result

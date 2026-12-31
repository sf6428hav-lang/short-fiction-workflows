"""Research-only modules. No network, files or keys are needed at import beyond this directory."""
from pathlib import Path
import json, re, hashlib
ROOT = Path(__file__).resolve().parent
SPECS = json.loads((ROOT/'manifest.json').read_text(encoding='utf-8'))
VERSION = '0.1-research'

class Invalid(ValueError):
    pass

def digest(x):
    return hashlib.sha256(json.dumps(x, ensure_ascii=False, sort_keys=True).encode()).hexdigest()

def make(stage, data):
    if stage not in SPECS or not isinstance(data, dict):
        raise Invalid("未知模块或输入格式有误")
    needs = SPECS[stage]['needs']
    missing = [n for n in needs if not isinstance(data.get(n), str) or not data[n].strip()]
    if missing:
        raise Invalid('缺少 ' + '、'.join(missing))
    # Use an allow-list. Client payloads may contain the entire manuscript or other trials.
    payload = {k:data[k] for k in needs}
    prompt = (ROOT/'prompts'/(stage+'.md')).read_text(encoding='utf-8').strip()
    return [dict(role='system', content=prompt),
            dict(role='user', content=json.dumps(payload, ensure_ascii=False))]

def parse(stage, data, raw):
    fields = SPECS[stage]['out']
    if not isinstance(raw,str) or not raw.strip() or re.search(r'<(?:think|reasoning)\b',raw,re.I):
        raise Invalid('没有收到可交付的文本')
    if len(fields)==1:
        return {fields[0]:raw.strip()}
    marks = list(re.finditer(r'^【('+'|'.join(map(re.escape,fields))+r')】[ \t\r]*$', raw,re.M))
    if [m[1] for m in marks]!=fields or raw[:marks[0].start()].strip():
        raise Invalid('分段标题不完整，请检查原始输出。不会重试或补造')
    values={}
    for i,m in enumerate(marks):
        v=raw[m.end():marks[i+1].start() if i+1<len(marks) else len(raw)].strip()
        if not v:raise Invalid('空段 '+m[1])
        values[m[1]]=v
    if stage=='bridge':
        if not data['卡前正文'].strip().endswith(values['接缝原句']):
            raise Invalid('接缝不在实稿末尾')
        if not any(values['声音原句'] in data[n] for n in ('卡前正文','确认导语')):
            raise Invalid('声音例句在实稿中找不到')
    return values

def run(stage, data, writer):
    messages=make(stage,data)
    raw=writer(messages)
    return dict(stage=stage, version=VERSION, input_hash=digest(messages),
                result=parse(stage, data, raw), raw=raw)

def assemble(lead, before, after):
    if not all(isinstance(x,str) and x.strip() for x in (lead,before,after)):
        raise Invalid("缺少正文")
    if before.lstrip().startswith(lead.strip()) or after.lstrip().startswith(before.strip()):
        raise Invalid("边界重复，保留原稿待查看")
    return '\n\n'.join(x.strip() for x in (lead,before,after))

class Draft:
    """One branch per work/version. The host stores accepted text. There is no global user state."""
    def __init__(self, material):
        self.ready=dict(material)
        self.approved=''
        # Only explicit author confirmation may create this entry.
        self.ready.pop('确认导语', None)
        self.receipts={}

    def _invalidate(self, key):
        for s in list(self.receipts):
            if s not in self.receipts:continue
            if key not in SPECS[s]['needs'] and not (key=='待定' and s=='after'):continue
            del self.receipts[s]
            for out in SPECS[s]['out']:
                self.ready.pop(out,None)
                self._invalidate(out)
        if key in ('导语','设定','导语任务','后程','作者约定','文风','篇幅','新题','迁移'):
            self.approved=''
            self.ready.pop('确认导语',None)
            self._invalidate('确认导语')
        if key in ('确认导语','卡前正文','卡后正文'):
            self.ready.pop('匿名全文',None)
            self._invalidate('匿名全文')

    def edit(self,key,value):
        if key=='确认导语':raise Invalid('请使用 confirm')
        if value!=self.ready.get(key):
            self._invalidate(key)
            self.ready[key]=value

    def confirm(self, text):
        if not text.strip():raise Invalid('导语不能为空')
        self.edit('导语',text)
        self.ready['确认导语']=text
        self.approved=digest(text)

    def step(self,stage,writer,**settings):
        if stage in ('plan_pre','before','bridge','after') and self.approved!=digest(self.ready.get('确认导语')):
            raise Invalid('需要作者确认导语')
        if stage=='after' and self.ready.get('待定','无')!='无':
            raise Invalid('请先处理交接中的待定项')
        if set(settings)-{'章节约定','读者范围'}:
            raise Invalid('请用 edit 修改原有输入')
        if stage=='read':
            self.ready['匿名全文']=self.full()
        packet={**self.ready, **settings}
        rec=run(stage,packet,writer)
        for key,value in rec['result'].items():self.edit(key,value)
        self.receipts[stage]=rec
        return rec

    def full(self):
        return assemble(*(self.ready.get(k) for k in ('确认导语','卡前正文','卡后正文')))


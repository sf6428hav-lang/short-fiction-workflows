"""No defaults, no server submission, no public grouping key."""
from html import escape
from .reader import HEAD
from .. import digest
from .study import get, choose, accept
from . import check
from pathlib import Path

def render(packet,phase):
    first=phase==1
    title='选故事方向' if first else '确认导语'
    html=HEAD.split('<main>')[0].replace('匿名试读 · 读到哪里算哪里',title)
    html+='<main><header><small>女频短篇 / 作者确认</small><h1>'+title+'</h1>两组各自判断。可以原样保留、改写选中的内容或放弃。不选任意一组，这道题就停在这里。请在离开页面前导出。</header><form>'
    for k,group in packet.items():
        html+='<article data-id="'+escape(k)+'"><h2>'+escape(k)+' 组</h2>'
        entries=group if first else {'1':{'导语':group}}
        for i,row in entries.items():
            html+='<section data-option="'+escape(i)+'">'
            for label,content in row.items():
                html+='<label>'+escape(label)+'<textarea style="height:'+('13em' if first else '54vh')+'" data-name="'+escape(label)+'">'+escape(content)+'</textarea></label>'
            html+='<label><input type="radio" required name="'+escape(k)+'" value="'+escape(i)+'"> '+('选方向 '+i if first else '确认上面这份导语')+'</label></section>'
        html+='<label><input type="radio" name="'+escape(k)+'" value="no"> 不选，保留本轮记录</label></article>'
    return html+JS.replace('BATCH',digest(packet)).replace('PHASE',str(phase))

JS="""<button>导出我的选择</button><output></output></form></main><script>
document.querySelector('form').onsubmit=e=>{
 e.preventDefault();const r={batch:'BATCH',phase:PHASE,answers:{}};
 for(const b of document.querySelectorAll('article')){
 const id=b.querySelector(':checked').value;let v=null;
 if(id!=='no'){
 let edit={};for(const el of b.querySelector('[data-option="'+id+'"]').querySelectorAll('textarea')){
 if(!el.value.trim()){document.querySelector('output').textContent='选中的内容有空白，请核对。';return}
 if(el.value!==el.defaultValue)edit[el.dataset.name]=el.value;
 if(r.phase===2)v=el.value;
 }
 if(r.phase===1)v={id,edit};
 }
 r.answers[b.dataset.id]=v;
 }
 const a=document.createElement('a');a.download=(r.phase===1?'选方向':'确认导语')+'_'+r.batch.slice(0,6)+'.json';
 a.href=URL.createObjectURL(new Blob([JSON.stringify(r,null,2)],{type:'application/json'}));a.click();
 setTimeout(()=>URL.revokeObjectURL(a.href),5000);
 document.querySelector('output').textContent='已导出，请把下载的文件交回。';
};</script></html>"""

def receive(directory,file):
    payload=get(file)
    phase=payload['phase']
    check(phase in (1,2),'没有这个阶段')
    original=get(Path(directory)/'author'/('方向.json' if phase==1 else '导语.json'))
    check(payload.get('batch')==digest(original),'作品或批次不符')
    return (choose if phase==1 else accept)(directory,payload['answers'])

"""Offline, text-only blind reader. No analytics, browser storage or model calls."""
from html import escape
from .. import digest

def render(works,labels):
    batch=digest({k:digest(v) for k,v in works.items()})
    body=[]
    for code,pieces in works.items():
        sections=[]
        for i,para in enumerate(pieces):
            title=escape(labels[i])
            hint='读到这里，你在等什么？也可以随时标记停读处。' if i+1<len(pieces) else '哪一处让你记住了这篇，或决定不再读？'
            sections.append('<section><h3>'+title+'</h3><div class="story">'+escape(para)+'</div>'+
              '<label>'+hint+'<textarea data-n="p'+str(i)+'"></textarea></label></section>')
        body.append('<article data-id="'+escape(code)+'"><h2>第 '+escape(code)+' 份</h2>'+''.join(sections)+
        '<label>这份稿子<select data-n="use" required><option value="">请选择</option>'+
        ''.join('<option>'+t+'</option>' for t in ['可用','需改','放弃','未读完'])+'</select></label>'+
        '<label>说说原因。认得这篇或记得选过的方向，也请顺手记下。<textarea required data-n="why"></textarea></label></article>')
    return HEAD+''.join(body)+TAIL.replace('BATCH',batch)

HEAD="""<!doctype html><html lang="zh"><meta charset="utf-8">
<meta name="viewport" content="width=device-width, initial-scale=1">
<meta http-equiv="Content-Security-Policy" content="default-src 'none'; script-src 'unsafe-inline'; style-src 'unsafe-inline'; form-action 'none'">
<title>匿名试读 · 读到哪里算哪里</title><style>
*{box-sizing:border-box}body{margin:0;background:#faf8f1;color:#26251e}
main{width:min(39em,90vw);margin:6vh auto 9vh;font:18px/1.95 Georgia,"Noto Serif SC",serif}
header{border-top:4px solid #276254;padding:1em 0}h1{font-size:1.6em}
small,h3{color:#276254;font:600 15px/1.6 system-ui}h2{border-top:1px solid #cfcec4;padding-top:1.4em}
section{margin:2em 0}.story{white-space:pre-wrap;overflow-wrap:anywhere}
label{display:block;color:#374b42;background:#efeee5;padding:14px;margin:18px 0;font:15px/1.7 system-ui;border-radius:8px}
textarea,select,button{display:block;padding:10px;border-radius:6px;border:1px solid #d0ccbc;font:16px/1.5 system-ui;width:100%;margin-top:6px}
textarea{min-height:90px;resize:vertical}button{background:#205343;color:white;cursor:pointer}output{font-size:15px}
</style><main><header><small>女频短篇　/　匿名试读</small><h1>按平时读小说的习惯看</h1>不想读了就停。编号随机，可以全选或都不选。<br>意见只留在当前页，离开前请导出。</header><form>"""
TAIL="""<label>整体取舍或并列。想保留哪一份，为什么？<textarea id="choice" required></textarea></label>
<button>导出我的意见</button><output></output></form></main><script>
document.querySelector('form').onsubmit=e=>{
e.preventDefault();const v={batch:'BATCH',notes:{},choice:document.getElementById('choice').value.trim()};
for(const b of document.querySelectorAll('article')){
 const n=v.notes[b.dataset.id]={};for(const t of b.querySelectorAll('[data-n]'))n[t.dataset.n]=t.value.trim();
 if(!n.why||!v.choice){document.querySelector('output').textContent='请补充试读意见';return;}
}
const a=document.createElement('a');a.download='我的试读意见_'+v.batch.slice(0,7)+'.json';a.href=URL.createObjectURL(new Blob([JSON.stringify(v,null,2)],{type:'application/json'}));a.click();
setTimeout(()=>URL.revokeObjectURL(a.href),5000);document.querySelector('output').textContent='请在浏览器下载列表确认已保存。';
};</script></html>"""

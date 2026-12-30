// Build-time consistency only. No server start, database access or model requests.
import {execFileSync} from 'node:child_process'
import {readFileSync} from 'node:fs'
import {flow,project} from './engine.mjs'
if(Number(process.versions.node.split('.')[0])<24)throw Error('需要 Node.js 24 或更高版本')
const scripts=['server.mjs','engine.mjs','gateway.mjs','public/app.mjs','public/core.mjs','demo.mjs','live-smoke.mjs','tests/fixture.mjs','build.mjs']
for(const f of scripts)execFileSync(process.execPath,['--check',f])
for(const f of ['public/index.html','public/style.css','.env.example','start.sh','start.cmd','demo.cmd','README.md','HANDOFF.md','package.json','workflow.json']){
  if(!readFileSync(f,'utf8').trim())throw Error('缺失构建资源 '+f)
}
for(const id of Object.keys(flow.entries)){
  const p=project('build',id)
  for(const [i,k] of p.path.entries()){
    const c=p.nodes[k].c
    if(c.system||c.prompt||c.audit||c.kb.length||c.model||Object.keys(c.checks).length)throw Error('发布模板必须为空 '+k)
    for(const parent of flow.dependencies?.[k]||[]){
      if(parent!=='$lead'&&!p.path.slice(0,i).includes(parent))throw Error('上游次序有误 '+k)
    }
  }
  console.log(flow.entries[id].name+'　'+p.path.map(k=>p.nodes[k].c.name).join(' → '))
}
console.log('构建检查完成。仅校验脚本语法、资源及默认流程结构。')

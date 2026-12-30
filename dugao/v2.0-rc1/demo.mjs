import {start} from './server.mjs'
import {fixture,seed} from './tests/fixture.mjs'
import {mkdtempSync} from 'node:fs'
import {tmpdir} from 'node:os'
import {join} from 'node:path'
const fake=await fixture(350)
const folder=mkdtempSync(join(tmpdir(),'dugao-demo-'))
const s=await start({env:fake.env,folder,seed,port:8832})
console.log('虚构联调 · 仅供测试 '+s.url+'（临时数据库，每次启动独立）')

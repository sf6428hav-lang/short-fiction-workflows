const {chromium}=require('playwright'),url=require('url'),path=require('path'),assert=require('node:assert/strict'),fs=require('node:fs');
(async()=>{
let browser=await chromium.launch(process.env.QABIN?{executablePath:process.env.QABIN}:process.platform==='win32'?{channel:'msedge'}:{});
let f=process.argv[2]||'offline',http=f.startsWith('http'),uri=http?f:url.pathToFileURL(path.resolve(__dirname,f+'.html')).href;
const ctx=await browser.newContext({viewport:{width:1360,height:925},acceptDownloads:true}),page=await ctx.newPage(),errors=[],requests=[];
page.setDefaultTimeout(3200);
page.on('pageerror',e=>{errors.push(e.message);console.error(e.message)});page.on('request',r=>{if(r.url().startsWith('http'))requests.push(r.url())});
let a=id=>page.locator('[data-a="'+id+'"]:visible').first(),click=async id=>{await a(id).click()},field=k=>page.locator('[data-f="'+k+'"]').first(),fill=(k,v)=>field(k).fill(v),state=()=>page.evaluate(()=>JSON.parse(localStorage.getItem('dugao-offline-1230-v1'))).then(x=>x.list[x.selected]),job=async k=>{await click('job:'+k);await page.locator('dialog').waitFor({state:'hidden',timeout:6000});assert.equal((await state()).jobs[0].status,'成功',k)},v=async()=> (await state()).state,pass=s=>console.log('PASS '+s),snap=s=>page.screenshot({path:path.join(require('os').tmpdir(),'dugao-'+s+'-'+Date.now()+'.png'),fullPage:true});
try{
await page.goto(uri);
for(let m of [0,2]){
await click('new');await fill('project','复测路径 '+m);await click('create');
if(m===0){await job('split');await job('dirs');await click('dir:2');await job('one')}else{await click('mode:2');await fill('idea','开门时我比昨天更年轻。');await job('five');await click('pick:4')}
let s=(await v()).draft;await click('finalize');await job('locks');for(let i=0;i<5;i++)await field('ok'+i).check();await click('confirmLock');await click('go:plan');await job('plan');assert.equal((await v()).plan.length,4);await click('confirmPlan');assert.equal((await v()).planConfirmed,true);await job('front');await click('nextbody');await job('back');await click('merge');assert((await v()).total.startsWith(s+'\n\n'));pass('全程通过 '+m);
await click('go:front');let q=await field('chapter').inputValue();await fill('chapter','');await click('nextbody');assert.equal((await v()).page,'front');await fill('chapter',q+'非默认改动');await click('savebody');await click('go:back');assert.equal(await a('merge').count(),0);pass('缺章与前文被编辑时阻止混合两稿');
}
assert.deepEqual(errors,[])
}finally{await browser.close()}})().catch(e=>{console.error(e);process.exitCode=1})

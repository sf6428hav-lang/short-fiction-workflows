const {readFileSync:read,writeFileSync:write}=require('fs');
const esbuild=require('esbuild'),path=require('path');
esbuild.build({entryPoints:['./preview.js'],write:false,format:'esm',bundle:true,minify:true,legalComments:'inline',plugins:[{name:'vfs',setup(b){
b.onResolve({filter:/.*/},a=>({path:a.path==='three'?path.resolve('node_modules/three/build/three.module.js'):a.path.startsWith('three/addons/')?path.resolve('node_modules/three/examples/jsm',a.path.slice(13)):path.resolve(path.dirname(a.importer||path.resolve('a.js')),a.path),namespace:'vfs'}));
b.onLoad({filter:/.*/,namespace:'vfs'},a=>({contents:read(a.path,'utf8')}))
}}]}).then(r=>{
let page=read('frame.html','utf8').replace('%%BIN%%',read('Rainwalk.glb').toString('base64')).replace('%%CODE%%',()=>r.outputFiles[0].text.replaceAll('</script>','<\\/script>')).replace('%%LICENSE%%',read('node_modules/three/LICENSE','utf8'));
write('Rainwalk.html',page);})
import {readFileSync} from 'node:fs';
import * as THREE from 'three';
import {GLTFLoader} from 'three/addons/loaders/GLTFLoader.js';
import validator from 'gltf-validator';
import {strict as assert} from 'node:assert';
const bytes=readFileSync('Rainwalk.glb');
const results=await validator.validateBytes(new Uint8Array(bytes));
console.log(THREE.REVISION,results.issues.numErrors,'errors',results.issues.numWarnings,'warnings',results.issues.messages.filter(m=>m.severity<=1).slice(0,3));
assert.equal(results.issues.numErrors,0);
const loader=new GLTFLoader();
const embedded=bytes.toString('base64');
for (const bin of [bytes,Buffer.from(embedded,'base64')]){
 const g=await loader.parseAsync(bin.buffer.slice(bin.byteOffset,bin.byteOffset+bin.byteLength),'');
 const mixer=new THREE.AnimationMixer(g.scene);
 const bones=[];let meshes=0;
 g.scene.traverse(o=>{if (o.isBone)bones.push(o);if (o.isSkinnedMesh)meshes++});
 console.log('loaded',g.animations.length,'animations;',bones.length,'bones;',meshes,'skinned mesh objects');
 assert.ok(bones.length>0 && meshes>0);
 const pose=()=>{g.scene.updateMatrixWorld(true);return bones.flatMap(b=>b.matrixWorld.toArray())};
 let previous;
 for (const name of ['Idle','Walking','Running','Idle']){
   const clip=THREE.AnimationClip.findByName(g.animations,name);
   const action=mixer.clipAction(clip);
   action.reset().play();
   if(previous)action.crossFadeFrom(previous,0.2,false);
   for(let i=0;i<20;i++)mixer.update(1/60);
   const a=pose();
   for(let i=0;i<10;i++)mixer.update(1/60);
   const b=pose();
   const d=Math.max(...a.map((v,i)=>Math.abs(v-b[i])));
   console.log(name,action.getEffectiveWeight(),d.toFixed(5));
   assert.ok(Number.isFinite(d)&&d>1e-6&&action.getEffectiveWeight()>.99);
   if (previous)assert.ok(previous.getEffectiveWeight()<.01);
   previous=action;
 }
 mixer.stopAllAction();
}



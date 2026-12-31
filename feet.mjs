import {GLTFLoader} from 'three/addons/loaders/GLTFLoader.js';import * as T from 'three';import fs from 'node:fs';
const g=await new GLTFLoader().parseAsync(new Uint8Array(fs.readFileSync('Rainwalk.glb')).buffer,'');
for(const clip of g.animations){let mixer=new T.AnimationMixer(g.scene),a=mixer.clipAction(clip).play(),V=new T.Vector3(),ar=[];
for(let i=0;i<16;i++){mixer.setTime(i/16*clip.duration);g.scene.updateMatrixWorld(true);
let min=1;
g.scene.traverse(o=>{if(o.isMesh&&o.material.name==='rubber'){for(let k=0;k<o.geometry.attributes.position.count;k+=2){
o.getVertexPosition(k,V);min=Math.min(min,V.y)
}}});ar.push(min.toFixed(3))}console.log(clip.name,ar.join(' '));mixer.stopAllAction()}
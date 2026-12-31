// Insert immediately after scene.add(player) in the original game closure.
// The old rig stays alive for references in menus and in the existing animation loop.
var rainwalk=null,useRainwalk=true;
var switchModel=document.createElement("button");
switchModel.type="button";switchModel.id="rainwalk-toggle";
switchModel.style.cssText="position:fixed;top:max(10px,env(safe-area-inset-top));left:50%;transform:translateX(-50%);z-index:25;background:#122328de;color:#ffe4a1;border:1px solid #f8d58977;padding:8px 14px;border-radius:28px;cursor:pointer;font:13px sans-serif;white-space:nowrap";
switchModel.textContent="角色载入中…";switchModel.disabled=true;
document.body.appendChild(switchModel);
function labelRainwalk(){
 switchModel.textContent=useRainwalk?"新角色 · V 切换":"原角色 · V 切换";
 switchModel.setAttribute('aria-pressed',String(useRainwalk));
}
function chooseRainwalk(){
 if(!rainwalk)return;
 useRainwalk=!useRainwalk;labelRainwalk();
}
switchModel.onclick=function(){chooseRainwalk();this.blur()};
addEventListener('keydown',function(e){
 if(e.code==='KeyV'&&!e.altKey&&!e.ctrlKey&&!e.metaKey&&!e.repeat)chooseRainwalk()
});
function syncRainwalk(dt){
 if(!rainwalk)return;
 const rig=rainwalk.root;
 rig.visible=useRainwalk;
 player.visible=!useRainwalk;
 const bottom=G.started?'max(8px,env(safe-area-inset-bottom))':'auto';
 if(switchModel.style.bottom!==bottom){
   switchModel.style.top=G.started?'auto':'max(10px,env(safe-area-inset-top))';
   switchModel.style.bottom=bottom;
 }
 if(!useRainwalk)return;
 rig.position.copy(player.position);
 if(G.started)rig.position.y=jumpY;
 rig.rotation.y=player.rotation.y;
 rig.scale.copy(player.scale);
 const moving=G.started&&G.moving;
 const running=moving&&keys.shift;
 const clip=moving?(running?'Running':'Walking'):'Idle';
 rig.userData.clip=clip;
 rainwalk.setNight(!!(G.started&&G.night));
 rainwalk.tick(dt,clip,running?1.46:moving?1.70:1);
}
(function(){
 const bytes=Uint8Array.from(atob(document.getElementById("rainwalk-glb").textContent),function(c){return c.charCodeAt(0)});
 loadRainwalk(THREE,THREE.GLTFLoader,bytes.buffer).then(function(puppet){
   puppet.setHeight(1.94);
   const oldShadow=player.children.find(function(o){return o.geometry&&o.geometry.type==='CircleGeometry'});
   if(oldShadow)puppet.root.add(oldShadow.clone());
   puppet.root.visible=false;
   scene.add(puppet.root);rainwalk=puppet;
   switchModel.disabled=false;labelRainwalk();
 }).catch(function(err){
   player.visible=true;switchModel.textContent="载入失败 · 已保留原角色";console.warn(err);
 });
})();
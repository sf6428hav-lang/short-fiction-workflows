/* Rainwalk - independent animated puppet. Requires THREE and GLTFLoader. */
async function loadRainwalk(THREE, Loader, bytes) {
  const {scene,animations} = await new Loader().parseAsync(bytes,'');
  const root = new THREE.Group();
  root.add(scene);
  const mixer = new THREE.AnimationMixer(scene);
  const actions = Object.fromEntries(animations.map(clip=>[clip.name,mixer.clipAction(clip)]));
  const baseHeight = new THREE.Box3().setFromObject(scene,true).getSize(new THREE.Vector3()).y;
  const night = new THREE.Color(1.05,0.6,0.64);
  const cloth=[];
  scene.traverse(n=>{
    if(!n.isMesh)return;
    n.castShadow=true; n.receiveShadow=false;
    if(n.material.name==='cloth'||n.material.name==='rubber')cloth.push(n.material);
    if(n.isSkinnedMesh)n.frustumCulled=false;
  });
  let current, dark=false;
  function play(name,fade=.18) {
    const next=actions[name];
    if(!next||current===next)return;
    const old=current;
    next.reset().setEffectiveTimeScale(1).setEffectiveWeight(1).play();
    if(old&&fade>0)old.crossFadeTo(next,fade,false);
    else if(old)old.stop();
    current=next;
  }
  play('Idle');
  return {root,scene,baseHeight,actions,play,
    setHeight(height){scene.scale.setScalar(height/baseHeight)},
    setNight(value){
      if(!!value===dark)return;
      dark=!!value;
      cloth.forEach(m=>dark?m.color.copy(night):m.color.setRGB(1,1,1));
    },
    tick(dt,mode,speed=1) {
      play(mode);
      current.timeScale=speed;
      mixer.update(Math.max(0,Math.min(dt,.1)));
    },
    dispose(){
      mixer.stopAllAction(); mixer.uncacheRoot(scene);
      scene.traverse(n=>{if(n.isMesh){n.geometry.dispose();n.material.dispose();n.skeleton?.dispose()}});
      root.removeFromParent();
    }
  };
}
export {loadRainwalk};

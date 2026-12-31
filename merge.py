"""Usage: python merge.py original.html preview.html. Writes a new file only."""
from pathlib import Path
import sys,base64
root=Path(__file__).resolve().parent
inp,out=map(Path,sys.argv[1:3])
assert inp.resolve()!=out.resolve() and not out.exists(),'Choose a fresh output file'
content=inp.read_bytes().decode('utf8')
loader=(root/'adapter.js').read_text('utf8').split('export {loadRainwalk}')[0]
code=(root/'integration.js').read_text('utf8')
glb=base64.b64encode((root/'Rainwalk.glb').read_bytes()).decode('ascii')
anchors=['scene.add(player);','player.userData.setPajama(!!G.night);','</head>']
for a in anchors:assert content.count(a)==1,'Confirm anchor '+a
assert 'rainwalk-glb' not in content,'Already integrated'
content=content.replace(anchors[0],anchors[0]+'\n'+loader+'\n'+code+'\n')
content=content.replace(anchors[1],anchors[1]+'\n   syncRainwalk(dt);')
content=content.replace(anchors[2],'<script type="application/octet-stream" id="rainwalk-glb">'+glb+'</script>\n</head>')
# Keep the original shadows, initialize the map before drawing and after quality resets.
content=content.replace('renderer.shadowMap.needsUpdate=(frameNo%shadowEvery===0);','renderer.shadowMap.needsUpdate=(!sun.shadow.map || frameNo%shadowEvery===0);').replace('sun.shadow.map=null;','sun.shadow.map=null;renderer.shadowMap.needsUpdate=true;').replace('renderer.shadowMap.type=THREE.PCFSoftShadowMap','renderer.shadowMap.type=THREE.PCFShadowMap')
with out.open('xb') as dest:dest.write(content.encode('utf8'))
print('Wrote',out.name,out.stat().st_size)

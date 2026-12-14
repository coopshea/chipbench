"""Write out/plate3/viewer.html: a self-contained 3D viewer of plate3.3mf (orbit, zoom, and a cut plane)."""
import base64, sys
from pathlib import Path
import numpy as np, trimesh
sys.path.insert(0, str(Path(__file__).parent))
ROOT = Path(__file__).resolve().parents[2]
src = (Path(__file__).parent / "verify.py").read_text()
ns = {}; exec(src[src.index("def read_3mf"):src.index("meshes = read_3mf")], {"zipfile": __import__("zipfile"), "ET": __import__("xml.etree.ElementTree").etree.ElementTree, "np": np, "trimesh": trimesh}, ns)
meshes = ns["read_3mf"](ROOT / "out/plate3/plate3.3mf")
sc = trimesh.Scene()
for i, m in enumerate(meshes):
    sc.add_geometry(m, node_name=f"part{i}")
glb = sc.export(file_type="glb")
print("triangles", sum(len(m.faces) for m in meshes), "glb MB", round(len(glb) / 1e6, 1))
html = """<!doctype html><html><head><meta charset="utf-8"><title>plate3 viewer</title>
<style>html,body{margin:0;height:100%;background:#eeeae1;font:14px system-ui}#ui{position:fixed;left:12px;top:10px;background:#fffc;padding:8px 12px;border-radius:8px}
#ui label{display:block;margin:4px 0}</style>
<script type="importmap">{"imports":{"three":"https://cdn.jsdelivr.net/npm/three@0.160.0/build/three.module.js","three/addons/":"https://cdn.jsdelivr.net/npm/three@0.160.0/examples/jsm/"}}</script></head>
<body><div id="ui"><b>plate3</b> &nbsp; drag to orbit, scroll to zoom, right-drag to pan
<label>Cut along the plate's long side (x): <input id="cx" type="range" min="0" max="200" value="200" step="0.25" style="width:260px"> <span id="cxv"></span></label>
<label>Cut from the top (z): <input id="cz" type="range" min="0" max="14" value="14" step="0.05" style="width:260px"> <span id="czv"></span></label>
<label>Cut along the short side (y): <input id="cy" type="range" min="0" max="125" value="125" step="0.25" style="width:260px"> <span id="cyv"></span></label></div>
<script type="module">
import * as THREE from 'three'; import {OrbitControls} from 'three/addons/controls/OrbitControls.js'; import {GLTFLoader} from 'three/addons/loaders/GLTFLoader.js';
const r=new THREE.WebGLRenderer({antialias:true}); r.setPixelRatio(devicePixelRatio); r.setSize(innerWidth,innerHeight); r.localClippingEnabled=true; document.body.appendChild(r.domElement);
const s=new THREE.Scene(); s.background=new THREE.Color('#eeeae1');
const cam=new THREE.PerspectiveCamera(35,innerWidth/innerHeight,1,5000); cam.up.set(0,0,1); cam.position.set(100,-190,170);
const c=new OrbitControls(cam,r.domElement); c.target.set(100,62,3);
s.add(new THREE.HemisphereLight(0xffffff,0x8a8478,1.1)); const d=new THREE.DirectionalLight(0xffffff,1.6); d.position.set(-120,-200,300); s.add(d);
const px=new THREE.Plane(new THREE.Vector3(-1,0,0),200), pz=new THREE.Plane(new THREE.Vector3(0,0,-1),14), py=new THREE.Plane(new THREE.Vector3(0,-1,0),125);
const mat=new THREE.MeshStandardMaterial({color:0xcfe0ea,roughness:.55,metalness:0,flatShading:true,side:THREE.DoubleSide,clippingPlanes:[px,py,pz]});
const plate=new THREE.Mesh(new THREE.BoxGeometry(200,125,1),new THREE.MeshStandardMaterial({color:0xd8d2c4})); plate.position.set(100,62.5,-0.55); s.add(plate);
const b=Uint8Array.from(atob('__GLB__'),ch=>ch.charCodeAt(0));
new GLTFLoader().parse(b.buffer,'',g=>{g.scene.traverse(o=>{if(o.isMesh){o.material=mat;}}); s.add(g.scene);});
for(const [id,pl,lab] of [['cx',px,'cxv'],['cy',py,'cyv'],['cz',pz,'czv']]){const el=document.getElementById(id);const f=()=>{pl.constant=+el.value;document.getElementById(lab).textContent=(+el.value).toFixed(2)+' mm'};el.oninput=f;f();}
addEventListener('resize',()=>{cam.aspect=innerWidth/innerHeight;cam.updateProjectionMatrix();r.setSize(innerWidth,innerHeight)});
(function loop(){c.update();r.render(s,cam);requestAnimationFrame(loop)})();
</script></body></html>""".replace("__GLB__", base64.b64encode(glb).decode())
(ROOT / "out/plate3/viewer.html").write_text(html)
print("wrote viewer.html", round(len(html) / 1e6, 1), "MB")

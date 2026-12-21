// Preview only. Consume the exported AHP transforms without modifying the take.
import * as THREE from "three";
import { OrbitControls } from "three/addons/controls/OrbitControls.js";

async function binary(url) {
  const response = await fetch(url);
  if (!response.ok) throw Error("无法读取手模或动作流");
  return response.arrayBuffer();
}

function rigFrom(buffer) {
  const [nv, nb, ns, nn] = new Uint32Array(buffer, 0, 4);
  let at = 16;
  function take(type, count) {
    const arr = new type(buffer, at, count);
    at += arr.byteLength;
    return arr;
  }
  const rig = {nv, nb, ns, nn, parents:take(Int32Array, nb), rest:take(Float32Array, nb*3),
    tips:take(Float32Array, 15), vertices:take(Float32Array, nv*3), ids:take(Uint8Array, nv*8),
    weights:take(Float32Array, nv*8), index:take(Uint16Array, ns+nn)};
  if (at !== buffer.byteLength || nb !== 33) throw Error("手模版本不匹配");
  return rig;
}

function takeFrom(buffer, count) {
  const [magic, version, frames, bones] = new Uint32Array(buffer, 0, 4);
  const stride = bones * 7 + 1, offset = 32 + bones * 32;
  if (magic !== 0x31504841 || version !== 1 || frames !== count || bones !== 66 ||
      buffer.byteLength !== offset + 4 * stride * frames) throw Error("动作文件格式或帧数不匹配");
  return {stride, data:new Float32Array(buffer, offset)};
}

const XYZ = new THREE.Matrix4().makeRotationX(-Math.PI / 2);
const white = new THREE.Vector3(1,1,1);
function makeHand(rig, side, scene) {
  const {nv, nb, ns, nn, vertices, ids, weights, parents, rest, tips} = rig;
  const mirror = side === "L" ? -1 : 1;
  const slots = Array.from({length:nb}, () => new THREE.Matrix4());
  const inv = slots.map((_,i) => new THREE.Matrix4().makeTranslation(-mirror*rest[i*3], -rest[i*3+1], -rest[i*3+2]));
  const matrices = new Float32Array(nb*16);
  const group = new THREE.Group();
  scene.add(group);

  const g = new THREE.BufferGeometry();
  const index = rig.index.slice();
  if (mirror < 0) for (let i=0; i<index.length; i+=3) {
    const t = index[i+1]; index[i+1] = index[i+2]; index[i+2] = t;
  }
  const pos = new THREE.BufferAttribute(new Float32Array(nv*3),3).setUsage(THREE.DynamicDrawUsage);
  g.setAttribute("position",pos);
  g.setIndex(new THREE.BufferAttribute(index,1));
  g.addGroup(0,ns,0);
  g.addGroup(ns,nn,1);
  const solid = new THREE.Mesh(g, [
    new THREE.MeshStandardMaterial({color:0xd2d9e1, roughness:.66, side:THREE.DoubleSide}),
    new THREE.MeshStandardMaterial({color:0xe0dfe2, roughness:.35, side:THREE.DoubleSide})
  ]);
  solid.frustumCulled = false;
  group.add(solid);
  const p = new THREE.Vector3(), q = new THREE.Quaternion(), transform = new THREE.Matrix4();
  const order = [1,0,...Array.from({length:nb-2},(_,i)=>i+2)];
  const joints = Array.from({length:21},()=>new THREE.Vector3());
  const skeleton = new THREE.Group();
  group.add(skeleton);
  const tint = side === "L" ? 0x1395de : 0xf08a30;
  const node = new THREE.MeshBasicMaterial({color:tint,depthTest:false,depthWrite:false});
  const ball = new THREE.SphereGeometry(.28,12,8);
  const link = new THREE.CylinderGeometry(.093,.093,1,8);
  const pins = new THREE.InstancedMesh(ball,node,21);
  const edges = new THREE.InstancedMesh(link,node,20);
  pins.frustumCulled = edges.frustumCulled = false;
  pins.renderOrder = edges.renderOrder = 5;
  skeleton.add(pins,edges);
  const up = new THREE.Vector3(0,1,0), scale = new THREE.Vector3(1,1,1);
  // UE local space is the exported rig reflected in Y. Convert once at the root
  // to a Y-up scene. AHP stores all R transforms before L.
  function pose(take, frame) {
    const offset = frame*take.stride + 1 + (side === "L" ? nb*7 : 0);
    const a = take.data;
    for (const i of order) {
      const k = offset + i*7;
      p.set(a[k], -a[k+1], a[k+2]);
      q.set(-a[k+3], a[k+4], -a[k+5], a[k+6]);
      transform.compose(p,q,white);
      slots[i].multiplyMatrices(parents[i]<0 ? XYZ : slots[parents[i]], transform);
      transform.multiplyMatrices(slots[i],inv[i]).toArray(matrices,i*16);
    }
    joints[0].setFromMatrixPosition(slots[0]);
    for (let j=0;j<5;j++) {
      for(let k=0;k<3;k++) joints[1+j*4+k].setFromMatrixPosition(slots[2+j*3+k]);
      joints[4+j*4].set(mirror*tips[3*j],tips[j*3+1],tips[j*3+2]).applyMatrix4(slots[4+j*3]);
    }
  }
  function updateBones() {
    for (let i=0;i<=20;i++) {
      const b = joints[i];
      pins.setMatrixAt(i,transform.makeTranslation(b.x,b.y,b.z));
      if (!i) continue;
      const a = joints[(i-1)%4===0 ? 0 : i-1];
      scale.y = a.distanceTo(b);
      q.setFromUnitVectors(up,p.subVectors(b,a).normalize());
      edges.setMatrixAt(i-1,transform.compose(p.addVectors(a,b).multiplyScalar(.5),q,scale));
    }
    pins.instanceMatrix.needsUpdate = edges.instanceMatrix.needsUpdate = true;
  }
  // Keep all eight possible bind weights, including the original joint arcs.
  function updateSkin() {
    const v = pos.array, m = matrices;
    for (let i=0, n=0;i<v.length;i+=3,n+=8) {
      const x=mirror*vertices[i], y=vertices[i+1], z=vertices[i+2];
      let X=0,Y=0,Z=0;
      for (let j=n;j<n+8 && weights[j]>0;j++) {
        const k=ids[j]*16, w=weights[j];
        X+=w*(m[k]*x+m[k+4]*y+m[k+8]*z+m[k+12]);
        Y+=w*(m[k+1]*x+m[k+5]*y+m[k+9]*z+m[k+13]);
        Z+=w*(m[k+2]*x+m[k+6]*y+m[k+10]*z+m[k+14]);
      }
      v[i]=X;v[i+1]=Y;v[i+2]=Z;
    }
    pos.needsUpdate=true;
    g.computeVertexNormals();
  }
  function draw(take, frame, skin, bones) {
    pose(take,frame);
    solid.visible = skin; skeleton.visible = bones;
    if (skin) updateSkin();
    if (bones) updateBones();
  }
  group.visible=false;
  return {side,group,joints,draw};
}

export async function createStage(host, axis) {
  const rig = rigFrom(await binary("/hands/rig.bin"));
  const scene = new THREE.Scene();
  const renderer = new THREE.WebGLRenderer({antialias:true,alpha:true,powerPreference:"low-power"});
  renderer.setPixelRatio(Math.min(devicePixelRatio,2));
  host.append(renderer.domElement);
  const camera = new THREE.PerspectiveCamera(38,1,.1,1800);
  const controls = new OrbitControls(camera,renderer.domElement);
  controls.minDistance=4;controls.maxDistance=400;
  const hands = ["L","R"].map(side=>makeHand(rig,side,scene));
  const grid = new THREE.GridHelper(480,96,0x797979,0x767676);
  grid.material.transparent = true;
  grid.material.opacity = .33;
  scene.add(grid);
  const axisLines = new THREE.Group();
  function line(x,z,c) {
    const g = new THREE.BufferGeometry().setFromPoints([new THREE.Vector3(-x,0,-z),new THREE.Vector3(x,0,z)]);
    const l = new THREE.Line(g,new THREE.LineBasicMaterial({color:c,transparent:true,opacity:.68}));
    axisLines.add(l);
  }
  line(240,0,0xcf545e);line(0,240,0x83a650);
  grid.add(axisLines);
  scene.add(new THREE.HemisphereLight(0xf3f7ff,0x8d909e,1.28));
  const lamp = (c,i,x,y,z) => {
    const light=new THREE.DirectionalLight(c,i);
    light.position.set(x,y,z);scene.add(light);
  };
  lamp(0xffeedb,2.15,-5,9,5);
  lamp(0xc7e3ff,2.1,1,3,-6);
  lamp(0xe0e9ff,.46,6,2,4);

  let take=null, skin=true, bones=false, side="both", lastFrame=0, lastTracks=null;
  let framed=false, following=true;
  const center = new THREE.Vector3(), delta=new THREE.Vector3();
  const bounds = new THREE.Box3(), size = new THREE.Vector3();
  const ctx=axis.getContext("2d");
  function drawAxis() {
    const rot = camera.quaternion.clone().invert();
    const axes = [[1,0,0,"X","#eb6371"],[0,0,-1,"Y","#9aca65"],[0,1,0,"Z","#639fec"]].map(
      ([x,y,z,label,color])=>({v:new THREE.Vector3(x,y,z).applyQuaternion(rot),label,color}));
    ctx.clearRect(0,0,170,170);
    ctx.lineWidth=4;ctx.font="bold 19px Segoe UI";ctx.textAlign="center";ctx.textBaseline="middle";
    for(const {v,label,color} of axes.sort((a,b)=>a.v.z-b.v.z)) {
      const x=85+v.x*62, y=85-v.y*62;
      ctx.strokeStyle=ctx.fillStyle=color;
      ctx.beginPath();ctx.moveTo(85,85);ctx.lineTo(x,y);ctx.stroke();
      ctx.beginPath();ctx.arc(x,y,15,0,Math.PI*2);ctx.fill();
      ctx.fillStyle="#1b2228";ctx.fillText(label,x,y);
    }
  }
  function render() {
    if (!host.clientWidth || !host.clientHeight) return;
    renderer.render(scene,camera);drawAxis();
  }
  function theme() {
    const dark = document.documentElement.dataset.theme === "dark";
    scene.background=new THREE.Color(dark ? 0x37383b : 0xd5d8dc);
    scene.fog=new THREE.Fog(scene.background,55,215);
    grid.material.opacity=dark ? .32 : .24; render();
  }
  function place() {
    const distance = Math.max(27, 1.88*Math.max((size.x+10)/camera.aspect, size.y+8) + size.z*.48);
    camera.position.set(0,.36,1).normalize().multiplyScalar(distance).add(center);
    controls.target.copy(center);
    controls.update();render();
  }
  function resize() {
    const w=host.clientWidth,h=host.clientHeight;
    if(!w || !h)return;
    renderer.setSize(w,h,false);camera.aspect=w/h;camera.updateProjectionMatrix();
    render();
  }
  function frame(i, tracks, reset=false) {
    lastFrame=i;lastTracks=tracks;
    bounds.makeEmpty();
    for(const hand of hands) {
      const available=take && tracks && tracks[hand.side][i] > "0";
      hand.group.visible=!!available && (side==="both" || side===hand.side);
      if(!hand.group.visible)continue;
      hand.draw(take,i,skin,bones);
      for(const joint of hand.joints)bounds.expandByPoint(joint);
    }
    if (!bounds.isEmpty()) {
      const next=bounds.getCenter(new THREE.Vector3());
      bounds.getSize(size);
      if (!framed || reset) {
        center.copy(next);grid.position.set(next.x,next.y-15,next.z);
        place();framed=true;
      } else if (following) {
        delta.subVectors(next,center);
        camera.position.add(delta);controls.target.add(delta);
        center.copy(next);
      }
    }
    render();
    return !bounds.isEmpty();
  }
  function toggle(which,value) {
    if(which==="grid")grid.visible=value;
    if(which==="follow")following=value;
    if(which==="skin")skin=value;
    if(which==="bones")bones=value;
    frame(lastFrame,lastTracks);
  }
  function focus(name) {side=name;framed=false;return frame(lastFrame,lastTracks,true);}
  function load(buffer,count) {
    take=buffer?takeFrom(buffer,count):null;
    framed=false;
    if(!take) frame(0,null);
  }
  controls.addEventListener("change",render);
  new ResizeObserver(resize).observe(host);
  window.addEventListener("flowhmr:themechange",theme);
  resize();place();theme();
  return {frame,focus,load,toggle,resize};
}

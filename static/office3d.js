// Agent HQ: the 3D office. A bright isometric office (desks, lounge, café bar, court, game corner) where the agents are little robots.
// Idle robots hang out in the shared areas and move between activities; a robot with a task walks to its own desk, sits down and its
// monitor lights up; when the work is done it goes back to the others. Robots are clickable (the card opens) and show their name.
// Loaded as a module by app.js; three.js comes from a CDN, so without a connection the Workflow view is used instead.
import * as THREE from "https://cdn.jsdelivr.net/npm/three@0.160.0/build/three.module.js";

const COLORS = {
  reel: 0xe0793f, splice: 0xc45ab3, montage: 0xff8fab, echo: 0x5fd4f0, proof: 0x4f9fd6, frame: 0xe3b341,
  quill: 0x6a7fd1, scout: 0x59b36b, judge: 0xb84a62, clock: 0x3d9a9a, postie: 0xd1b44a, chief: 0x3b4f8f,
};
// the shared areas: where idle robots go, what they do there, and where they look (an angle in radians)
const SPOTS = [
  { id: "coffee1", x: -18.5, z: 3.2, act: "coffee", say: "grabbing a coffee", face: Math.PI },
  { id: "coffee2", x: -16.0, z: 3.2, act: "coffee", say: "grabbing a coffee", face: Math.PI },
  { id: "bar1", x: -12.5, z: 7.5, act: "chat", say: "chatting at the café bar", face: Math.PI },
  { id: "bar2", x: -10.0, z: 7.5, act: "chat", say: "chatting at the café bar", face: Math.PI },
  { id: "pong1", x: -2.0, z: 7.0, act: "pong", say: "playing on the court", face: Math.PI / 2 },
  { id: "pong2", x: 7.0, z: 7.0, act: "pong", say: "playing on the court", face: -Math.PI / 2 },
  { id: "arcade1", x: 14.0, z: 2.6, act: "arcade", say: "playing the arcade", face: Math.PI },
  { id: "arcade2", x: 17.0, z: 2.6, act: "arcade", say: "playing the arcade", face: Math.PI },
  { id: "sofa1", x: 10.5, z: -6.2, act: "tv", say: "watching TV", face: Math.PI, sit: true },
  { id: "sofa2", x: 12.5, z: -6.2, act: "tv", say: "watching TV", face: Math.PI, sit: true },
  { id: "sofa3", x: 14.5, z: -6.2, act: "tv", say: "watching TV", face: Math.PI, sit: true },
  { id: "bean1", x: 18.5, z: -7.5, act: "tv", say: "chilling on a beanbag", face: Math.PI * 0.85, sit: true },
];
const AISLE_Z = -1.2;
const now = () => performance.now() / 1000;
const reduceMotion = window.matchMedia && window.matchMedia("(prefers-reduced-motion: reduce)").matches;

function box(w, h, d, color, opts = {}) {
  const m = new THREE.Mesh(new THREE.BoxGeometry(w, h, d), new THREE.MeshLambertMaterial({ color, ...opts }));
  m.castShadow = true; m.receiveShadow = true;
  return m;
}
function cyl(r, h, color, seg = 16) {
  const m = new THREE.Mesh(new THREE.CylinderGeometry(r, r, h, seg), new THREE.MeshLambertMaterial({ color }));
  m.castShadow = true; m.receiveShadow = true;
  return m;
}
function put(scene, mesh, x, y, z, ry = 0) { mesh.position.set(x, y, z); mesh.rotation.y = ry; scene.add(mesh); return mesh; }

// ---- the building ---------------------------------------------------------------------------------------------------------------
function buildOffice(scene) {
  const floor = (x, z, w, d, color) => { const m = box(w, 0.2, d, color); m.castShadow = false; return put(scene, m, x, -0.1, z); };
  floor(-8, -8, 28, 12, 0x4f7cf5);      // desk area (blue)
  floor(14, -8, 16, 12, 0xf25aa5);      // lounge (pink)
  floor(-14, 8, 16, 16, 0xf59e2b);      // café (orange)
  floor(2.5, 8, 17, 16, 0x22b8a8);      // court (teal)
  floor(16.5, 8, 11, 16, 0xf2c94c);     // game corner (yellow)
  // low walls at the back and on the left
  put(scene, box(44, 3, 0.4, 0xe8ecf5), 0, 1.5, -14.2);
  put(scene, box(0.4, 3, 32, 0xdfe5f2), -22.2, 1.5, 2);
  for (let x = -18; x <= 18; x += 6) put(scene, box(3.2, 1.4, 0.1, 0x8fd3ff, { emissive: 0x2a5d7a }), x, 1.9, -13.95);   // windows
  // desks: two rows of six
  const desks = [];
  for (let i = 0; i < 12; i++) {
    const col = i % 6, row = Math.floor(i / 6);
    const x = -19.5 + col * 4.6, z = row === 0 ? -11.4 : -5.6;
    put(scene, box(3.2, 0.18, 1.5, 0xf4f1ea), x, 1.15, z);
    for (const dx of [-1.45, 1.45]) put(scene, box(0.15, 1.1, 1.3, 0xc9c4b8), x + dx, 0.55, z);
    const monitor = put(scene, box(1.5, 0.95, 0.12, 0x1d2333), x, 1.85, z - 0.45);
    const screen = put(scene, box(1.3, 0.75, 0.02, 0x2b3550, { emissive: 0x000000 }), x, 1.85, z - 0.38);
    put(scene, box(0.15, 0.4, 0.15, 0x1d2333), x, 1.4, z - 0.45);
    const chair = put(scene, box(1.0, 0.18, 1.0, 0x30364a), x, 0.65, z + 1.4);
    put(scene, box(1.0, 0.9, 0.15, 0x30364a), x, 1.15, z + 1.95);
    const mat = put(scene, box(3.6, 0.05, 3.4, 0xffffff), x, 0.03, z + 0.6); mat.castShadow = false;
    desks.push({ x, z, seat: { x, z: z + 1.35 }, screen, mat, chair, monitor });
  }
  // lounge: TV, sofa, beanbags, rug, coffee table
  put(scene, box(6, 3.2, 0.3, 0x14161f), 12.5, 2.6, -13.8);
  const tv = put(scene, box(5.6, 2.9, 0.05, 0x22314f, { emissive: 0x0d1a33 }), 12.5, 2.6, -13.62);
  put(scene, box(7.5, 0.7, 1.6, 0x7b5cff), 12.5, 0.45, -5.6);
  put(scene, box(7.5, 1.2, 0.5, 0x6a4ae6), 12.5, 0.9, -4.85);
  const rug = put(scene, box(8, 0.04, 4, 0xffd1ec), 12.5, 0.02, -9); rug.castShadow = false;
  put(scene, box(3, 0.5, 1.4, 0xffffff), 12.5, 0.35, -9);
  for (const [bx, bz, c] of [[18.6, -8.6, 0xffb703], [19.4, -11, 0x3ad29f]]) {
    const b = put(scene, new THREE.Mesh(new THREE.SphereGeometry(0.9, 16, 12), new THREE.MeshLambertMaterial({ color: c })), bx, 0.55, bz);
    b.scale.y = 0.6; b.castShadow = true;
  }
  // café: counter, stools, coffee machine, shelves
  put(scene, box(10, 1.2, 1.2, 0x8a4b2a), -13, 0.6, 9.2);
  put(scene, box(10.4, 0.15, 1.5, 0xf4e3c3), -13, 1.25, 9.2);
  for (let k = 0; k < 4; k++) { put(scene, cyl(0.35, 0.15, 0xff5d8f), -16.5 + k * 2.4, 0.9, 7.9); put(scene, cyl(0.08, 0.85, 0x555555), -16.5 + k * 2.4, 0.42, 7.9); }
  put(scene, box(1.4, 1.8, 1.0, 0xd9d4c7), -17.3, 0.9, 1.4);
  put(scene, box(0.8, 0.5, 0.1, 0x2b2b2b), -17.3, 1.3, 1.95);
  put(scene, box(0.2, 3, 6, 0x8a4b2a), -21.8, 1.5, 9);
  for (let k = 0; k < 6; k++) put(scene, cyl(0.15, 0.6, [0x3ad29f, 0xff5d8f, 0x5fb0ff][k % 3], 8), -21.5, 2.3, 6.8 + k * 0.8);
  // court: lines and a net
  for (const [x, z, w, d] of [[2.5, 1.2, 14, 0.12], [2.5, 14.8, 14, 0.12], [-4.4, 8, 0.12, 13.6], [9.4, 8, 0.12, 13.6], [2.5, 8, 0.12, 13.6]]) {
    const l = put(scene, box(w, 0.03, d, 0xffffff), x, 0.02, z); l.castShadow = false;
  }
  put(scene, box(0.08, 1.0, 12, 0xf5f5f5, { transparent: true, opacity: 0.7 }), 2.5, 0.5, 8);
  const ball = put(scene, new THREE.Mesh(new THREE.SphereGeometry(0.18, 10, 8), new THREE.MeshLambertMaterial({ color: 0xe6ff3a })), 2.5, 1, 7);
  // game corner: arcade cabinets, water cooler, plants
  const arcades = [];
  for (const ax of [14, 17]) {
    put(scene, box(1.6, 2.6, 1.2, 0x5b2a86), ax, 1.3, 1.6);
    arcades.push(put(scene, box(1.2, 0.9, 0.05, 0x6cb6ff, { emissive: 0x1a3a66 }), ax, 1.85, 2.22));
  }
  put(scene, cyl(0.45, 1.8, 0xcfe8ff), 21, 0.9, 5);
  for (const [x, z] of [[-21, -13], [21, -13], [21, 14], [-6, 14.5], [7.5, -1.5]]) {
    put(scene, cyl(0.45, 0.8, 0x9a6a3a, 10), x, 0.4, z);
    const leaves = put(scene, new THREE.Mesh(new THREE.SphereGeometry(0.9, 12, 10), new THREE.MeshLambertMaterial({ color: 0x2fb36a })), x, 1.4, z);
    leaves.castShadow = true;
  }
  return { desks, tv, ball, arcades };
}

// ---- a robot ------------------------------------------------------------------------------------------------------------------
function makeRobot(color) {
  const g = new THREE.Group();
  const body = box(0.95, 1.0, 0.7, color); body.position.y = 1.15; g.add(body);
  const head = box(1.0, 0.8, 0.8, 0xf7f7fb); head.position.y = 2.05; g.add(head);
  const face = box(0.8, 0.5, 0.02, 0x1b2233); face.position.set(0, 2.05, 0.41); g.add(face);
  for (const ex of [-0.18, 0.18]) {
    const eye = box(0.14, 0.14, 0.03, 0x7ff6ff, { emissive: 0x3fd0e0 }); eye.position.set(ex, 2.08, 0.43); g.add(eye);
  }
  const stalk = box(0.06, 0.3, 0.06, 0x9aa3b5); stalk.position.y = 2.6; g.add(stalk);
  const bulb = new THREE.Mesh(new THREE.SphereGeometry(0.11, 10, 8), new THREE.MeshLambertMaterial({ color, emissive: color, emissiveIntensity: 0.4 }));
  bulb.position.y = 2.8; g.add(bulb);
  const legs = [], arms = [];
  for (const lx of [-0.22, 0.22]) {
    const leg = new THREE.Group(); leg.position.set(lx, 0.65, 0);
    const l = box(0.26, 0.65, 0.3, 0x3a4256); l.position.y = -0.32; leg.add(l); g.add(leg); legs.push(leg);
  }
  for (const ax of [-0.6, 0.6]) {
    const arm = new THREE.Group(); arm.position.set(ax, 1.55, 0);
    const a = box(0.22, 0.7, 0.24, color); a.position.y = -0.33; arm.add(a); g.add(arm); arms.push(arm);
  }
  g.userData = { legs, arms, head, bulb };
  return g;
}

export function createOffice(container, { onPick }) {
  const scene = new THREE.Scene();
  scene.background = new THREE.Color(0x10171a);
  const renderer = new THREE.WebGLRenderer({ antialias: true });
  renderer.setPixelRatio(Math.min(window.devicePixelRatio || 1, 2));
  renderer.shadowMap.enabled = true; renderer.shadowMap.type = THREE.PCFSoftShadowMap;
  container.appendChild(renderer.domElement);
  const labels = document.createElement("div"); labels.className = "o3-labels"; container.appendChild(labels);

  const camera = new THREE.OrthographicCamera(-1, 1, 1, -1, 0.1, 400);
  camera.position.set(33, 34, 32); camera.lookAt(-1, 0, -2);   // aimed a little towards the back wall so the whole room fits
  scene.add(new THREE.HemisphereLight(0xffffff, 0x445566, 1.0));
  const sun = new THREE.DirectionalLight(0xffffff, 1.4);
  sun.position.set(18, 40, 22); sun.castShadow = true;
  sun.shadow.mapSize.set(2048, 2048);
  Object.assign(sun.shadow.camera, { left: -32, right: 32, top: 32, bottom: -32, near: 1, far: 120 });
  scene.add(sun);
  const office = buildOffice(scene);

  function resize() {
    const w = container.clientWidth, h = Math.max(320, Math.min(640, Math.round(w * 0.56)));
    renderer.setSize(w, h);
    const view = 16.5, aspect = w / h;   // half the visible height, in metres of office
    Object.assign(camera, { left: -view * aspect, right: view * aspect, top: view, bottom: -view });
    camera.zoom = aspect < 1.2 ? 0.7 : 1; camera.updateProjectionMatrix();
  }
  resize(); window.addEventListener("resize", resize);
  if (window.ResizeObserver) new ResizeObserver(() => resize()).observe(container);   // also when its screen is opened later

  const bots = new Map();   // key -> {group, label, bubble, x, z, path, place, spot, act, say, until, workSeen, arrived, emote, server, index}
  let model = null, hovered = null;

  function freeSpot(except) {
    const taken = new Set([...bots.values()].map((b) => b.spot).filter(Boolean));
    const options = SPOTS.filter((p) => !taken.has(p.id) && p.id !== except);
    return options[Math.floor(Math.random() * options.length)] || SPOTS[0];
  }
  function route(b, to, toDesk) {
    const pts = [];
    const fromDesk = b.place === "desk" && b.atDesk;
    if (fromDesk) { const d = office.desks[b.index]; pts.push({ x: d.x + 2.3, z: d.seat.z }, { x: d.x + 2.3, z: AISLE_Z }); }
    if (toDesk) { const d = office.desks[b.index]; pts.push({ x: d.x + 2.3, z: AISLE_Z }, { x: d.x + 2.3, z: d.seat.z }, { x: d.seat.x, z: d.seat.z }); }
    else pts.push({ x: to.x, z: to.z });
    return pts;
  }
  function goTo(b, place, spot) {
    const toDesk = place === "desk";
    b.path = route(b, spot, toDesk);
    b.place = place; b.atDesk = false;
    b.spot = spot && !toDesk ? spot.id : null; b.act = spot && !toDesk ? spot.act : null; b.say = spot && !toDesk ? spot.say : "";
    b.face = spot && !toDesk ? spot.face : Math.PI; b.sit = !!(spot && spot.sit) || toDesk;
    if (reduceMotion) { const last = b.path[b.path.length - 1]; b.x = last.x; b.z = last.z; b.path = []; b.atDesk = toDesk; }
  }

  function sync(m) {
    model = m;
    const t = now();
    m.agents.forEach((a, i) => {
      let b = bots.get(a.key);
      if (!b) {
        const group = makeRobot(COLORS[a.key] || 0x888888); scene.add(group);
        group.traverse((o) => { o.userData.key = a.key; });
        const label = document.createElement("div"); label.className = "o3-label"; labels.appendChild(label);
        const bubble = document.createElement("div"); bubble.className = "o3-bubble"; bubble.hidden = true; labels.appendChild(bubble);
        b = { key: a.key, group, label, bubble, index: i, path: [], workSeen: -Infinity, until: t + 6 + Math.random() * 14 };
        const working = a.state === "working", spot = working ? null : freeSpot();
        b.place = working ? "desk" : "lounge"; b.spot = spot ? spot.id : null; b.act = spot ? spot.act : null; b.say = spot ? spot.say : "";
        const at = working ? office.desks[i].seat : spot;
        b.x = at.x; b.z = at.z; b.face = spot ? spot.face : Math.PI; b.sit = working || !!(spot && spot.sit); b.atDesk = working;
        bots.set(a.key, b);
      }
      b.index = i; b.server = a; b.label.textContent = a.name;
      if (a.state === "working") b.workSeen = t;
      const routine = a.key === "chief";   // Chief's half-minute check is his rounds, not a trip to the desk
      if (!routine && a.state !== "working" && a.idle_for != null && a.idle_for < 3 && a.last_task !== b.lastTask) { b.lastTask = a.last_task; b.workSeen = t; }
      const settling = b.place === "desk" && (b.path.length || t - (b.arrived || 0) < 3);
      const wantsDesk = a.state === "working" || t - b.workSeen < 4 || settling;
      if (wantsDesk && b.place !== "desk") goTo(b, "desk", null);
      if (!wantsDesk && b.place === "desk") { const sp = freeSpot(); goTo(b, "lounge", sp); b.until = t + 8 + Math.random() * 18; }
    });
  }

  function step(dt, t) {
    for (const b of bots.values()) {
      if (b.place === "lounge" && !b.path.length && t > b.until) { const sp = freeSpot(b.spot); goTo(b, "lounge", sp); b.until = t + 8 + Math.random() * 18; }
      b.moving = b.path.length > 0;
      if (b.moving) {
        const next = b.path[0], speed = b.place === "desk" ? 9 : 4.5;
        const dx = next.x - b.x, dz = next.z - b.z, d = Math.hypot(dx, dz), s = speed * dt;
        b.heading = Math.atan2(dx, dz);
        if (d <= s) {
          b.x = next.x; b.z = next.z; b.path.shift();
          if (!b.path.length && b.place === "desk") { b.atDesk = true; b.arrived = t; }
        } else { b.x += (dx / d) * s; b.z += (dz / d) * s; }
      }
      const g = b.group, u = g.userData;
      const sitting = !b.moving && b.sit;
      g.position.set(b.x, sitting ? -0.35 : 0, b.z);
      const targetRot = b.moving ? b.heading : (b.place === "desk" ? Math.PI : b.face);
      g.rotation.y += (((targetRot - g.rotation.y + Math.PI * 3) % (Math.PI * 2)) - Math.PI) * Math.min(1, dt * 10);
      const swing = b.moving && !reduceMotion ? Math.sin(t * 12) * 0.6 : 0;
      u.legs[0].rotation.x = sitting ? -1.4 : swing; u.legs[1].rotation.x = sitting ? -1.4 : -swing;
      const typing = b.place === "desk" && b.atDesk && b.server && b.server.state === "working";
      const waving = b.emote && b.emote.until > t;
      u.arms[0].rotation.x = typing ? -1.1 + Math.sin(t * 18) * 0.15 : -swing * 0.8;
      u.arms[1].rotation.x = typing ? -1.1 + Math.cos(t * 18) * 0.15 : swing * 0.8;
      u.arms[1].rotation.z = waving ? 2.6 + Math.sin(t * 10) * 0.3 : 0;
      if (b.act === "coffee" && !b.moving) u.arms[0].rotation.x = -1.2;
      if (b.act === "arcade" && !b.moving) { u.arms[0].rotation.x = -1.0 + Math.sin(t * 9) * 0.2; u.arms[1].rotation.x = -1.0 - Math.sin(t * 9) * 0.2; }
      u.bulb.material.emissiveIntensity = typing ? 0.6 + Math.sin(t * 6) * 0.4 : 0.3;
      g.scale.setScalar(hovered === b.key ? 1.12 : 1);
    }
  }

  const v = new THREE.Vector3();
  function placeHtml(t) {
    const rect = renderer.domElement.getBoundingClientRect(), cw = rect.width, ch = rect.height;
    for (const b of bots.values()) {
      v.set(b.x, (b.moving || !b.sit ? 0 : -0.35) + 3.3, b.z).project(camera);
      const x = (v.x * 0.5 + 0.5) * cw, y = (-v.y * 0.5 + 0.5) * ch;
      b.screen = { x, y };
      v.set(b.x, (b.moving || !b.sit ? 1.4 : 1.05), b.z).project(camera);
      b.bodyScreen = { x: (v.x * 0.5 + 0.5) * cw, y: (-v.y * 0.5 + 0.5) * ch };
      b.label.style.transform = `translate(${x}px, ${y}px) translate(-50%, -100%)`;
      b.label.classList.toggle("hot", hovered === b.key);
      const a = b.server;
      let text = "", kind = "";
      if (b.emote && b.emote.until > t) { text = b.emote.text; kind = "say"; }
      else if (a && a.state === "working" && b.atDesk) { text = a.text; kind = "work"; }
      else if (b.place === "desk" && b.path.length) { text = "!"; kind = "rush"; }
      else if (b.place === "desk" && b.atDesk && a) { text = `Done: ${a.last_task || "task"}`; kind = "done"; }
      else if (hovered === b.key) { text = b.say || ""; kind = "hover"; }
      b.bubble.hidden = !text;
      if (text) {
        if (b.bubble.textContent !== text) b.bubble.textContent = text;
        b.bubble.className = `o3-bubble ${kind}`;
        b.bubble.style.transform = `translate(${x}px, ${y - 22}px) translate(-50%, -100%)`;
      }
    }
  }

  function animateRoom(t) {
    office.desks.forEach((d, i) => {
      const a = model && model.agents[i], b = a && bots.get(a.key);
      const on = a && a.state === "working" && b && b.atDesk;
      d.screen.material.color.setHex(on ? 0x7bf0a0 : 0x2b3550);
      d.screen.material.emissive.setHex(on ? 0x2f9a5a : 0x000000);
      if (a) d.mat.material.color.setHex(COLORS[a.key] || 0xffffff);
    });
    office.tv.material.emissive.setHex([0x0d1a33, 0x1a0d33, 0x0d2a22][Math.floor(t * 0.8) % 3]);
    office.arcades.forEach((s, k) => s.material.emissive.setHex(Math.floor(t * 3 + k) % 2 ? 0x1a3a66 : 0x664a1a));
    const players = ["pong1", "pong2"].every((id) => [...bots.values()].some((b) => b.spot === id && !b.moving));
    office.ball.visible = players;
    if (players) { const k = (t * 0.7) % 2, f = k < 1 ? k : 2 - k; office.ball.position.set(-1.2 + f * 7.4, 1 + Math.sin(f * Math.PI) * 1.4, 7); }
  }

  // hover and click
  const ray = new THREE.Raycaster(), mouse = new THREE.Vector2();
  function pick(evt) {
    const r = renderer.domElement.getBoundingClientRect();
    mouse.set(((evt.clientX - r.left) / r.width) * 2 - 1, -((evt.clientY - r.top) / r.height) * 2 + 1);
    ray.setFromCamera(mouse, camera);
    const hit = ray.intersectObjects([...bots.values()].map((b) => b.group), true)[0];
    return hit ? hit.object.userData.key : null;
  }
  renderer.domElement.addEventListener("mousemove", (e) => { hovered = pick(e); renderer.domElement.style.cursor = hovered ? "pointer" : "default"; });
  renderer.domElement.addEventListener("mouseleave", () => { hovered = null; });
  const hush = () => { for (const b of bots.values()) b.emote = null; };
  renderer.domElement.addEventListener("click", (e) => { const k = pick(e); if (k) onPick(k); else hush(); });   // a click on the floor closes the bubble

  let last = now();
  (function frame() {
    const t = now(), dt = Math.min(0.1, t - last); last = t;
    step(dt, t); animateRoom(t);
    renderer.render(scene, camera); placeHtml(t);
    requestAnimationFrame(frame);
  })();

  return {
    sync,
    status(key) {
      const b = bots.get(key), a = b && b.server;
      if (!a) return "";
      if (a.state === "working") return b.atDesk ? `Working: ${a.text}` : "Hurrying to the desk for a new task";
      if (b.place === "desk") return "Finishing up at the desk";
      return b.path.length ? `On a break: on the way (${b.say})` : `On a break: ${b.say}`;
    },
    say(key, text) {   // one robot talks at a time, for a few seconds
      const b = bots.get(key);
      if (!b) return;
      hush();
      b.emote = { text, until: now() + Math.min(6, 3 + text.length / 25) };
    },
    speaking(key) { const b = bots.get(key); return !!(b && b.emote && b.emote.until > now()); },
    hush,
    agents() {
      return [...bots.values()].map((b) => ({ key: b.key, x: +b.x.toFixed(2), z: +b.z.toFixed(2), place: b.place, act: b.act,
        moving: b.path.length > 0, atDesk: b.place === "desk" && b.atDesk }));
    },
    screenPos(key) { const b = bots.get(key); const r = renderer.domElement.getBoundingClientRect(); return b && b.bodyScreen ? { x: r.left + b.bodyScreen.x, y: r.top + b.bodyScreen.y } : null; },
  };
}

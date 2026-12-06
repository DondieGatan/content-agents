// Agent HQ: the 3D office. A bright, modern tech office: every agent has its own cubicle with a curved monitor, there is a lounge with
// a big wall screen, a café with an espresso machine and food, a ping-pong table and an arcade corner. Idle robots hang out in the
// shared areas; a robot with a task walks to its own cubicle (around the furniture, never through it), sits down and its monitor
// lights up. Drag to turn the camera, scroll to zoom, right-drag to move.
// Loaded as a module by app.js; three.js is kept in static/vendor (see the import map in index.html).
import * as THREE from "three";
import { OrbitControls } from "/static/vendor/OrbitControls.js";

const COLORS = {
  reel: 0xe0793f, splice: 0xc45ab3, montage: 0xff8fab, toon: 0xff6f3c, echo: 0x5fd4f0, proof: 0x4f9fd6, frame: 0xe3b341,
  quill: 0x6a7fd1, scout: 0x59b36b, judge: 0xb84a62, clock: 0x3d9a9a, postie: 0xd1b44a, chief: 0x3b4f8f, lookout: 0x7fb069,
};
// the shared areas: where idle robots go, what they do there, and where they look (an angle in radians)
const SPOTS = [
  { id: "coffee1", x: -18.6, z: 3.4, act: "coffee", say: "making an espresso", face: Math.PI },
  { id: "coffee2", x: -16.0, z: 3.4, act: "coffee", say: "making an espresso", face: Math.PI },
  { id: "bar1", x: -13.05, z: 7.5, act: "chat", say: "having a snack at the café bar", face: 0 },
  { id: "bar2", x: -10.75, z: 7.5, act: "chat", say: "having a snack at the café bar", face: 0 },
  { id: "pong1", x: -2.0, z: 7.0, act: "pong", say: "playing ping-pong", face: Math.PI / 2 },
  { id: "pong2", x: 7.0, z: 7.0, act: "pong", say: "playing ping-pong", face: -Math.PI / 2 },
  { id: "arcade1", x: 14.0, z: 3.0, act: "arcade", say: "playing the arcade", face: Math.PI },
  { id: "arcade2", x: 17.0, z: 3.0, act: "arcade", say: "playing the arcade", face: Math.PI },
  { id: "sofa1", x: 10.6, z: -6.0, act: "tv", say: "watching the big screen", face: Math.PI, sit: true },
  { id: "sofa2", x: 12.6, z: -6.0, act: "tv", say: "watching the big screen", face: Math.PI, sit: true },
  { id: "sofa3", x: 14.6, z: -6.0, act: "tv", say: "watching the big screen", face: Math.PI, sit: true },
  { id: "bean1", x: 19.2, z: -8.2, act: "tv", say: "relaxing in the armchair", face: -Math.PI * 0.75, sit: true },
];
const ROOM = { x0: -22.4, x1: 22.4, z0: -14.4, z1: 16.4, h: 4.2 };
const now = () => performance.now() / 1000;
const reduceMotion = window.matchMedia && window.matchMedia("(prefers-reduced-motion: reduce)").matches;

// ---- materials ----------------------------------------------------------------------------------------------------------------
function seeded(seed) { let s = seed >>> 0; return () => ((s = (s * 1664525 + 1013904223) >>> 0) / 4294967296); }
function canvasTex(w, h, draw, rx = 1, ry = 1, smooth = false) {
  const c = document.createElement("canvas"); c.width = w; c.height = h;
  const g = c.getContext("2d"); draw(g, w, h);
  const t = new THREE.CanvasTexture(c);
  t.colorSpace = THREE.SRGBColorSpace; t.wrapS = t.wrapT = THREE.RepeatWrapping; t.repeat.set(rx, ry); t.anisotropy = 8;
  if (!smooth) { t.magFilter = THREE.NearestFilter; }
  t.userData = { canvas: c, g };
  return t;
}
function MAT() {
  const m = (o) => new THREE.MeshStandardMaterial({ roughness: 0.6, metalness: 0, ...o });
  const glow = (color, k = 1.6) => new THREE.MeshStandardMaterial({ color, emissive: color, emissiveIntensity: k, roughness: 0.4 });
  return {
    floor: m({ map: canvasTex(128, 128, (g, w, h) => {
      const r = seeded(4); g.fillStyle = "#e3e6ea"; g.fillRect(0, 0, w, h);
      for (let k = 0; k < 900; k++) { g.fillStyle = `rgba(120,130,145,${0.03 + r() * 0.04})`; g.fillRect(r() * w, r() * h, 1, 1); }
      g.fillStyle = "rgba(150,158,170,0.35)"; g.fillRect(0, 0, w, 1); g.fillRect(0, 0, 1, h);
    }, 11, 7.5, true), roughness: 0.32 }),
    wall: m({ color: 0xf4f6f8, roughness: 0.9 }),
    white: m({ color: 0xf7f8fa, roughness: 0.45 }),
    offwhite: m({ color: 0xe9ecef, roughness: 0.6 }),
    panel: m({ color: 0xd5dae0, roughness: 0.95 }),               // acoustic fabric of the cubicles
    frosted: new THREE.MeshStandardMaterial({ color: 0xeaf4fb, transparent: true, opacity: 0.45, roughness: 0.1 }),
    glass: new THREE.MeshStandardMaterial({ color: 0xbfe6ff, transparent: true, opacity: 0.22, roughness: 0.05, metalness: 0.1 }),
    metal: m({ color: 0xa7adb5, roughness: 0.35, metalness: 0.8 }),
    steel: m({ color: 0xc9ced4, roughness: 0.25, metalness: 0.9 }),
    dark: m({ color: 0x23272e, roughness: 0.5 }),
    black: m({ color: 0x14171c, roughness: 0.35 }),
    mesh: m({ color: 0x5b6169, roughness: 0.9 }),
    fabric: m({ color: 0x9ba3ad, roughness: 1 }),
    fabric2: m({ color: 0x858d97, roughness: 1 }),
    wood: m({ map: canvasTex(32, 32, (g) => { const r = seeded(3); g.fillStyle = "#c79a6b"; g.fillRect(0, 0, 32, 32);
      for (let y = 0; y < 32; y += 2) { g.fillStyle = `rgba(110,70,40,${0.05 + r() * 0.08})`; g.fillRect(0, y, 32, 1); } }), roughness: 0.55 }),
    pot: m({ color: 0xf2f2f2, roughness: 0.5 }),
    potDark: m({ color: 0x2d3138, roughness: 0.5 }),
    soil: m({ color: 0x3e2d22 }),
    leaf: [m({ color: 0x2f8a3e, side: THREE.DoubleSide, flatShading: true }), m({ color: 0x3fa34d, side: THREE.DoubleSide, flatShading: true }),
           m({ color: 0x23733a, side: THREE.DoubleSide, flatShading: true })],
    ledBlue: glow(0x49c6ff), ledGreen: glow(0x39e58c), ledWarm: glow(0xffd28a, 1.2),
    sky: new THREE.MeshStandardMaterial({ color: 0xffffff, emissive: 0xe8f4ff, emissiveIntensity: 0.9, roughness: 0.1 }),
    pingpong: m({ map: canvasTex(28, 16, (g) => { g.fillStyle = "#1d4f8c"; g.fillRect(0, 0, 28, 16); g.fillStyle = "#fff";
      g.fillRect(0, 0, 28, 1); g.fillRect(0, 15, 28, 1); g.fillRect(0, 0, 1, 16); g.fillRect(27, 0, 1, 16); g.fillRect(0, 7, 28, 1); }), roughness: 0.5 }),
    rug: m({ color: 0xc5ccd4, roughness: 1 }),
    gold: m({ color: 0xd9a24a, roughness: 0.6 }),
    crust: m({ color: 0xc27a2c, roughness: 0.7 }),
    icingPink: m({ color: 0xf28cb8, roughness: 0.4 }), icingChoc: m({ color: 0x5a3320, roughness: 0.4 }),
    bread: m({ color: 0xe9cf9a }), lettuce: m({ color: 0x6fbf4a }), tomato: m({ color: 0xd9412b }), cheese: m({ color: 0xf2c94c }),
    cake: m({ color: 0xf6e7d0 }), cream: m({ color: 0xfff8ee }), berry: m({ color: 0xb3123a }),
    apple: m({ color: 0xd8342b, roughness: 0.4 }), orange: m({ color: 0xf28a1d, roughness: 0.6 }), banana: m({ color: 0xf2d43c }),
    coffee: m({ color: 0x3b2314, roughness: 0.3 }), beans: m({ color: 0x4a2a16, roughness: 0.7 }),
  };
}

let M = null;
const asMat = (mat) => (typeof mat === "number" ? new THREE.MeshStandardMaterial({ color: mat, roughness: 0.6 }) : mat);
function box(w, h, d, mat) { const o = new THREE.Mesh(new THREE.BoxGeometry(w, h, d), asMat(mat)); o.castShadow = true; o.receiveShadow = true; return o; }
function cyl(rt, rb, h, mat, seg = 18) { const o = new THREE.Mesh(new THREE.CylinderGeometry(rt, rb, h, seg), asMat(mat)); o.castShadow = true; o.receiveShadow = true; return o; }
function sph(r, mat, ws = 14, hs = 10) { const o = new THREE.Mesh(new THREE.SphereGeometry(r, ws, hs), asMat(mat)); o.castShadow = true; return o; }
function torus(r, t, mat, arc = Math.PI * 2) { const o = new THREE.Mesh(new THREE.TorusGeometry(r, t, 10, 20, arc), asMat(mat)); o.castShadow = true; return o; }
function put(parent, mesh, x, y, z, ry = 0) { mesh.position.set(x, y, z); mesh.rotation.y = ry; parent.add(mesh); return mesh; }
function group(parent, x, z, ry = 0, y = 0) { const g = new THREE.Group(); g.position.set(x, y, z); g.rotation.y = ry; parent.add(g); return g; }

// ---- walking: a grid over the floor; furniture blocks its cells, robots walk the shortest free way ------------------------------
const CELL = 0.5, PAD = 0.45;
const GW = Math.ceil((ROOM.x1 - ROOM.x0) / CELL), GD = Math.ceil((ROOM.z1 - ROOM.z0) / CELL);
let blocked = new Uint8Array(GW * GD);
const cellOf = (x, z) => [Math.max(0, Math.min(GW - 1, Math.floor((x - ROOM.x0) / CELL))), Math.max(0, Math.min(GD - 1, Math.floor((z - ROOM.z0) / CELL)))];
const centre = (i, j) => ({ x: ROOM.x0 + (i + 0.5) * CELL, z: ROOM.z0 + (j + 0.5) * CELL });
function solid(x, z, w, d, pad = PAD) {   // a footprint, centred on (x, z), w along x and d along z
  const [i0, j0] = cellOf(x - w / 2 - pad, z - d / 2 - pad), [i1, j1] = cellOf(x + w / 2 + pad, z + d / 2 + pad);
  for (let i = i0; i <= i1; i++) for (let j = j0; j <= j1; j++) blocked[j * GW + i] = 1;
}
const free = (i, j) => i >= 0 && j >= 0 && i < GW && j < GD && !blocked[j * GW + i];
function nearestFree(i, j) {
  if (free(i, j)) return [i, j];
  for (let r = 1; r < 12; r++) for (let di = -r; di <= r; di++) for (const dj of [-r, r]) {
    if (free(i + di, j + dj)) return [i + di, j + dj];
    if (free(i + dj, j + di)) return [i + dj, j + di];
  }
  return [i, j];
}
function lineFree(a, b) {   // can a robot walk straight from a to b?
  const steps = Math.ceil(Math.hypot(b.x - a.x, b.z - a.z) / (CELL * 0.5));
  for (let s = 1; s < steps; s++) {
    const [i, j] = cellOf(a.x + (b.x - a.x) * s / steps, a.z + (b.z - a.z) * s / steps);
    if (!free(i, j)) return false;
  }
  return true;
}
function findPath(from, to) {
  const [si, sj] = nearestFree(...cellOf(from.x, from.z)), [ti, tj] = nearestFree(...cellOf(to.x, to.z));
  const start = sj * GW + si, goal = tj * GW + ti;
  const g = new Float32Array(GW * GD).fill(Infinity), came = new Int32Array(GW * GD).fill(-1), done = new Uint8Array(GW * GD);
  const open = [start]; g[start] = 0;
  const h = (k) => Math.hypot((k % GW) - ti, Math.floor(k / GW) - tj);
  while (open.length) {
    let bi = 0;
    for (let k = 1; k < open.length; k++) if (g[open[k]] + h(open[k]) < g[open[bi]] + h(open[bi])) bi = k;
    const cur = open.splice(bi, 1)[0];
    if (cur === goal) break;
    done[cur] = 1;
    const ci = cur % GW, cj = Math.floor(cur / GW);
    for (const [di, dj] of [[1, 0], [-1, 0], [0, 1], [0, -1], [1, 1], [1, -1], [-1, 1], [-1, -1]]) {
      const ni = ci + di, nj = cj + dj;
      if (!free(ni, nj) || (di && dj && (!free(ci + di, cj) || !free(ci, cj + dj)))) continue;   // no cutting corners
      const nk = nj * GW + ni;
      if (done[nk]) continue;
      const cost = g[cur] + (di && dj ? 1.414 : 1);
      if (cost < g[nk]) { g[nk] = cost; came[nk] = cur; if (!open.includes(nk)) open.push(nk); }
    }
  }
  if (came[goal] === -1 && goal !== start) return [{ x: to.x, z: to.z }];   // nowhere to go: step straight (should not happen)
  const cells = [];
  for (let k = goal; k !== -1 && k !== start; k = came[k]) cells.push(centre(k % GW, Math.floor(k / GW)));
  cells.reverse();
  const pts = [], all = [from, ...cells, { x: to.x, z: to.z }];
  let a = all[0];
  for (let k = 1; k < all.length; k++) {   // pull the string: keep only the turns
    if (k === all.length - 1 || !lineFree(a, all[k + 1])) { pts.push(all[k]); a = all[k]; }
  }
  return pts;
}

// ---- screens with moving pictures --------------------------------------------------------------------------------------------
function screenTex(w, h) { const t = canvasTex(w, h, () => {}, 1, 1, true); t.wrapS = t.wrapT = THREE.ClampToEdgeWrapping; return t; }
function drawWall(t, m, time) {   // the big screen: the team's live board
  const { g, canvas } = t.userData, W = canvas.width, H = canvas.height;
  g.fillStyle = "#0b1220"; g.fillRect(0, 0, W, H);
  g.fillStyle = "#7c5cff"; g.fillRect(0, 0, W, 34);
  g.fillStyle = "#fff"; g.font = "bold 20px sans-serif"; g.fillText("AGENT HQ · LIVE", 14, 24);
  const posts = (m && m.posts) || [], agents = (m && m.agents) || [];
  const stat = (x, label, value, color) => { g.fillStyle = "#16203a"; g.fillRect(x, 48, 150, 70); g.fillStyle = color; g.font = "bold 30px sans-serif"; g.fillText(String(value), x + 12, 92);
    g.fillStyle = "#9fb0d0"; g.font = "13px sans-serif"; g.fillText(label, x + 12, 110); };
  stat(14, "waiting for you", posts.filter((p) => ["ready_for_approval", "blocked"].includes(p.status)).length, "#fbbf24");
  stat(176, "scheduled", posts.filter((p) => p.status === "scheduled").length, "#60a5fa");
  stat(338, "agents working", agents.filter((a) => a.state === "working").length, "#34d399");
  g.fillStyle = "#9fb0d0"; g.font = "13px sans-serif"; g.fillText("ACTIVITY", 14, 146);
  for (let k = 0; k < 24; k++) {   // a moving bar chart
    const v = 0.35 + 0.3 * Math.sin(time * 0.8 + k * 0.6) + 0.2 * Math.sin(time * 1.7 + k);
    g.fillStyle = k % 6 === 0 ? "#f472b6" : "#7c5cff"; g.fillRect(14 + k * 20, H - 18 - v * 90, 14, v * 90);
  }
  const working = agents.filter((a) => a.state === "working").slice(0, 4);
  g.font = "14px sans-serif";
  working.forEach((a, k) => { g.fillStyle = "#34d399"; g.fillText(`● ${a.name}: ${String(a.text).slice(0, 26)}`, W - 250, 60 + k * 22); });
  if (!working.length) { g.fillStyle = "#6b7896"; g.fillText("Everyone is on a break", W - 250, 60); }
  t.needsUpdate = true;
}
function drawArcade(t, time, k) {   // a tiny space game
  const { g, canvas } = t.userData, W = canvas.width, H = canvas.height;
  g.fillStyle = "#05030f"; g.fillRect(0, 0, W, H);
  for (let s = 0; s < 30; s++) { g.fillStyle = "#ffffff"; g.fillRect((s * 37 + k * 13) % W, (s * 23 + time * 30 * (1 + (s % 3))) % H, 1, 1); }
  const colors = ["#ff4d6d", "#ffd23f", "#3bceac", "#5e60ce"];
  for (let r = 0; r < 3; r++) for (let c = 0; c < 6; c++) {
    const x = 8 + c * 10 + Math.sin(time * 2 + r) * 6, y = 6 + r * 9;
    g.fillStyle = colors[(r + c + k) % 4]; g.fillRect(x, y, 6, 4); g.fillRect(x + 1, y + 4, 1, 2); g.fillRect(x + 4, y + 4, 1, 2);
  }
  const px = W / 2 + Math.sin(time * 1.6 + k) * (W / 2 - 8);
  g.fillStyle = "#3bceac"; g.fillRect(px - 4, H - 8, 8, 3); g.fillRect(px - 1, H - 11, 2, 3);
  g.fillStyle = "#ffd23f"; g.fillRect(px - 0.5, H - 14 - ((time * 60) % (H - 20)), 1, 3);
  g.fillStyle = "#fff"; g.font = "6px monospace"; g.fillText(`SCORE ${Math.floor(time * 37 + k * 500) % 99999}`, 2, H - 1);
  t.needsUpdate = true;
}
function drawCode(t, time, seed) {   // what a working agent's monitor shows
  const { g, canvas } = t.userData, W = canvas.width, H = canvas.height, r = seeded(seed + Math.floor(time * 2));
  g.fillStyle = "#0d1526"; g.fillRect(0, 0, W, H);
  for (let y = 0; y < 9; y++) { g.fillStyle = ["#7c5cff", "#34d399", "#60a5fa", "#e5e7eb"][Math.floor(r() * 4)]; g.fillRect(4 + r() * 10, 4 + y * 6, 10 + r() * 60, 2); }
  t.needsUpdate = true;
}

// ---- furniture ----------------------------------------------------------------------------------------------------------------
function plant(parent, x, z, size = 1, seed = 1, dark = false) {
  const g = group(parent, x, z), r = seeded(seed);
  put(g, cyl(0.4 * size, 0.3 * size, 0.8 * size, dark ? M.potDark : M.pot, 18), 0, 0.4 * size, 0);
  put(g, cyl(0.36 * size, 0.36 * size, 0.04, M.soil, 14), 0, 0.79 * size, 0);
  for (let k = 0; k < 9; k++) {   // big leaves on stems, like a monstera
    const a = (k / 9) * Math.PI * 2 + r(), lean = 0.5 + r() * 0.6, len = (0.9 + r() * 0.6) * size;
    const stem = put(g, cyl(0.02, 0.02, len, M.leaf[2], 5), Math.sin(a) * 0.25 * len * lean, 0.8 * size + len * 0.45, Math.cos(a) * 0.25 * len * lean);
    stem.rotation.set(Math.cos(a) * lean * 0.7, 0, -Math.sin(a) * lean * 0.7);
    const leaf = new THREE.Mesh(new THREE.CircleGeometry(0.32 * size, 7), M.leaf[k % 3]);
    leaf.scale.set(1, 1.5, 1); leaf.castShadow = true;
    leaf.position.set(Math.sin(a) * 0.55 * len * lean, 0.8 * size + len * 0.95, Math.cos(a) * 0.55 * len * lean);
    leaf.rotation.set(-Math.PI / 2 + lean * 0.9, a, 0); g.add(leaf);
  }
  solid(x, z, 0.8 * size, 0.8 * size, 0.3);
  return g;
}
function chairAt(parent, x, z, ry = 0) {
  const g = group(parent, x, z, ry);
  put(g, box(0.95, 0.16, 0.9, M.mesh), 0, 0.68, 0);
  const back = put(g, box(0.9, 1.0, 0.1, M.mesh), 0, 1.25, 0.47); back.rotation.x = -0.12;
  put(g, box(0.92, 0.06, 0.06, M.dark), 0, 1.76, 0.52);
  for (const sx of [-0.5, 0.5]) put(g, box(0.06, 0.3, 0.6, M.dark), sx, 0.86, 0.05);
  put(g, cyl(0.05, 0.05, 0.5, M.metal, 8), 0, 0.38, 0);
  for (let k = 0; k < 5; k++) { const leg = put(g, box(0.07, 0.05, 0.5, M.dark), 0, 0.08, 0, (k / 5) * Math.PI * 2); leg.translateZ(0.25); }
  return g;
}
function curvedMonitor(parent, x, y, z, screenMat) {
  const g = group(parent, x, z, 0, y);
  const arc = 0.9, R = 1.9;
  const shell = new THREE.Mesh(new THREE.CylinderGeometry(R, R, 0.72, 24, 1, true, Math.PI - arc / 2, arc), M.black);
  shell.material.side = THREE.DoubleSide; shell.position.set(0, 0.62, R - 0.05); shell.castShadow = true; g.add(shell);
  const scr = new THREE.Mesh(new THREE.CylinderGeometry(R - 0.03, R - 0.03, 0.64, 24, 1, true, Math.PI - arc / 2 + 0.02, arc - 0.04), screenMat);
  scr.material.side = THREE.BackSide; scr.position.set(0, 0.62, R - 0.05); g.add(scr);
  put(g, box(0.1, 0.32, 0.1, M.metal), 0, 0.18, -0.02);
  put(g, box(0.5, 0.03, 0.32, M.metal), 0, 0.02, 0.0);
  return { g, scr };
}
function espressoMachine(parent, x, y, z) {
  const g = group(parent, x, z, 0, y);
  put(g, box(1.7, 1.0, 0.85, M.steel), 0, 0.5, 0);
  put(g, box(1.72, 0.12, 0.87, M.black), 0, 1.06, 0);
  for (let k = 0; k < 4; k++) put(g, cyl(0.1, 0.08, 0.16, M.white, 12), -0.6 + k * 0.4, 1.2, 0);    // cups warming on top
  put(g, box(1.5, 0.4, 0.04, M.black), 0, 0.72, 0.44);                                                     // front panel
  for (const gx of [-0.45, 0.45]) {
    put(g, cyl(0.14, 0.14, 0.2, M.metal, 14), gx, 0.6, 0.5);                                             // group head
    const pf = put(g, cyl(0.12, 0.1, 0.1, M.dark, 14), gx, 0.46, 0.52);                                  // portafilter
    put(g, box(0.06, 0.06, 0.4, M.black), gx, 0.46, 0.75);                                               // its handle
    put(g, cyl(0.08, 0.07, 0.13, M.white, 12), gx, 0.17, 0.52);                                          // a cup under it
    put(g, cyl(0.07, 0.07, 0.01, M.coffee, 12), gx, 0.235, 0.52);
    void pf;
  }
  for (const gx of [-0.25, 0.25]) {   // pressure gauges
    const face = put(g, cyl(0.09, 0.09, 0.03, M.white, 16), gx, 0.85, 0.45); face.rotation.x = Math.PI / 2;
    put(g, box(0.01, 0.07, 0.01, M.tomato), gx, 0.87, 0.47);
  }
  const wand = put(g, cyl(0.02, 0.02, 0.5, M.metal, 6), 0.78, 0.45, 0.45); wand.rotation.z = 0.2;
  put(g, box(1.5, 0.06, 0.5, M.metal), 0, 0.09, 0.45);                                                     // drip tray
  for (let k = 0; k < 7; k++) put(g, box(0.02, 0.01, 0.46, M.black), -0.6 + k * 0.2, 0.125, 0.45);
  // a grinder with beans next to it
  const gr = group(g, -1.25, 0);
  put(gr, box(0.5, 0.65, 0.5, M.black), 0, 0.33, 0);
  put(gr, cyl(0.22, 0.12, 0.45, M.glass, 14), 0, 0.88, 0);
  put(gr, cyl(0.17, 0.11, 0.3, M.beans, 14), 0, 0.82, 0);
  return g;
}
function croissant(parent, x, y, z, ry = 0) { const c = put(parent, torus(0.13, 0.07, M.crust, Math.PI * 1.2), x, y, z, ry); c.rotation.x = Math.PI / 2; c.scale.set(1, 1, 0.8); }
function donut(parent, x, y, z, icing) {
  const d = put(parent, torus(0.1, 0.055, M.gold), x, y, z); d.rotation.x = Math.PI / 2;
  const i = put(parent, torus(0.1, 0.045, icing), x, y + 0.03, z); i.rotation.x = Math.PI / 2; i.scale.set(1, 1, 0.6);
}
function muffin(parent, x, y, z) { put(parent, cyl(0.1, 0.08, 0.12, M.paper || M.white, 12), x, y + 0.06, z); put(parent, sph(0.12, M.icingChoc, 12, 8), x, y + 0.14, z).scale.y = 0.7; }
function sandwich(parent, x, y, z, ry) {
  const g = group(parent, x, z, ry, y);
  const tri = (h, mat, yy) => { const s = new THREE.Mesh(new THREE.CylinderGeometry(0.22, 0.22, h, 3), mat); s.position.y = yy; s.castShadow = true; g.add(s); };
  tri(0.05, M.bread, 0.03); tri(0.03, M.lettuce, 0.07); tri(0.025, M.tomato, 0.095); tri(0.025, M.cheese, 0.12); tri(0.05, M.bread, 0.16);
}

// ---- the building ---------------------------------------------------------------------------------------------------------------
function buildOffice(scene) {
  M = MAT();
  blocked = new Uint8Array(GW * GD);
  const W = ROOM.x1 - ROOM.x0, D = ROOM.z1 - ROOM.z0;
  const floor = put(scene, new THREE.Mesh(new THREE.BoxGeometry(W, 0.3, D), M.floor), (ROOM.x0 + ROOM.x1) / 2, -0.15, (ROOM.z0 + ROOM.z1) / 2);
  floor.receiveShadow = true;
  const plinth = put(scene, box(W + 1.6, 0.5, D + 1.6, 0xb7bcc3), (ROOM.x0 + ROOM.x1) / 2, -0.55, (ROOM.z0 + ROOM.z1) / 2); plinth.castShadow = false;
  // the outer edge of the floor is a wall: keep robots off it
  for (let i = 0; i < GW; i++) { blocked[i] = 1; blocked[(GD - 1) * GW + i] = 1; }
  for (let j = 0; j < GD; j++) { blocked[j * GW] = 1; blocked[j * GW + GW - 1] = 1; }

  // four white walls with LED strips; the ones between the camera and the room hide themselves
  const walls = [];
  const wall = (x, z, w, d, side, led) => {
    const g = new THREE.Group(); scene.add(g);
    const along = w > d, inset = (side === "back" || side === "left") ? 0.22 : -0.22;
    put(g, box(w, ROOM.h, d, M.wall), x, ROOM.h / 2, z);
    const lx = along ? x : x + inset, lz = along ? z + inset : z;
    put(g, box(along ? w - 0.6 : 0.05, 0.06, along ? 0.05 : d - 0.6, led), lx, ROOM.h - 0.25, lz);       // LED strip at the top
    put(g, box(along ? w - 0.6 : 0.05, 0.05, along ? 0.05 : d - 0.6, led), lx, 0.12, lz);                // and a softer one at the floor
    walls.push({ group: g, side });
    return g;
  };
  const back = wall(0, ROOM.z0, W + 0.4, 0.4, "back", M.ledBlue);
  const left = wall(ROOM.x0, (ROOM.z0 + ROOM.z1) / 2, 0.4, D, "left", M.ledBlue);
  const right = wall(ROOM.x1, (ROOM.z0 + ROOM.z1) / 2, 0.4, D, "right", M.ledGreen);
  wall(0, ROOM.z1, W + 0.4, 0.4, "front", M.ledBlue);
  // tall bright windows on the left wall, like a glass facade
  for (let k = 0; k < 6; k++) {
    const z = -12 + k * 2.9;
    if (z > 2 && z < 6) continue;
    put(left, box(0.06, 3.3, 2.5, M.sky), ROOM.x0 + 0.23, 2.0, z);
    put(left, box(0.1, 3.4, 0.12, M.metal), ROOM.x0 + 0.25, 2.0, z + 1.32);
  }
  for (const x of [-17, -9, -1]) put(back, box(5.5, 3.3, 0.06, M.sky), x, 2.0, ROOM.z0 + 0.23);
  // a menu board and art
  const menu = group(left, ROOM.x0 + 0.26, 4.2, Math.PI / 2, 2.6);
  put(menu, box(2.6, 1.4, 0.06, M.black), 0, 0, 0);
  const menuTex = canvasTex(128, 64, (g) => { g.fillStyle = "#14171c"; g.fillRect(0, 0, 128, 64); g.fillStyle = "#f5e6c8"; g.font = "bold 12px sans-serif";
    g.fillText("COFFEE · FOOD", 18, 14); g.font = "9px sans-serif"; ["Espresso", "Flat white", "Croissant", "Club sandwich", "Berry cake"].forEach((s, k) => g.fillText(s, 10, 27 + k * 8));
    g.fillStyle = "#39e58c"; g.fillText("fresh today", 76, 58); }, 1, 1, true);
  put(menu, new THREE.Mesh(new THREE.PlaneGeometry(2.5, 1.3), new THREE.MeshStandardMaterial({ map: menuTex, emissive: 0xffffff, emissiveMap: menuTex, emissiveIntensity: 0.35 })), 0, 0, 0.035);

  // cubicles: one private space per agent, two rows of six, each with a white desk, a curved monitor and a mesh chair
  const desks = [];
  const cubicle = (i, x, z) => {
    const backZ = z - 1.0, frontZ = z + 1.9, depth = frontZ - backZ;
    put(scene, box(4.5, 1.75, 0.12, M.panel), x, 0.875, backZ);                           // the back panel
    put(scene, box(4.5, 0.45, 0.06, M.frosted), x, 1.98, backZ);                          // frosted glass on top
    const mat = put(scene, box(4.4, 0.08, 0.14, new THREE.MeshStandardMaterial({ color: 0xffffff, emissive: 0x222222, roughness: 0.4 })), x, 1.79, backZ + 0.02);
    for (const sx of [-2.3, 2.3]) {                                                          // side panels give privacy
      put(scene, box(0.12, 1.75, depth, M.panel), x + sx, 0.875, backZ + depth / 2);
      put(scene, box(0.06, 0.45, depth, M.frosted), x + sx, 1.98, backZ + depth / 2);
      put(scene, box(0.14, 0.06, depth, M.metal), x + sx, 2.22, backZ + depth / 2);
    }
    solid(x, backZ, 4.5, 0.12, 0.3);
    for (const sx of [-2.3, 2.3]) solid(x + sx, backZ + depth / 2, 0.12, depth, 0.3);
    const top = put(scene, box(3.4, 0.08, 1.4, M.white), x, 1.14, z - 0.1);
    for (const lx of [-1.6, 1.6]) put(scene, box(0.08, 1.1, 1.2, M.metal), x + lx, 0.55, z - 0.1);
    put(scene, box(0.6, 0.55, 0.9, M.offwhite), x + 1.15, 0.85, z - 0.15);                  // a small drawer unit
    solid(x, z - 0.1, 3.4, 1.4, 0.35);
    const screenTexture = screenTex(96, 64);
    const screenMat = new THREE.MeshStandardMaterial({ color: 0x1b2333, emissive: 0x000000, emissiveMap: screenTexture, map: screenTexture, roughness: 0.3 });
    const mon = curvedMonitor(scene, x - 0.1, 1.18, z - 0.55, screenMat);
    put(scene, box(1.1, 0.03, 0.34, M.offwhite), x - 0.1, 1.2, z + 0.15);                    // keyboard
    put(scene, box(0.13, 0.03, 0.2, M.offwhite), x + 0.65, 1.2, z + 0.17);                   // mouse
    put(scene, cyl(0.08, 0.07, 0.17, [0xf7f8fa, 0x49c6ff, 0x39e58c][i % 3], 12), x - 1.35, 1.27, z - 0.25);   // mug
    if (i % 3 === 0) plant(scene, x - 1.45, z - 0.5, 0.35, 70 + i).position.y = 1.18;
    const chair = chairAt(scene, x, z + 1.4);
    desks.push({ x, z, seat: { x, z: z + 1.35 }, screen: { material: screenMat }, screenTex: screenTexture, mat, chair, monitor: mon.g, top });
  };
  for (let i = 0; i < 12; i++) cubicle(i, -19.5 + (i % 6) * 4.6, Math.floor(i / 6) === 0 ? -11.4 : -5.6);
  cubicle(12, 13.2, 11.6);   // the animation studio: Toon's own cubicle in the open space by the arcades
  cubicle(13, 8.4, 11.6);    // Lookout's watch desk, beside it
  plant(scene, -21.4, -1.6, 1.3, 41); plant(scene, 5.6, -1.6, 1.1, 42, true);

  // lounge: a big wall screen with live graphics, a grey sofa, an armchair, a round table, plants and a glass divider
  const wallTex = screenTex(512, 288);
  put(back, box(8.4, 4.0, 0.15, M.black), 12.6, 2.5, ROOM.z0 + 0.3).scale.set(1, 0.72, 1);
  const tv = put(back, new THREE.Mesh(new THREE.PlaneGeometry(8.0, 2.75), new THREE.MeshStandardMaterial({ map: wallTex, emissive: 0xffffff, emissiveMap: wallTex, emissiveIntensity: 0.85 })), 12.6, 2.5, ROOM.z0 + 0.39);
  put(scene, box(6.6, 0.5, 0.9, M.white), 12.6, 0.25, -13.5); solid(12.6, -13.5, 6.6, 0.9, 0.3);
  const sofa = group(scene, 12.6, -5.2);
  put(sofa, box(7.6, 0.5, 1.7, M.fabric), 0, 0.4, 0);
  put(sofa, box(7.6, 1.0, 0.4, M.fabric), 0, 0.95, 0.68);
  for (const sx of [-3.8, 3.8]) put(sofa, box(0.4, 0.8, 1.7, M.fabric2), sx, 0.55, 0);
  for (const sx of [-2.5, 0, 2.5]) put(sofa, box(2.35, 0.18, 1.35, M.fabric2), sx, 0.73, -0.1);
  for (const sx of [-3.4, 3.4]) put(sofa, box(0.1, 0.15, 0.1, M.metal), sx, 0.08, 0.6);
  solid(12.6, -4.9, 8.0, 1.0, 0.3);                                       // the back half: robots sit on the front half
  const arm = group(scene, 19.6, -8.6, -Math.PI * 0.75);
  put(arm, box(1.8, 0.5, 1.6, M.fabric), 0, 0.4, 0); put(arm, box(1.8, 1.0, 0.35, M.fabric), 0, 0.9, 0.62);
  for (const sx of [-0.95, 0.95]) put(arm, box(0.3, 0.75, 1.6, M.fabric2), sx, 0.55, 0);
  const rug = put(scene, cyl(3.2, 3.2, 0.03, M.rug, 32), 12.6, 0.02, -9); rug.castShadow = false;
  put(scene, cyl(0.9, 0.9, 0.08, M.white, 24), 12.6, 0.7, -9.2); put(scene, cyl(0.08, 0.08, 0.65, M.metal, 8), 12.6, 0.35, -9.2);
  put(scene, cyl(0.45, 0.45, 0.04, M.metal, 16), 12.6, 0.02, -9.2); solid(12.6, -9.2, 1.8, 1.8, 0.3);
  put(scene, cyl(0.08, 0.07, 0.17, M.white, 12), 12.3, 0.82, -9.3); put(scene, box(0.6, 0.06, 0.45, 0x2f5e8c), 13.0, 0.77, -9.0);
  put(scene, box(0.06, 2.6, 7.5, M.glass), 6.3, 1.3, -9.8); put(scene, box(0.1, 0.06, 7.5, M.metal), 6.3, 2.62, -9.8); solid(6.3, -9.8, 0.1, 7.5, 0.3);
  plant(scene, 21.3, -13.3, 1.4, 43); plant(scene, 21.3, -3.2, 1.0, 44, true); plant(scene, 8.6, -13.3, 1.0, 45);
  for (let k = 0; k < 5; k++) plant(scene, 21.5, -12 + k * 0.9, 0.45, 80 + k).position.y = 2.6;   // a green shelf on the right wall
  put(right, box(0.6, 0.08, 5.2, M.wood), ROOM.x1 - 0.5, 2.55, -10.2);

  // café: a real espresso station, a counter with food, stools, a drinks fridge and pendant lights
  const station = put(scene, box(5.4, 1.1, 1.1, M.white), -17.3, 0.55, 1.0); void station;
  put(scene, box(5.5, 0.08, 1.2, M.wood), -17.3, 1.14, 1.0);
  solid(-17.3, 1.0, 5.4, 1.1, 0.35);
  espressoMachine(scene, -17.6, 1.18, 0.95);
  put(scene, cyl(0.12, 0.1, 0.28, M.steel, 12), -15.6, 1.32, 1.1);                          // milk jug
  for (let k = 0; k < 5; k++) put(scene, cyl(0.1, 0.08, 0.14, M.white, 12), -15.0, 1.25 + k * 0.13, 0.8);   // a stack of cups
  const fridge = group(scene, -21.4, 6.2, Math.PI / 2);
  put(fridge, box(1.6, 2.6, 0.9, M.steel), 0, 1.3, 0);
  put(fridge, box(1.4, 2.3, 0.04, M.glass), 0, 1.35, 0.46);
  for (let s = 0; s < 4; s++) for (let b = 0; b < 5; b++) put(fridge, cyl(0.06, 0.06, 0.38, [0xd9412b, 0x39e58c, 0x49c6ff, 0xf2c94c, 0xf7f8fa][(s + b) % 5], 8), -0.5 + b * 0.25, 0.55 + s * 0.55, 0.2);
  put(fridge, box(1.5, 0.04, 0.8, M.ledWarm), 0, 2.5, 0.05);
  solid(-21.4, 6.2, 0.9, 1.6, 0.3);
  // the counter, with a glass case of food on it
  put(scene, box(9, 1.1, 1.2, M.white), -13, 0.55, 9.2);
  put(scene, box(9.2, 0.08, 1.4, M.wood), -13, 1.14, 9.2);
  put(scene, box(9, 0.05, 0.05, M.ledWarm), -13, 0.2, 8.58);
  solid(-13, 9.2, 9, 1.2, 0.35);
  put(scene, box(3.2, 0.6, 0.9, M.glass), -10.4, 1.48, 9.2);
  put(scene, box(3.1, 0.03, 0.85, M.white), -10.4, 1.2, 9.2);
  for (let k = 0; k < 4; k++) croissant(scene, -11.6 + k * 0.38, 1.27, 9.0, k * 0.4);
  for (let k = 0; k < 3; k++) donut(scene, -11.4 + k * 0.4, 1.25, 9.45, k % 2 ? M.icingChoc : M.icingPink);
  for (let k = 0; k < 3; k++) muffin(scene, -9.9 + k * 0.32, 1.19, 9.0);
  sandwich(scene, -9.6, 1.19, 9.45, 0.4); sandwich(scene, -9.2, 1.19, 9.4, 1.6);
  // a cake under a glass dome, a fruit bowl and a cookie jar
  put(scene, cyl(0.42, 0.42, 0.04, M.white, 24), -14.2, 1.2, 9.2);
  put(scene, cyl(0.32, 0.32, 0.3, M.cake, 24), -14.2, 1.37, 9.2); put(scene, cyl(0.33, 0.33, 0.04, M.cream, 24), -14.2, 1.54, 9.2);
  for (let k = 0; k < 6; k++) put(scene, sph(0.035, M.berry, 8, 6), -14.2 + Math.cos(k) * 0.2, 1.58, 9.2 + Math.sin(k) * 0.2);
  const dome = new THREE.Mesh(new THREE.SphereGeometry(0.42, 20, 12, 0, Math.PI * 2, 0, Math.PI / 2), M.glass); put(scene, dome, -14.2, 1.22, 9.2);
  put(scene, cyl(0.35, 0.22, 0.18, M.white, 20), -16.2, 1.27, 9.2);
  [[0, 0, M.apple], [0.14, 0.05, M.orange], [-0.12, 0.08, M.apple], [0.05, -0.13, M.orange]].forEach(([dx, dz, mat]) => put(scene, sph(0.1, mat, 10, 8), -16.2 + dx, 1.42, 9.2 + dz));
  const ban = put(scene, torus(0.16, 0.035, M.banana, Math.PI * 0.8), -16.15, 1.5, 9.15); ban.rotation.x = Math.PI / 2;
  put(scene, cyl(0.17, 0.17, 0.35, M.glass, 16), -17.4, 1.36, 9.3);
  for (let k = 0; k < 4; k++) put(scene, cyl(0.07, 0.07, 0.02, M.gold, 10), -17.4 + (k % 2) * 0.06 - 0.03, 1.26 + k * 0.06, 9.3);
  for (let k = 0; k < 4; k++) {   // stools on the room side of the counter
    put(scene, cyl(0.36, 0.36, 0.1, M.dark, 16), -16.5 + k * 2.3, 1.0, 7.8);
    put(scene, cyl(0.05, 0.05, 0.95, M.metal, 8), -16.5 + k * 2.3, 0.5, 7.8);
    put(scene, cyl(0.3, 0.3, 0.03, M.metal, 16), -16.5 + k * 2.3, 0.02, 7.8);
    put(scene, torus(0.22, 0.02, M.metal), -16.5 + k * 2.3, 0.35, 7.8).rotation.x = Math.PI / 2;
  }
  for (let k = 0; k < 3; k++) {
    put(scene, cyl(0.015, 0.015, 1.2, M.black, 6), -16 + k * 3, ROOM.h - 0.6, 9.2);
    put(scene, cyl(0.12, 0.42, 0.36, M.black, 18), -16 + k * 3, ROOM.h - 1.3, 9.2);
    put(scene, sph(0.12, M.ledWarm, 10, 8), -16 + k * 3, ROOM.h - 1.48, 9.2);
  }
  plant(scene, -21.3, 15.3, 1.3, 46); plant(scene, -7.2, 15.3, 1.0, 47, true); plant(scene, -21.3, 0.2, 0.9, 48);

  // break area: a ping-pong table
  put(scene, box(7.2, 0.1, 3.8, M.pingpong), 2.5, 0.95, 7);
  put(scene, box(7.0, 0.08, 3.6, M.dark), 2.5, 0.86, 7);
  for (const [lx, lz] of [[-3.1, -1.5], [3.1, -1.5], [-3.1, 1.5], [3.1, 1.5]]) put(scene, box(0.12, 0.85, 0.12, M.metal), 2.5 + lx, 0.42, 7 + lz);
  const net = put(scene, box(0.03, 0.3, 4.0, new THREE.MeshStandardMaterial({ color: 0xffffff, transparent: true, opacity: 0.7 })), 2.5, 1.15, 7); net.castShadow = false;
  solid(2.5, 7, 7.2, 3.8, 0.35);
  const ball = put(scene, sph(0.12, new THREE.MeshStandardMaterial({ color: 0xff8a1d, roughness: 0.4 }), 10, 8), 2.5, 1.2, 7);
  plant(scene, -5.2, 15.3, 1.1, 49); plant(scene, 10.4, 15.3, 1.0, 50);

  // game corner: two arcade cabinets with a game on their screens, a water dispenser and a beanbag
  const arcades = [];
  for (const [k, ax] of [[0, 14], [1, 17]]) {
    const cab = group(scene, ax, 1.4);
    put(cab, box(1.6, 2.8, 1.1, M.dark), 0, 1.4, 0);
    put(cab, box(1.62, 0.12, 1.12, k ? M.ledGreen : M.ledBlue), 0, 2.86, 0);
    put(cab, box(1.4, 0.3, 0.6, M.black), 0, 1.25, 0.75);
    for (const [bx, c] of [[-0.35, 0xd9412b], [0, 0x49c6ff], [0.3, 0xf2c94c]]) put(cab, cyl(0.06, 0.06, 0.06, c, 8), bx, 1.42, 0.85);
    put(cab, cyl(0.03, 0.03, 0.18, M.black, 8), -0.45, 1.5, 0.7);
    const t = screenTex(64, 48);
    put(cab, new THREE.Mesh(new THREE.PlaneGeometry(1.25, 0.95), new THREE.MeshStandardMaterial({ map: t, emissive: 0xffffff, emissiveMap: t, emissiveIntensity: 0.9 })), 0, 2.05, 0.56);
    arcades.push(t);
    solid(ax, 1.6, 1.6, 1.5, 0.3);
  }
  const cooler = group(scene, 21.2, 5.2);
  put(cooler, box(0.8, 1.3, 0.8, M.white), 0, 0.65, 0);
  put(cooler, cyl(0.3, 0.3, 0.8, new THREE.MeshStandardMaterial({ color: 0x8fd3ff, transparent: true, opacity: 0.6, roughness: 0.1 }), 16), 0, 1.7, 0);
  solid(21.2, 5.2, 0.8, 0.8, 0.3);
  const bean = sph(0.85, 0x49c6ff, 16, 12); bean.scale.y = 0.6; put(scene, bean, 19.4, 0.5, 9.2); solid(19.4, 9.2, 1.6, 1.6, 0.3);
  for (let k = 0; k < 3; k++) plant(scene, 21.3, 11.5 + k * 1.6, 1.0 + (k % 2) * 0.3, 51 + k, k % 2 === 1);

  const light = (color, x, y, z, i) => { const p = new THREE.PointLight(color, i, 14, 2); p.position.set(x, y, z); scene.add(p); };
  light(0x49c6ff, -21, 3.5, -6, 6); light(0x39e58c, 21, 3.5, -8, 7); light(0x49c6ff, 12.6, 3.2, -12.5, 5); light(0xffd28a, -13, 2.6, 9, 5);

  return { desks, tv: wallTex, ball, arcades, walls };
}

// ---- a robot ------------------------------------------------------------------------------------------------------------------
function makeRobot(color) {
  const g = new THREE.Group();
  const shell = new THREE.MeshStandardMaterial({ color, roughness: 0.5, metalness: 0.1 });
  const body = box(0.95, 1.0, 0.7, shell); body.position.y = 1.15; g.add(body);
  const head = box(1.0, 0.8, 0.8, new THREE.MeshStandardMaterial({ color: 0xf4f2ec, roughness: 0.45 })); head.position.y = 2.05; g.add(head);
  const face = box(0.8, 0.5, 0.02, M.black); face.position.set(0, 2.05, 0.41); g.add(face);
  for (const ex of [-0.18, 0.18]) {
    const eye = box(0.14, 0.14, 0.03, new THREE.MeshStandardMaterial({ color: 0x7ff6ff, emissive: 0x3fd0e0, emissiveIntensity: 1 })); eye.position.set(ex, 2.08, 0.43); g.add(eye);
  }
  const stalk = box(0.06, 0.3, 0.06, M.steel); stalk.position.y = 2.6; g.add(stalk);
  const bulb = new THREE.Mesh(new THREE.SphereGeometry(0.11, 10, 8), new THREE.MeshStandardMaterial({ color, emissive: color, emissiveIntensity: 0.4 }));
  bulb.position.y = 2.8; g.add(bulb);
  const legs = [], arms = [];
  for (const lx of [-0.22, 0.22]) {
    const leg = new THREE.Group(); leg.position.set(lx, 0.65, 0);
    const l = box(0.26, 0.65, 0.3, M.metal); l.position.y = -0.32; leg.add(l); g.add(leg); legs.push(leg);
  }
  for (const ax of [-0.6, 0.6]) {
    const arm = new THREE.Group(); arm.position.set(ax, 1.55, 0);
    const a = box(0.22, 0.7, 0.24, shell); a.position.y = -0.33; arm.add(a); g.add(arm); arms.push(arm);
  }
  g.userData = { legs, arms, head, bulb };
  return g;
}

export function createOffice(container, { onPick }) {
  const scene = new THREE.Scene();
  scene.background = new THREE.Color(0x9ba2aa);
  const renderer = new THREE.WebGLRenderer({ antialias: true });
  renderer.setPixelRatio(Math.min(window.devicePixelRatio || 1, 2));
  renderer.shadowMap.enabled = true; renderer.shadowMap.type = THREE.PCFSoftShadowMap;
  renderer.toneMapping = THREE.ACESFilmicToneMapping; renderer.toneMappingExposure = 1.0;
  container.appendChild(renderer.domElement);
  const labels = document.createElement("div"); labels.className = "o3-labels"; container.appendChild(labels);

  // a camera you can turn, zoom and move; it starts at the classic three-quarter view
  const camera = new THREE.PerspectiveCamera(32, 1, 0.5, 600);
  const HOME = { pos: new THREE.Vector3(28, 31, 33), target: new THREE.Vector3(0, 0, 1) };
  camera.position.copy(HOME.pos);
  const controls = new OrbitControls(camera, renderer.domElement);
  controls.target.copy(HOME.target);
  Object.assign(controls, { enableDamping: true, dampingFactor: 0.08, minDistance: 14, maxDistance: 120, maxPolarAngle: 1.42, screenSpacePanning: false,
    rotateSpeed: 0.7, zoomSpeed: 0.9 });
  controls.update();

  scene.add(new THREE.HemisphereLight(0xffffff, 0xaab3bf, 1.05));
  scene.add(new THREE.AmbientLight(0xf2f6ff, 0.3));
  const sun = new THREE.DirectionalLight(0xffffff, 1.7);
  sun.position.set(-16, 42, 26); sun.castShadow = true;
  sun.shadow.mapSize.set(2048, 2048); sun.shadow.bias = -0.0004; sun.shadow.normalBias = 0.02;
  Object.assign(sun.shadow.camera, { left: -34, right: 34, top: 34, bottom: -34, near: 1, far: 140 });
  scene.add(sun);
  const office = buildOffice(scene);

  function resize() {
    const w = container.clientWidth, h = Math.max(340, Math.min(720, Math.round(w * 0.6)));
    renderer.setSize(w, h);
    camera.aspect = w / h; camera.updateProjectionMatrix();
  }
  resize(); window.addEventListener("resize", resize);
  if (window.ResizeObserver) new ResizeObserver(() => resize()).observe(container);   // also when its screen is opened later

  // camera buttons: turn, zoom, look from above, back to the start
  let tween = null;
  function flyTo(pos, target) { tween = { p0: camera.position.clone(), t0: controls.target.clone(), p1: pos, t1: target, start: now() }; }
  function orbit(dTheta, dPhi = 0, scale = 1) {
    const off = camera.position.clone().sub(controls.target), s = new THREE.Spherical().setFromVector3(off);
    s.theta += dTheta; s.phi = Math.min(controls.maxPolarAngle, Math.max(0.12, s.phi + dPhi));
    s.radius = Math.min(controls.maxDistance, Math.max(controls.minDistance, s.radius * scale));
    flyTo(controls.target.clone().add(new THREE.Vector3().setFromSpherical(s)), controls.target.clone());
  }
  const bar = document.createElement("div"); bar.className = "o3-controls";
  const btn = (label, title, fn) => { const b = document.createElement("button"); b.type = "button"; b.textContent = label; b.title = title; b.setAttribute("aria-label", title); b.onclick = fn; bar.appendChild(b); };
  btn("⟲", "Turn left", () => orbit(-Math.PI / 4)); btn("⟳", "Turn right", () => orbit(Math.PI / 4));
  btn("+", "Zoom in", () => orbit(0, 0, 0.75)); btn("−", "Zoom out", () => orbit(0, 0, 1.3));
  btn("Top", "Look from above", () => orbit(0, -Math.PI, 1)); btn("Reset", "Back to the start", () => flyTo(HOME.pos.clone(), HOME.target.clone()));
  container.appendChild(bar);
  const tip = document.createElement("p"); tip.className = "o3-tip"; tip.textContent = "Drag to turn · scroll to zoom · right-drag to move"; container.appendChild(tip);
  controls.addEventListener("start", () => { tween = null; tip.classList.add("gone"); });

  const bots = new Map();   // key -> {group, label, bubble, x, z, path, place, spot, act, say, until, workSeen, arrived, emote, server, index}
  let model = null, hovered = null;

  function freeSpot(except) {
    const taken = new Set([...bots.values()].map((b) => b.spot).filter(Boolean));
    const options = SPOTS.filter((p) => !taken.has(p.id) && p.id !== except);
    return options[Math.floor(Math.random() * options.length)] || SPOTS[0];
  }
  function route(b, to, toDesk) {   // the shortest way around the furniture (cubicle walls, tables, sofas), never through it
    return findPath({ x: b.x, z: b.z }, toDesk ? office.desks[b.index].seat : to);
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

  let lastDraw = 0;
  function animateRoom(t) {
    const redraw = t - lastDraw > 0.12;   // the screens repaint about eight times a second
    if (redraw) lastDraw = t;
    office.desks.forEach((d, i) => {
      const a = model && model.agents[i], b = a && bots.get(a.key);
      const on = a && a.state === "working" && b && b.atDesk;
      d.screen.material.color.setHex(on ? 0xffffff : 0x1b2333);
      d.screen.material.emissive.setHex(on ? 0xffffff : 0x000000);
      if (on && redraw) drawCode(d.screenTex, t, i * 97);
      if (a) { d.mat.material.color.setHex(COLORS[a.key] || 0xffffff); d.mat.material.emissive.setHex(COLORS[a.key] || 0x222222); d.mat.material.emissiveIntensity = on ? 0.9 : 0.25; }
    });
    if (redraw) { drawWall(office.tv, model, t); office.arcades.forEach((s, k) => drawArcade(s, t, k)); }
    const players = ["pong1", "pong2"].every((id) => [...bots.values()].some((b) => b.spot === id && !b.moving));
    office.ball.visible = players;
    if (players) { const k = (t * 0.7) % 2, f = k < 1 ? k : 2 - k; office.ball.position.set(-1.2 + f * 7.4, 1.05 + Math.sin(f * Math.PI) * 1.2, 7); }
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
  let down = null;   // a drag turns the camera; only a real click picks a robot
  renderer.domElement.addEventListener("pointerdown", (e) => { down = { x: e.clientX, y: e.clientY }; });
  renderer.domElement.addEventListener("click", (e) => {
    if (down && Math.hypot(e.clientX - down.x, e.clientY - down.y) > 6) return;
    const k = pick(e); if (k) onPick(k); else hush();   // a click on the floor closes the bubble
  });

  let last = now();
  (function frame() {
    const t = now(), dt = Math.min(0.1, t - last); last = t;
    step(dt, t); animateRoom(t);
    if (tween) {   // a camera button: glide there
      const k = Math.min(1, (t - tween.start) / 0.6), e = k < 0.5 ? 2 * k * k : 1 - Math.pow(-2 * k + 2, 2) / 2;
      camera.position.lerpVectors(tween.p0, tween.p1, e); controls.target.lerpVectors(tween.t0, tween.t1, e);
      if (k >= 1) tween = null;
    }
    controls.target.x = Math.min(ROOM.x1, Math.max(ROOM.x0, controls.target.x));   // never lose the room
    controls.target.z = Math.min(ROOM.z1, Math.max(ROOM.z0, controls.target.z));
    controls.target.y = Math.min(4, Math.max(0, controls.target.y));
    controls.update();
    const c = camera.position;   // the walls between the camera and the room step aside, like a doll's house
    for (const w of office.walls) {
      w.group.visible = !({ back: c.z < ROOM.z0, front: c.z > ROOM.z1, left: c.x < ROOM.x0, right: c.x > ROOM.x1 }[w.side]);
    }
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

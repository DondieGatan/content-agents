"use strict";
// Agent HQ dashboard: a pixel office that shows the agents working, the posts waiting for you, what is scheduled, the platforms
// and the manager's report. All text from the server is written with textContent, never innerHTML.

const $ = (id) => document.getElementById(id);
const KEY_STORE = "agent-hq-key";
const getKey = () => { try { return sessionStorage.getItem(KEY_STORE) || ""; } catch { return ""; } };
const NEEDS = ["ready_for_approval", "blocked"];
const LABEL = {
  new: "received", editing: "editing", checking_edit: "checking the edit", thumbnail: "making thumbnails", drafting: "writing",
  reviewing: "reviewing", ready_for_approval: "needs your OK", blocked: "needs you", scheduled: "scheduled", posted: "posted",
  failed: "failed", rejected: "rejected",
};
const PLAT = { tiktok: "TikTok", youtube: "YouTube Shorts" };
const when = new Intl.DateTimeFormat("en-PH", { timeZone: "Asia/Manila", month: "short", day: "numeric", hour: "numeric", minute: "2-digit" });
const ago = (ts) => {
  if (!ts) return "never";
  const s = Math.max(0, (Date.now() - new Date(ts).getTime()) / 1000);
  if (s < 90) return "just now";
  if (s < 5400) return `${Math.round(s / 60)} min ago`;
  if (s < 129600) return `${Math.round(s / 3600)} h ago`;
  return `${Math.round(s / 86400)} days ago`;
};

async function api(path, method = "GET", body) {
  const headers = { "X-Requested-With": "agent-hq" };
  if (getKey()) headers["X-Admin-Key"] = getKey();
  let payload;
  if (body instanceof FormData) payload = body;
  else if (body) { headers["Content-Type"] = "application/json"; payload = JSON.stringify(body); }
  const res = await fetch(path, { method, headers, body: payload });
  if (res.status === 401) { askKey(); throw new Error("An admin key is needed."); }
  const data = await res.json().catch(() => ({}));
  if (!res.ok) throw new Error(data.error || `Request failed (${res.status})`);
  return data;
}

function askKey() {
  const box = $("keybox");
  if (box.open) return;
  box.showModal();
  box.addEventListener("close", () => {
    try { sessionStorage.setItem(KEY_STORE, $("keyinput").value); } catch { /* storage blocked: the key is just not remembered */ }
  }, { once: true });
}

// ---- the pixel office: two floors, five rooms each -------------------------------------------------------------------
const S = 4;                       // one pixel of art = 4 canvas pixels
const PER_FLOOR = 6;
const W = 48 * PER_FLOOR, FLOOR = 82, H = 164;
const ROOM_W = W / PER_FLOOR;
const canvas = $("office"), ctx = canvas.getContext("2d");
const PAL = { H: "#3a2a20", S: "#f0c9a0", B: "#4b8f5a", P: "#34455e", K: "#1b1b1b", E: "#14110f", G: "#cfe8ff", ".": null };
const SPRITE = [
  "....HHHH....", "...HHHHHH...", "..HHHHHHHH..", "..HSSSSSSH..", "..SSESSESS..", "..SSSSSSSS..", "...SSSSSS...", "....SSSS....",
  "..BBBBBBBB..", ".BBBBBBBBBB.", ".SBBBBBBBBS.", ".SBBBBBBBBS.", "..BBBBBBBB..", "..PPPP.PPPP.", "..PPPP.PPPP.", "..KKK...KKK.",
];
const LOOK = {
  reel: { H: "#2b2b2b", B: "#e0793f" }, splice: { H: "#5a3a8a", B: "#c45ab3" }, montage: { H: "#b5651d", B: "#ff8fab" },
  echo: { H: "#1a1a1a", B: "#8be9fd" }, proof: { H: "#1f1f1f", B: "#4f9fd6", glasses: true },
  frame: { H: "#9a6a3a", B: "#e3b341" }, quill: { H: "#7a4b2a", B: "#6a7fd1" }, scout: { H: "#2f4f2f", B: "#59b36b" },
  judge: { H: "#1f1f1f", B: "#b84a62", glasses: true }, clock: { H: "#c9a24a", B: "#3d9a9a" }, postie: { H: "#4a2f1f", B: "#d1b44a" },
  chief: { H: "#d8d8d8", B: "#2f3e6b", glasses: true },
};
const ROOM = { floorA: "#1d2c30", floorB: "#22343a", wall: "#14222a" };

let model = null;     // the last /api/state
let tick = 0;

function px(x, y, w, h, color) { ctx.fillStyle = color; ctx.fillRect(Math.round(x * S), Math.round(y * S), w * S, h * S); }

function drawSprite(x, y, key, bob) {
  const look = LOOK[key] || LOOK.reel;
  SPRITE.forEach((row, r) => {
    for (let c = 0; c < row.length; c++) {
      const ch = row[c];
      if (ch === ".") continue;
      let color = PAL[ch];
      if (ch === "H") color = look.H;
      if (ch === "B") color = look.B;
      if (ch === "E" && look.glasses) color = PAL.G;
      px(x + c, y + r + bob, 1, 1, color);
    }
  });
}

function bubble(cx, y, text, color, x0) {
  ctx.font = "bold 13px 'Courier New', monospace";
  const maxW = ROOM_W * S - 16;                      // keep the bubble inside its room
  let shown = text;
  while (shown.length > 1 && ctx.measureText(shown).width + 14 > maxW) shown = shown.slice(0, -2) + "…";
  const w = Math.ceil(ctx.measureText(shown).width) + 14;
  const x = Math.max(x0 * S + 4, Math.min((x0 + ROOM_W) * S - w - 4, cx * S - w / 2));
  ctx.fillStyle = "#0c1316"; ctx.fillRect(x, y * S, w, 24);
  ctx.strokeStyle = color; ctx.lineWidth = 2; ctx.strokeRect(x + 1, y * S + 1, w - 2, 22);
  ctx.fillStyle = "#e9efe6"; ctx.fillText(shown, x + 7, y * S + 17);
}

function drawRoom(i, agent) {
  const x0 = (i % PER_FLOOR) * ROOM_W, y0 = Math.floor(i / PER_FLOOR) * FLOOR, key = agent.key, working = agent.state === "working";
  const accent = (LOOK[key] || LOOK.reel).B;
  px(x0, y0, 48, 14, ROOM.wall);
  px(x0, y0 + 12, 48, 2, accent);
  for (let ty = 14; ty < 78; ty += 6) for (let tx = 0; tx < 48; tx += 6) px(x0 + tx, y0 + ty, 6, 6, ((tx + ty) / 6) % 2 ? ROOM.floorA : ROOM.floorB);
  px(x0, y0, 1, 78, "#0c1316");                                  // wall between rooms
  px(x0 + 4, y0 + 3, 10, 7, "#2f5668"); px(x0 + 8, y0 + 3, 1, 7, ROOM.wall); px(x0 + 4, y0 + 6, 10, 1, ROOM.wall);
  px(x0 + 39, y0 + 8, 4, 4, "#2f7d49"); px(x0 + 40, y0 + 5, 2, 3, "#3c9a5b"); px(x0 + 39, y0 + 12, 4, 2, "#6b4a2f");
  px(x0 + 8, y0 + 46, 32, 6, "#6b4a2f"); px(x0 + 8, y0 + 52, 32, 1, "#4a331f");
  px(x0 + 17, y0 + 34, 14, 11, "#0c1316");
  const glow = working ? (tick % 2 ? "#7bc67e" : "#a8e6a8") : "#25403a";
  px(x0 + 18, y0 + 35, 12, 9, glow);
  if (working) { px(x0 + 20, y0 + 37, 7, 1, "#0c1d0f"); px(x0 + 20, y0 + 39, 9, 1, "#0c1d0f"); px(x0 + 20, y0 + 41, 5, 1, "#0c1d0f"); }
  px(x0 + 22, y0 + 45, 4, 1, "#3a3a3a");
  drawSprite(x0 + 18, y0 + 53, key, working ? (tick % 2) : 0);
  px(x0 + 3, y0 + 66, 42, 9, "#0c1316"); px(x0 + 3, y0 + 66, 42, 1, accent);
  ctx.fillStyle = "#e9efe6"; ctx.font = "bold 12px 'Courier New', monospace";
  const plate = `${agent.name} · ${agent.role}`;
  ctx.fillText(plate, (x0 + 24) * S - ctx.measureText(plate).width / 2, (y0 + 72) * S + 4);
  bubble(x0 + 24, y0 + 20, working ? agent.text : "zzz", working ? "#7bc67e" : "#2b3d42", x0);
}

function badge(x, y, n, color) {
  ctx.fillStyle = color; ctx.beginPath(); ctx.arc(x * S, y * S, 13, 0, Math.PI * 2); ctx.fill();
  ctx.fillStyle = "#08202f"; ctx.font = "bold 16px 'Courier New', monospace"; ctx.textAlign = "center";
  ctx.fillText(String(n), x * S, y * S + 5); ctx.textAlign = "left";
}

function drawOffice() {
  ctx.clearRect(0, 0, canvas.width, canvas.height);
  px(0, 0, W, H, "#0c1316");
  if (!model) return;
  model.agents.forEach((a, i) => drawRoom(i, a));
  for (let i = model.agents.length; i < PER_FLOOR * 2; i++) {       // a spare room: the team lounge
    const x0 = (i % PER_FLOOR) * ROOM_W, y0 = Math.floor(i / PER_FLOOR) * FLOOR;
    px(x0, y0, 48, 78, "#16242a"); px(x0, y0, 1, 78, "#0c1316");
    px(x0 + 8, y0 + 50, 32, 8, "#3b5b6b"); px(x0 + 8, y0 + 46, 32, 4, "#2f4a58");                   // a sofa
    px(x0 + 30, y0 + 20, 8, 10, "#e8d9b5"); px(x0 + 31, y0 + 21, 6, 3, "#7bc67e");                  // a matcha machine
    ctx.fillStyle = "#9db0a6"; ctx.font = "bold 12px 'Courier New', monospace";
    ctx.fillText("Lounge", (x0 + 24) * S - ctx.measureText("Lounge").width / 2, (y0 + 72) * S + 4);
  }
  const busy = model.agents.some((a) => a.state === "working");
  for (const y of [78, FLOOR + 78]) {                             // the belts that carry a post from room to room
    px(0, y, W, 4, "#1d2c30");
    for (let k = 0; k < 12; k++) px((k * 20 + (busy ? tick * 5 : 0)) % W, y + 1, 6, 2, busy ? "#e8d9b5" : "#2b3d42");
  }
  const at = (key) => model.agents.findIndex((a) => a.key === key);
  const spot = (key) => { const i = at(key); return [(i % PER_FLOOR) * ROOM_W + 40, Math.floor(i / PER_FLOOR) * FLOOR + 30]; };
  if (model.needs_you > 0) { const [x, y] = spot("judge"); badge(x, y, model.needs_you, "#6cb6ff"); }
  if ((model.counts.posted || 0) > 0) { const [x, y] = spot("postie"); badge(x, y, model.counts.posted, "#7bc67e"); }
  const warns = (model.chief.findings || []).filter((f) => f.level === "warn").length;
  if (warns) { const [x, y] = spot("chief"); badge(x, y, warns, "#f2c14e"); }
}

setInterval(() => { tick++; drawOffice(); }, 400);

// ---- small DOM helpers ------------------------------------------------------------------------------------------------
function el(tag, props = {}, ...kids) {
  const n = document.createElement(tag);
  for (const [k, v] of Object.entries(props)) {
    if (k.startsWith("aria-") || k === "role" || k === "for") n.setAttribute(k, v); else n[k] = v;
  }
  kids.forEach((k) => n.append(k));
  return n;
}
const chip = (text, on) => el("span", { className: "chip" + (on ? " on" : ""), textContent: text });

async function act(btn, path, body, msgNode) {
  btn.disabled = true;
  try { await api(path, "POST", body); await refresh(true); }
  catch (e) { msgNode.textContent = e.message; msgNode.className = "msg err"; }
  finally { btn.disabled = false; }
}

// ---- header, legend, feed, platforms, manager ------------------------------------------------------------------------------
function renderTop(m) {
  $("brand").textContent = `${m.brand.name} (${m.brand.handle}) · photo slots ${m.brand.slots.join(", ")} · TikTok ${(m.brand.platform_slots.tiktok || []).join(", ")} · YouTube ${(m.brand.platform_slots.youtube || []).join(", ")} (Manila time)`;
  const video = { "dry-run": "Videos: dry run (nothing is sent)", webhook: "Videos: webhook", live: "Videos: live to TikTok and YouTube (private)" }[m.video_posting];
  $("chips").replaceChildren(
    chip(m.ai ? "Captions: AI" : "Captions: template (no AI key)", m.ai),
    chip(m.poster === "dry-run" ? "Photos: dry run" : "Photos: webhook", m.poster !== "dry-run"),
    chip(video, m.video_posting !== "dry-run"),
    chip("You approve every post", true),
  );
  const low = (t) => t[0].toLowerCase() + t.slice(1);     // keep names like YouTube and TikTok as they are
  $("legend").replaceChildren(...m.agents.map((a) => el("li", {}, el("b", { textContent: a.name }),
    ` does: ${low(a.alone[0])}. Asks you first: ${low(a.ask[0])}.`)));
}

function renderFeed(events) {
  const feed = $("feed");
  if (!events.length) { feed.replaceChildren(el("li", { textContent: "Nothing yet. Send a photo or a video to get started." })); return; }
  feed.replaceChildren(...events.map((e) => el("li", { className: e.level && e.level !== "info" ? `lvl-${e.level}` : "" },
    el("b", { textContent: e.agent[0].toUpperCase() + e.agent.slice(1) }), `${e.post_id ? " #" + e.post_id : ""}: ${e.message}`)));
}

function renderPlatforms(m) {
  const box = $("platforms");
  if (box.contains(document.activeElement)) return;
  box.replaceChildren(...Object.entries(m.platforms).map(([key, p]) => {
    const msg = el("p", { className: "msg", role: "status" });
    let line;
    if (p.connected) line = `Connected as ${p.account}`;
    else if (p.configured) line = "Not connected";
    else line = "App keys not set (see the README)";
    const row = el("div", { className: "plat" }, el("b", { textContent: p.label }), el("span", { className: "when", textContent: ` ${line}` }));
    const buttons = el("div", { className: "row" });
    if (p.connected) {
      const b = el("button", { type: "button", textContent: "Disconnect", className: "small" });
      b.onclick = () => act(b, `/api/connections/${key}/disconnect`, null, msg); buttons.append(b);
    } else if (p.configured) {
      const b = el("button", { type: "button", textContent: `Connect ${PLAT[key]}`, className: "small" });
      b.onclick = async () => {
        b.disabled = true;
        try { const r = await api(`/api/connect/${key}`, "POST"); window.location.assign(r.url); }
        catch (e) { msg.textContent = e.message; msg.className = "msg err"; b.disabled = false; }
      };
      buttons.append(b);
    }
    if (p.paused) {
      row.append(el("div", { className: "issues", textContent: `Paused by the manager: ${p.paused}` }));
      const b = el("button", { type: "button", textContent: "Resume posting", className: "small" });
      b.onclick = () => act(b, `/api/platforms/${key}/resume`, null, msg); buttons.append(b);
    }
    row.append(buttons, msg);
    return row;
  }));
}

function renderChief(c) {
  const box = $("chief");
  const head = el("p", { className: c.findings && c.findings.some((f) => f.level === "warn") ? "verdict warn" : "verdict" },
    c.verdict, el("span", { className: "when", textContent: `  checked ${ago(c.checked_at)}` }));
  const list = el("ul", { className: "findings" }, ...(c.findings || []).map((f) =>
    el("li", { className: `lvl-${f.level}` }, el("b", { textContent: f.acted ? "Done: " : f.level === "warn" ? "Look: " : "Note: " }), f.text)));
  const rows = (c.scorecard || []).map((s) => el("tr", {},
    el("th", { scope: "row", textContent: s.name }), el("td", { textContent: s.role }),
    el("td", {}, el("span", { className: `dot ${s.state}`, textContent: { working: "working", ok: "fine", attention: "needs a look" }[s.state] })),
    el("td", { textContent: String(s.done_24h) }), el("td", { textContent: String(s.errors_24h) }), el("td", { textContent: ago(s.last) })));
  const table = el("div", { className: "tablewrap" }, el("table", { className: "score" },
    el("caption", { textContent: "Each agent in the last 24 hours" }),
    el("thead", {}, el("tr", {}, ...["Agent", "Role", "State", "Done", "Errors", "Last active"].map((t) => el("th", { scope: "col", textContent: t })))),
    el("tbody", {}, ...rows)));
  box.replaceChildren(head, list, table);
}

// ---- post cards ---------------------------------------------------------------------------------------------------------
const blobs = new Map();
function blobUrl(path) {
  if (!blobs.has(path)) {
    blobs.set(path, fetch(path, { headers: getKey() ? { "X-Admin-Key": getKey() } : {} })
      .then((r) => (r.ok ? r.blob() : null)).then((b) => (b ? URL.createObjectURL(b) : null)).catch(() => null));
  }
  return blobs.get(path);
}
async function setSrc(node, path, bust) {
  const key = `${path}?v=${bust}`;
  const url = await blobUrl(key);
  if (url) node.src = url; else blobs.delete(key);   // not there yet: ask again on the next render
}

function photoCard(p, full) {
  const img = el("img", { alt: `Preview of ${p.title}`, width: 120, height: 150 });
  if (p.has_media) setSrc(img, `/api/media/${p.id}/feed`, p.id);
  const body = el("div", {}, el("h3", {}, p.title, el("span", { className: `status ${p.status}`, textContent: LABEL[p.status] || p.status })));
  const msg = el("p", { className: "msg", role: "status" });
  if (p.scheduled_at) body.append(el("div", { className: "when", textContent: `${p.status === "posted" ? "Posted" : "Scheduled"} ${when.format(new Date(p.posted_at || p.scheduled_at))} Manila time` }));
  if (p.status === "failed" || (p.error && p.status === "blocked")) body.append(el("div", { className: "issues", textContent: p.error }));
  if (full) {
    const ta = el("textarea", { rows: 5, value: p.caption, "aria-label": `Caption for ${p.title}` });
    body.append(ta);
    if (p.issues.length) body.append(el("ul", { className: "issues" }, ...p.issues.map((i) => el("li", { textContent: i.message }))));
    if (p.notes.length) body.append(el("div", { className: "when", textContent: `Your notes so far: ${p.notes.join(" · ")}` }));
    const approve = el("button", { className: "primary", textContent: "Approve and schedule", disabled: p.status !== "ready_for_approval" });
    approve.onclick = () => act(approve, `/api/posts/${p.id}/approve`, null, msg);
    const save = el("button", { textContent: "Save my edit" });
    save.onclick = () => act(save, `/api/posts/${p.id}/caption`, { caption: ta.value }, msg);
    const reject = el("button", { className: "danger", textContent: "Reject" });
    reject.onclick = () => act(reject, `/api/posts/${p.id}/reject`, null, msg);
    const note = el("input", { type: "text", maxLength: 300, placeholder: "Ask for changes, e.g. make it shorter", "aria-label": "What should change" });
    const send = el("button", { textContent: "Ask Quill" });
    send.onclick = () => act(send, `/api/posts/${p.id}/revise`, { note: note.value }, msg);
    body.append(el("div", { className: "row" }, approve, save, reject), el("div", { className: "row" }, note, send));
  } else {
    body.append(el("div", { className: "when", textContent: p.caption.slice(0, 110) + (p.caption.length > 110 ? "…" : "") }));
    tailButtons(p, body, msg);
  }
  body.append(msg);
  return el("article", { className: "card" }, img, body);
}

function tailButtons(p, body, msg) {
  if (p.status === "failed") { const r = el("button", { textContent: "Try again" }); r.onclick = () => act(r, `/api/posts/${p.id}/retry`, null, msg); body.append(r); }
  if (p.status === "scheduled") { const r = el("button", { className: "danger", textContent: "Cancel" }); r.onclick = () => act(r, `/api/posts/${p.id}/reject`, null, msg); body.append(r); }
}

function editSummary(p) {
  const e = p.edit || {}, m = e.measured || {}, r = e.report || {};
  if (!m.seconds) return "";
  const bits = [`${m.seconds.toFixed(1)} s`, m.size === "1080x1920" ? "9:16" : m.size, m.lufs != null ? `${Math.round(m.lufs)} LUFS` : "no sound"];
  if (e.montage && e.montage.report) bits.push(`made from ${e.montage.report.photos} photos${e.montage.report.voice ? " with a voiceover" : ""}`);
  if (r.removed_quiet_seconds) bits.push(`${r.removed_quiet_seconds.toFixed(1)} s of quiet cut out`);
  if (r.cut_to_limit) bits.push("cut to the length limit");
  return `Edit: ${bits.join(" · ")}`;
}

function videoCard(p, full) {
  const bust = `${p.id}-${p.revisions}-${(p.thumb || {}).at}`;
  const cover = el("img", { alt: `Cover of ${p.title}`, width: 120, height: 213, className: "cover" });
  const framed = p.has_media && p.thumb && p.thumb.at !== undefined;   // Frame has made the cover and thumbnail
  if (framed) setSrc(cover, `/api/media/${p.id}/cover`, bust);
  const left = el("div", { className: "media" }, cover);
  if (p.has_media) {
    const watch = el("button", { type: "button", className: "small", textContent: "Watch the edit" });
    watch.onclick = async () => {
      watch.disabled = true;
      const v = el("video", { controls: true, playsInline: true, width: 120, "aria-label": `Edited video for ${p.title}` });
      // straight from the address (Safari/WebKit will not play a video from a blob: link); a blob only when the admin key must ride along
      const url = getKey() ? await blobUrl(`/api/media/${p.id}/video?v=${bust}`) : `/api/media/${p.id}/video?v=${bust}`;
      if (url) { v.src = url; cover.replaceWith(v); watch.remove(); v.play().catch(() => {}); } else watch.disabled = false;
    };
    left.append(watch);
  }
  const body = el("div", {}, el("h3", {}, p.title, el("span", { className: "status kindtag", textContent: "video" }),
    el("span", { className: `status ${p.status}`, textContent: LABEL[p.status] || p.status })));
  const msg = el("p", { className: "msg", role: "status" });
  const summary = editSummary(p);
  if (summary) body.append(el("div", { className: "when", textContent: summary }));
  const notes = ((p.edit || {}).issues || []).filter((i) => !i.blocking);
  if (notes.length) body.append(el("div", { className: "when", textContent: `Proof notes: ${notes.map((i) => i.message).join(" ")}` }));
  if (p.error && ["blocked", "failed"].includes(p.status)) body.append(el("div", { className: "issues", textContent: p.error }));
  (p.deliveries || []).forEach((d) => body.append(el("div", { className: `deliv ${d.status}` },
    el("b", { textContent: PLAT[d.platform] }),
    ` ${d.status}${d.posted_at ? " " + when.format(new Date(d.posted_at)) : d.scheduled_at ? " for " + when.format(new Date(d.scheduled_at)) : ""}${d.error ? ": " + d.error : ""}`)));

  if (full) {
    const seo = p.seo || {}, fields = {};
    if (seo.youtube) {
      fields.ytTitle = el("input", { type: "text", value: seo.youtube.title, maxLength: 100, "aria-label": "YouTube title" });
      fields.ytDesc = el("textarea", { rows: 4, value: seo.youtube.description, "aria-label": "YouTube description" });
      fields.ytTags = el("input", { type: "text", value: (seo.youtube.tags || []).join(", "), "aria-label": "YouTube tags, separated by commas" });
      const thumb = el("img", { alt: `YouTube thumbnail for ${p.title}`, width: 160, height: 90, className: "ytthumb" });
      if (framed) setSrc(thumb, `/api/media/${p.id}/thumbnail`, bust);
      body.append(el("fieldset", { className: "plat-text" }, el("legend", { textContent: "YouTube Shorts" }), thumb,
        el("label", {}, "Title", fields.ytTitle), el("label", {}, "Description", fields.ytDesc), el("label", {}, "Tags", fields.ytTags)));
    }
    if (seo.tiktok) {
      fields.tt = el("textarea", { rows: 3, value: seo.tiktok.caption, "aria-label": "TikTok caption" });
      body.append(el("fieldset", { className: "plat-text" }, el("legend", { textContent: "TikTok" }), el("label", {}, "Caption", fields.tt)));
    }
    if (p.issues.length) body.append(el("ul", { className: "issues" }, ...p.issues.map((i) => el("li", { textContent: i.message }))));
    const blocking = ((p.edit || {}).issues || []).filter((i) => i.blocking);
    if (blocking.length) body.append(el("ul", { className: "issues" }, ...blocking.map((i) => el("li", { textContent: `Edit: ${i.message}` }))));

    const approve = el("button", { className: "primary", textContent: "Approve and schedule", disabled: p.status !== "ready_for_approval" });
    approve.onclick = () => act(approve, `/api/posts/${p.id}/approve`, null, msg);
    const save = el("button", { textContent: "Save the text" });
    save.onclick = () => {
      const out = {};
      if (fields.ytTitle) out.youtube = { title: fields.ytTitle.value, description: fields.ytDesc.value, tags: fields.ytTags.value.split(",").map((t) => t.trim()).filter(Boolean) };
      if (fields.tt) out.tiktok = { caption: fields.tt.value };
      act(save, `/api/posts/${p.id}/seo`, { seo: out }, msg);
    };
    const reject = el("button", { className: "danger", textContent: "Reject" });
    reject.onclick = () => act(reject, `/api/posts/${p.id}/reject`, null, msg);
    body.append(el("div", { className: "row" }, approve, save, reject));

    const note = el("input", { type: "text", maxLength: 300, placeholder: "Ask for different text, e.g. mention oat milk", "aria-label": "What should change in the text" });
    const ask = el("button", { textContent: "Ask Scout" });
    ask.onclick = () => act(ask, `/api/posts/${p.id}/revise`, { note: note.value }, msg);
    body.append(el("div", { className: "row" }, note, ask));

    const s = (p.edit || {}).settings || {};
    const ts = el("input", { type: "number", min: 0, step: 0.5, value: s.trim_start || 0, className: "num", "aria-label": "Seconds to cut from the start" });
    const te = el("input", { type: "number", min: 0, step: 0.5, value: s.trim_end || 0, className: "num", "aria-label": "Seconds to cut from the end" });
    const jc = el("input", { type: "checkbox", checked: s.jump_cuts !== false });
    const hook = el("input", { type: "text", maxLength: 60, value: s.hook || "", placeholder: "Hook line", "aria-label": "Hook line" });
    const recut = el("button", { textContent: "Ask Splice for a new cut" });
    recut.onclick = () => act(recut, `/api/posts/${p.id}/recut`, { settings: { trim_start: ts.value, trim_end: te.value, jump_cuts: jc.checked, hook: hook.value } }, msg);
    body.append(el("details", { className: "recut" }, el("summary", { textContent: "Change the cut or the thumbnail" }),
      el("div", { className: "row" }, el("label", { className: "inline" }, "Cut from start (s) ", ts), el("label", { className: "inline" }, "from end (s) ", te),
        el("label", { className: "inline" }, jc, " jump cuts")),
      el("div", { className: "row" }, hook, recut),
      (() => {
        const at = el("input", { type: "number", min: 0, step: 0.5, value: (p.thumb || {}).at || 0, className: "num", "aria-label": "Thumbnail moment in seconds" });
        const pick = el("button", { textContent: "Use this moment for the thumbnail" });
        pick.onclick = () => act(pick, `/api/posts/${p.id}/thumbnail`, { at: at.value }, msg);
        return el("div", { className: "row" }, el("label", { className: "inline" }, "Moment (s) ", at), pick);
      })()));
  } else {
    tailButtons(p, body, msg);
  }
  body.append(msg);
  return el("article", { className: "card video" }, left, body);
}

const card = (p, full) => (p.kind === "video" ? videoCard(p, full) : photoCard(p, full));

let lastShown = "";
function renderPosts(posts) {
  const needs = posts.filter((p) => NEEDS.includes(p.status));
  const rest = posts.filter((p) => !NEEDS.includes(p.status));
  $("needcount").textContent = needs.length;
  const sig = JSON.stringify(posts.map((p) => [p.id, p.status, p.caption, p.issues, p.scheduled_at, p.posted_at, p.error, p.notes, p.seo, p.edit, p.thumb, p.deliveries, p.revisions]));
  if (sig === lastShown) return;
  const active = document.activeElement;
  if (active && ($("needs").contains(active) || $("rest").contains(active)) && ["TEXTAREA", "INPUT"].includes(active.tagName)) return; // do not wipe what you are typing
  if (document.querySelector("#needs details[open]") && active && $("needs").contains(active)) return;
  lastShown = sig;
  const nodes = (list, full, empty) => (list.length ? list.map((p) => card(p, full)) : [el("p", { className: "empty", textContent: empty })]);
  $("needs").replaceChildren(...nodes(needs, true, "Nothing is waiting for you."));
  $("rest").replaceChildren(...nodes(rest, false, "Nothing scheduled yet."));
}

async function refresh(force) {
  try {
    model = await api("/api/state");
    if (force) lastShown = "";
    renderTop(model); renderFeed(model.events); renderPlatforms(model); renderChief(model.chief); renderPosts(model.posts); drawOffice();
  } catch (e) { /* the next poll will try again; a missing key opens the key box */ }
}

// ---- new post form ---------------------------------------------------------------------------------------------------
function kind() { return document.querySelector("input[name=kind]:checked").value; }
function showKind() {
  const k = kind(), file = $("image");
  $("videoopts").hidden = k === "photo";
  $("clipopts").hidden = k !== "video";
  $("montageopts").hidden = k !== "montage";
  file.multiple = k === "montage";
  file.accept = k === "video" ? "video/mp4,video/quicktime,video/webm" : "image/jpeg,image/png,image/webp";
  $("filelabel").firstChild.textContent = { photo: "Photo ", video: "Video (MP4, MOV or WebM, up to 200 MB) ", montage: "Photos (2 to 10, in order) " }[k];
  file.value = "";
}
document.querySelectorAll("input[name=kind]").forEach((r) => r.addEventListener("change", showKind));

$("new").addEventListener("submit", async (ev) => {
  ev.preventDefault();
  const msg = $("formmsg"), fd = new FormData();
  const file = $("image").files[0];
  if (!file) return;
  fd.append("title", $("title").value); fd.append("brief", $("brief").value);
  let path = "/api/posts";
  if (kind() === "montage") {
    path = "/api/montages";
    [...$("image").files].forEach((f) => fd.append("photos", f));
    document.querySelectorAll("input[name=platforms]:checked").forEach((c) => fd.append("platforms", c.value));
    fd.append("texts", $("slidetexts").value); fd.append("sound", !$("beat").checked ? "none" : $("phonk").checked ? "phonk" : "beat");
    fd.append("captions", $("wordcaps").checked ? "words" : "lines");
    if ($("narration").value.trim()) fd.append("narration", $("narration").value);
    msg.className = "msg"; msg.textContent = "Sending the photos to Montage…";
  } else if (kind() === "video") {
    path = "/api/videos";
    fd.append("video", file);
    document.querySelectorAll("input[name=platforms]:checked").forEach((c) => fd.append("platforms", c.value));
    fd.append("hook", $("hook").value); fd.append("jump_cuts", $("jumpcuts").checked ? "1" : "0");
    msg.className = "msg"; msg.textContent = "Uploading to Splice…";
  } else {
    fd.append("image", file);
    msg.className = "msg"; msg.textContent = "Sending to Reel…";
  }
  try {
    await api(path, "POST", fd);
    msg.textContent = "Received. Watch the agents work.";
    $("new").reset(); showKind();
    refresh(true);
  } catch (e) { msg.textContent = e.message; msg.className = "msg err"; }
});

$("checknow").addEventListener("click", async (ev) => {
  const b = ev.currentTarget; b.disabled = true;
  try { const r = await api("/api/chief/check", "POST"); model.chief = r.chief; renderChief(r.chief); drawOffice(); }
  catch (e) { /* shown on the next poll */ }
  finally { b.disabled = false; }
});

// ---- coming back from TikTok or Google after connecting --------------------------------------------------------------------
(() => {
  const q = new URLSearchParams(window.location.search);
  const result = q.get("connect");
  if (!result) return;
  const name = PLAT[q.get("platform")] || "The account";
  const text = { ok: `${name} is connected.`, declined: `${name} was not connected: permission was not given.`,
    failed: `${name} could not be connected. Check the app keys and try again.`, expired: "That connection attempt expired. Try again." }[result];
  if (text) { const b = $("banner"); b.textContent = text; b.hidden = false; b.className = result === "ok" ? "banner" : "banner err"; }
  history.replaceState(null, "", "/");
})();

refresh(true);
setInterval(() => refresh(false), 2000);

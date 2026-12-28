"use strict";
// Agent HQ dashboard: a pixel office that shows the agents working, the posts waiting for you, what is scheduled, the platforms
// and the manager's report. All text from the server is written with textContent, never innerHTML.

const $ = (id) => document.getElementById(id);
const KEY_STORE = "agent-hq-key";
const getKey = () => { try { return sessionStorage.getItem(KEY_STORE) || ""; } catch { return ""; } };
const NEEDS = ["ready_for_approval", "blocked"];
const LABEL = {
  new: "received", editing: "editing", checking_edit: "checking the edit", thumbnail: "making thumbnails", drafting: "writing",
  reviewing: "reviewing", ready_for_approval: "needs your OK", blocked: "needs you", scheduled: "scheduled", posted: "done ✓",
  failed: "failed", rejected: "rejected",
};
const ORDER = ["tiktok", "youtube", "facebook"];     // the cards in this order (the server sends them sorted by name)
const PLAT = { tiktok: "TikTok", youtube: "YouTube Shorts", facebook: "Facebook" };
// dates are shown in the owner's time zone (chosen in "When posts go out"); the browser knows every zone by name
let zoneName = "Asia/Manila", zoneShort = "Manila";
const fmt = (zone) => new Intl.DateTimeFormat("en-GB", { timeZone: zone, month: "short", day: "numeric", hour: "numeric", minute: "2-digit", hour12: true });
let when = fmt(zoneName);
function useZone(tz) {
  if (!tz || tz.name === zoneName) return false;
  zoneName = tz.name; zoneShort = tz.short;
  try { when = fmt(zoneName); } catch { when = fmt("UTC"); }
  return true;
}
const ago = (ts) => {
  if (!ts) return "never";
  const s = Math.max(0, (Date.now() - new Date(ts).getTime()) / 1000);
  if (s < 90) return "just now";
  if (s < 5400) return `${Math.round(s / 60)} min ago`;
  if (s < 129600) return `${Math.round(s / 3600)} h ago`;
  return `${Math.round(s / 86400)} days ago`;
};

// Each workspace lives at its own address (/w/<name>/); the first one stays at /. Every call goes to this page's workspace.
const BASE = (location.pathname.match(/^\/w\/[a-z0-9][a-z0-9-]{1,30}/) || [""])[0];
const at = (p) => (typeof p === "string" && p.startsWith("/") && !p.startsWith("/static/") && !p.startsWith("/api/hub/") && !p.startsWith("/auth/") && !p.startsWith("/login") ? BASE + p : p);
async function api(path, method = "GET", body) {
  const headers = { "X-Requested-With": "agent-hq" };
  if (getKey()) headers["X-Admin-Key"] = getKey();
  let payload;
  if (body instanceof FormData) payload = body;
  else if (body) { headers["Content-Type"] = "application/json"; payload = JSON.stringify(body); }
  const res = await fetch(at(path), { method, headers, body: payload });
  if (res.status === 401) {
    const why = await res.clone().json().catch(() => ({}));
    if (why.login) { location.href = `/login?next=${encodeURIComponent(BASE + "/")}`; throw new Error("Sign in first."); }
    askKey(); throw new Error("An admin key is needed.");
  }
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

// ---- the office: a 3D view (office3d.js) and a Workflow view, with tabs ------------------------------------------------------
// The 3D office uses the three.js kept in static/vendor; if it cannot load (no WebGL) the Workflow view is shown instead.
let model = null;     // the last /api/state
let office = null;    // the 3D office, once loaded
const emotes = new Map();

const views = { office: $("office3d"), workflow: $("workflow") };
function showView(name) {
  for (const [k, node] of Object.entries(views)) node.hidden = k !== name;
  document.querySelectorAll(".viewtabs button").forEach((b) => b.setAttribute("aria-pressed", String(b.dataset.view === name)));
  try { localStorage.setItem("agent-hq-view", name); } catch { /* not remembered */ }
}
document.querySelectorAll(".viewtabs button").forEach((b) => b.addEventListener("click", () => showView(b.dataset.view)));
let startView = "office";
try { startView = localStorage.getItem("agent-hq-view") || "office"; } catch { /* default */ }
showView(startView);

import("/static/office3d.js")
  .then((m) => {
    // first click: the robot says what it is doing; a second click while it talks opens its card
    office = m.createOffice($("office3d"), { onPick: (k) => {
      const a = model && model.agents.find((x) => x.key === k);
      if (office.speaking(k) || !a) openCard(k); else office.say(k, whatIDo(a));
    } });
    if (model) office.sync(model);
  })
  .catch(() => {
    $("office3d").replaceChildren(el("p", { className: "empty", textContent: "The 3D office could not start in this browser. The Workflow view shows the same team." }));
    showView("workflow");
  });

function syncOffice(m) {
  if (office) office.sync(m);
  renderWorkflow(m);
}

// ---- the Workflow view: every agent as a card, connected in the order the work flows -------------------------------------------
const FLOW = {
  pos: {
    echo: [20, 30], montage: [210, 30], splice: [400, 30], proof: [590, 30], frame: [780, 30],
    reel: [20, 165], quill: [210, 165], judge: [495, 165], scout: [780, 165],
    chief: [20, 300], toon: [258, 300], clock: [495, 300], postie: [780, 300], lookout: [780, 400],
  },
  edges: [["toon", "montage"], ["echo", "montage"], ["montage", "splice"], ["splice", "proof"], ["proof", "frame"], ["frame", "scout"], ["scout", "judge"],
          ["reel", "quill"], ["quill", "judge"], ["judge", "clock"], ["clock", "postie"], ["lookout", "postie"]],
  colors: { reel: "#e0793f", splice: "#c45ab3", montage: "#ff8fab", echo: "#5fd4f0", proof: "#4f9fd6", frame: "#e3b341", quill: "#6a7fd1",
            scout: "#59b36b", judge: "#b84a62", clock: "#3d9a9a", postie: "#d1b44a", chief: "#3b4f8f", toon: "#ff6f3c", lookout: "#7fb069" },
};
const CW = 180, CH = 64, NS = "http://www.w3.org/2000/svg";
const svgEl = (tag, attrs = {}, ...kids) => { const n = document.createElementNS(NS, tag); for (const [k, v] of Object.entries(attrs)) n.setAttribute(k, v); kids.forEach((k) => n.append(k)); return n; };

function renderWorkflow(m) {
  const box = $("workflow");
  const sig = JSON.stringify(m.agents.map((a) => [a.key, a.state, a.text]));
  if (box.dataset.sig === sig) return;
  const focused = document.activeElement && box.contains(document.activeElement) ? document.activeElement.dataset.key : null;
  box.dataset.sig = sig;
  const byKey = Object.fromEntries(m.agents.map((a) => [a.key, a]));
  const svg = svgEl("svg", { viewBox: "0 0 980 480", class: "flow", role: "group", "aria-label": "How work flows between the agents" });
  svg.append(svgEl("defs", {}, svgEl("marker", { id: "arrow", viewBox: "0 0 10 10", refX: "9", refY: "5", markerWidth: "7", markerHeight: "7", orient: "auto-start-reverse" },
    svgEl("path", { d: "M0,0 L10,5 L0,10 z", fill: "#7b8f99" }))));
  const centre = (k, side) => { const [x, y] = FLOW.pos[k]; return side === "r" ? [x + CW, y + CH / 2] : side === "l" ? [x, y + CH / 2] : side === "b" ? [x + CW / 2, y + CH] : [x + CW / 2, y]; };
  for (const [from, to] of FLOW.edges) {
    if (!FLOW.pos[from] || !FLOW.pos[to]) continue;
    const [fx, fy] = FLOW.pos[from], [tx, ty] = FLOW.pos[to];
    let a, b;
    if (fy === ty) { a = centre(from, tx > fx ? "r" : "l"); b = centre(to, tx > fx ? "l" : "r"); }
    else if (fx === tx) { a = centre(from, ty > fy ? "b" : "t"); b = centre(to, ty > fy ? "t" : "b"); }
    else { a = centre(from, tx > fx ? "r" : "l"); b = centre(to, tx > fx ? "l" : "r"); }
    const live = [from, to].some((k) => byKey[k] && byKey[k].state === "working");
    const mid = (a[0] + b[0]) / 2;
    svg.append(svgEl("path", { d: `M${a[0]},${a[1]} C${mid},${a[1]} ${mid},${b[1]} ${b[0]},${b[1]}`, class: live ? "edge live" : "edge", "marker-end": "url(#arrow)" }));
  }
  // Chief watches everyone
  const [cx, cy] = centre("chief", "r");
  for (const k of Object.keys(FLOW.pos)) if (k !== "chief" && byKey[k]) { const [x, y] = centre(k, "b"); svg.append(svgEl("line", { x1: cx, y1: cy, x2: x, y2: y, class: "watch" })); }
  for (const [k, [x, y]] of Object.entries(FLOW.pos)) {
    const a = byKey[k]; if (!a) continue;
    const working = a.state === "working";
    const g = svgEl("g", { class: working ? "node working" : "node", tabindex: "0", role: "button", "data-key": k,
      "aria-label": `${a.name}, ${a.role}: ${working ? a.text : "idle"}. Open card` });
    g.append(svgEl("rect", { x, y, width: CW, height: CH, rx: 12, class: "card-bg" }),
      svgEl("rect", { x: x + 10, y: y + 14, width: 36, height: 36, rx: 9, fill: FLOW.colors[k] || "#888" }),
      svgEl("rect", { x: x + 17, y: y + 24, width: 22, height: 12, rx: 3, fill: "#1b2233" }),
      svgEl("circle", { cx: x + 23, cy: y + 30, r: 2.5, fill: "#7ff6ff" }), svgEl("circle", { cx: x + 33, cy: y + 30, r: 2.5, fill: "#7ff6ff" }));
    const name = svgEl("text", { x: x + 56, y: y + 28, class: "n" }); name.textContent = a.name;
    const role = svgEl("text", { x: x + 56, y: y + 46, class: "r" }); role.textContent = working ? (a.text.length > 18 ? a.text.slice(0, 17) + "…" : a.text) : a.role;
    g.append(name, role);
    g.addEventListener("click", () => openCard(k));
    g.addEventListener("keydown", (e) => { if (e.key === "Enter" || e.key === " ") { e.preventDefault(); openCard(k); } });
    svg.append(g);
  }
  box.replaceChildren(svg);
  if (focused) { const again = box.querySelector(`[data-key="${focused}"]`); if (again) again.focus(); }
}

// ---- the agent card --------------------------------------------------------------------------------------------------------------
function statusOf(key) {
  if (office) return office.status(key);
  const a = model && model.agents.find((x) => x.key === key);
  return a ? (a.state === "working" ? `Working: ${a.text}` : "Idle, waiting for work") : "";
}

// What an agent tells you when you click it: what it is doing right now, or what it did last.
function whatIDo(a) {   // short: it has to fit a small speech box
  const cut = (t, n) => (t.length > n ? t.slice(0, n - 1) + "…" : t);
  if (a.state === "working") return `I'm ${a.name}. Working on: ${cut(a.text, 32)}`;
  if (a.last_task) return `I'm ${a.name}. Free now. Last: ${cut(a.last_task, 26)}`;
  return `I'm ${a.name}, ${a.role.toLowerCase()}. Free now.`;
}

function openCard(key) {
  const a = model && model.agents.find((x) => x.key === key);
  if (!a) return;
  const score = ((model.chief || {}).scorecard || []).find((x) => x.key === key);
  const box = $("agentcard"), body = $("agentcardbody");
  const list = (title, items) => el("div", {}, el("h4", { textContent: title }), el("ul", {}, ...items.map((t) => el("li", { textContent: t }))));
  const status = el("p", { className: "status-line", textContent: whatIDo(a) });
  const hi = el("button", { type: "button", className: "primary", textContent: "Show me in the office" });
  hi.onclick = () => { box.close(); goTo("home"); showView(office ? "office" : "workflow"); if (office) setTimeout(() => office.say(key, whatIDo(a)), 150); };
  const close = el("button", { type: "button", textContent: "Close" });
  close.onclick = () => box.close();
  body.replaceChildren(
    el("h3", { id: "agentcardtitle", textContent: `${a.name} · ${a.role}` }),
    el("p", { className: "when", textContent: a.room }), status,
    list("Does on its own", a.alone), list("Asks you first", a.ask),
    score ? el("p", { className: "when", textContent: `Last 24 hours: ${score.done_24h} done, ${score.errors_24h} errors · last active ${ago(score.last)}` }) : "",
    el("div", { className: "row" }, hi, close),
  );
  if (!box.open) box.showModal();
  const live = setInterval(() => { if (!box.open) clearInterval(live); else status.textContent = statusOf(key); }, 1000);
}

// for the browser tests: where everyone is (no data beyond what the page already shows)
window.agentHQ = { agents: () => (office ? office.agents() : []), screenPos: (key) => (office ? office.screenPos(key) : null), ready: () => !!office };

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
const twelve = (hhmm) => { const [h, mm] = hhmm.split(":").map(Number); return `${((h + 11) % 12) + 1}:${String(mm).padStart(2, "0")} ${h < 12 ? "AM" : "PM"}`; };

function renderTop(m) {
  const b = m.brand, sig = JSON.stringify([b.name, b.handle]);
  if ($("brand").dataset.sig !== sig) {
    $("brand").dataset.sig = sig;
    $("brand").replaceChildren(el("span", { className: "avatar", textContent: (b.name || "?")[0].toUpperCase(), "aria-hidden": "true" }),
      el("span", {}, el("b", { textContent: b.name }), el("small", { textContent: b.handle })));
  }
  const pub = Object.values(m.platforms || {}).some((p) => /public/i.test(p.privacy || ""));
  const video = { "dry-run": "Videos: practice mode (nothing is posted)", webhook: "Videos: sent to your webhook",
    live: `Videos: posting live (${pub ? "public" : "private"})` }[m.video_posting];
  const chips = [
    chip(m.ai ? "AI captions on" : "Captions from templates", m.ai),
    chip(m.voice ? `Voice: ${m.voice_engine === "kokoro" ? "free local voice" : "Gemini"}` : "No voice set up", m.voice),
    chip(video, m.video_posting !== "dry-run"),
    chip("You approve every post", true),
  ];
  chips[2].title = "Practice mode writes what would be posted to a file and posts nothing. Set VIDEO_POSTING to post for real.";
  $("chips").replaceChildren(...chips);
  renderSchedule(b);
  const low = (t) => t[0].toLowerCase() + t.slice(1);     // keep names like YouTube and TikTok as they are
  const legendSig = m.agents.map((a) => a.key).join();
  if ($("legend").dataset.sig === legendSig) return;   // rebuild only when the team changes (keeps keyboard focus)
  $("legend").dataset.sig = legendSig;
  $("legend").replaceChildren(...m.agents.map((a) => {
    const dot = el("span", { className: "dotc", "aria-hidden": "true" });
    dot.style.background = FLOW.colors[a.key] || "#888";
    const open = el("button", { type: "button", className: "linkish", "aria-label": `${a.name}, ${a.role}: open card`,
      title: `${a.name} does: ${low(a.alone[0])}. Asks you first: ${low(a.ask[0])}.` }, dot, a.name, el("span", { className: "role", textContent: a.role }));
    open.onclick = () => openCard(a.key);
    return el("li", {}, open);
  }));
}

function renderSchedule(b) {
  const box = $("schedule"), sig = JSON.stringify([b.slots, b.platform_slots, b.platform_caps, b.daily_cap, b.time_zone, b.post_on_approve, b.upload_gap_hours, b.tiktok_by_hand, b.youtube_books, b.youtube_can_book]);
  if (box.dataset.sig === sig || box.contains(document.activeElement) && ["SELECT", "INPUT"].includes(document.activeElement.tagName)) return;
  box.dataset.sig = sig;
  const tz = b.time_zone || { name: "Asia/Manila", short: "Manila", label: "Philippines: Manila (UTC+8)" };
  const pick = el("select", { id: "tzpick" }, ...(b.time_zones || []).map((z) => el("option", { value: z.name, textContent: z.label, selected: z.name === tz.name })));
  const tzmsg = el("p", { className: "msg", role: "status" });
  pick.onchange = async () => {
    pick.disabled = true;
    try {
      await api("/api/settings/time_zone", "POST", { zone: pick.value });
      tzmsg.textContent = "Saved. New posts are slotted in this time zone; posts already scheduled keep their moment."; tzmsg.className = "msg ok";
      await refresh(true);
    } catch (e) { tzmsg.textContent = e.message; tzmsg.className = "msg err"; }
    finally { pick.disabled = false; }
  };
  const auto = document.querySelector("#room-sec label.switch small");
  if (auto) auto.textContent = `Every day after 8:00 AM (${tz.short} time)`;
  const row = (label, sub, times) => el("div", { className: "srow" }, el("span", { className: "slabel" }, label, el("small", { textContent: sub })),
    ...times.map((t) => el("span", { className: "time", textContent: twelve(t) })));
  const caps = b.platform_caps || {};
  box.replaceChildren(
    row("TikTok", `up to ${caps.tiktok || b.daily_cap} a day`, (b.platform_slots || {}).tiktok || []),
    row("YouTube Shorts", `up to ${caps.youtube || b.daily_cap} a day`, (b.platform_slots || {}).youtube || []),
    row("Photos", `up to ${b.daily_cap} a day`, b.slots || []),
    el("p", { className: "foot", textContent: `Times are ${tz.short} time. After you approve a post, Clock gives it the next free time on its list. Change the times in brand/pixel.json.` }),
    el("label", { className: "tzrow", htmlFor: "tzpick" }, "Your time zone", pick),
    (() => {
      const box2 = el("input", { type: "checkbox", id: "postnow", checked: !!b.post_on_approve });
      box2.onchange = async () => {
        try {
          await api("/api/settings/post_on_approve", "POST", { on: box2.checked });
          tzmsg.textContent = box2.checked ? "Approved videos now go out right away on each connected platform."
            : "Approved videos now wait for the next posting time."; tzmsg.className = "msg ok";
          await refresh(true);
        } catch (e) { tzmsg.textContent = e.message; tzmsg.className = "msg err"; box2.checked = !box2.checked; }
      };
      return el("label", { className: "switch postnow" }, box2, el("span", { className: "track", "aria-hidden": "true" }),
        el("span", { className: "sw-text" }, el("b", { textContent: "Upload as soon as I approve" }),
          el("small", { textContent: "Off: Clock waits for the next posting time above" })));
    })(),
    (() => {
      const box3 = el("input", { type: "checkbox", id: "ttbyhand", checked: !!b.tiktok_by_hand });
      box3.onchange = async () => {
        try {
          await api("/api/settings/tiktok_by_hand", "POST", { on: box3.checked });
          tzmsg.textContent = box3.checked ? "Approved TikTok videos now wait here, with their time, for you to schedule them in TikTok Studio."
            : "Approved TikTok videos now go through the TikTok app connection (your TikTok inbox until TikTok reviews the app)."; tzmsg.className = "msg ok";
          await refresh(true);
        } catch (e) { tzmsg.textContent = e.message; tzmsg.className = "msg err"; box3.checked = !box3.checked; }
      };
      return el("label", { className: "switch postnow" }, box3, el("span", { className: "track", "aria-hidden": "true" }),
        el("span", { className: "sw-text" }, el("b", { textContent: "Post TikTok from TikTok Studio" }),
          el("small", { textContent: "Public posts on schedule without TikTok's app review: the video waits here until it is scheduled there" })));
    })(),
    (() => {
      const box4 = el("input", { type: "checkbox", id: "ytbooks", checked: !!b.youtube_books });
      box4.onchange = async () => {
        try {
          await api("/api/settings/youtube_books", "POST", { on: box4.checked });
          tzmsg.textContent = box4.checked ? "Videos for later are now uploaded early, and YouTube publishes them at their time."
            : "YouTube videos are now uploaded when their time comes, so this computer must be on. Booked ones stay booked."; tzmsg.className = "msg ok";
          await refresh(true);
        } catch (e) { tzmsg.textContent = e.message; tzmsg.className = "msg err"; box4.checked = !box4.checked; }
      };
      return el("label", { className: "switch postnow" }, box4, el("span", { className: "track", "aria-hidden": "true" }),
        el("span", { className: "sw-text" }, el("b", { textContent: "Let YouTube publish later videos itself" }),
          el("small", { textContent: b.youtube_can_book ? "Uploaded early, public at the booked time, even with this computer off"
            : "Needs YouTube posting set to live and public" })));
    })(),
    (() => {
      const gap = el("input", { type: "number", min: 0, max: 24, step: 0.5, value: b.upload_gap_hours || 0, className: "num", id: "uploadgap" });
      const save = el("button", { type: "button", className: "small", textContent: "Save" });
      save.onclick = async () => {
        try {
          const r = await api("/api/settings/upload_gap", "POST", { hours: gap.value });
          tzmsg.textContent = r.upload_gap_hours ? `Uploads to the same platform now wait at least ${r.upload_gap_hours} hours after the last one.`
            : "Uploads are no longer spaced out."; tzmsg.className = "msg ok";
          await refresh(true);
        } catch (e) { tzmsg.textContent = e.message; tzmsg.className = "msg err"; }
      };
      return el("div", { className: "row gaprow" }, el("label", { className: "inline", htmlFor: "uploadgap" }, "Space uploads at least ", gap, " hours apart"), save);
    })(),
    tzmsg,
  );
}

function renderFeed(events) {
  const feed = $("feed");
  if (!events.length) { feed.replaceChildren(el("li", { textContent: "Nothing yet. Send a photo or a video to get started." })); return; }
  feed.replaceChildren(...events.map((e) => {
    const li = el("li", { className: e.level && e.level !== "info" ? `lvl-${e.level}` : "" },
      el("b", { textContent: e.agent[0].toUpperCase() + e.agent.slice(1) }), `${e.post_id ? " #" + e.post_id : ""}: ${e.message}`,
      el("span", { className: "ago", textContent: ago(e.ts) }));
    li.style.setProperty("--agentc", FLOW.colors[e.agent] || "#6b7896");
    return li;
  }));
}

const SETUP = {
  youtube: {
    portal: ["Google Cloud console", "https://console.cloud.google.com/apis/library/youtube.googleapis.com"],
    steps: [
      "Create a project (or pick one) and enable YouTube Data API v3.",
      "OAuth consent screen: choose External, fill in the app name, your email, and a home page and privacy page link, then press Publish app (an app left in Testing makes the sign-in expire every 7 days).",
      "Credentials → Create credentials → OAuth client ID → Web application, with this authorised redirect URI:",
    ],
    env: ["YOUTUBE_CLIENT_ID=…", "YOUTUBE_CLIENT_SECRET=…", "VIDEO_POSTING=live"],
    after: "Press Connect YouTube Shorts and choose the channel to post to (Google warns the app is unverified: press Continue).",
    limit: "Until Google reviews the app, YouTube keeps every upload from it private: you switch each one to Public in YouTube Studio.",
  },
  tiktok: {
    portal: ["TikTok for Developers", "https://developers.tiktok.com/apps/"],
    steps: [
      "Create an app and add Login Kit and the Content Posting API (Direct Post).",
      "Add this redirect URI to Login Kit (TikTok only accepts https addresses):",
    ],
    env: ["TIKTOK_CLIENT_KEY=…", "TIKTOK_CLIENT_SECRET=…", "TIKTOK_REDIRECT_URI=https://…/connect/tiktok/callback", "VIDEO_POSTING=live"],
    after: "Press Connect TikTok and log in to the TikTok account to post to.",
    limit: "Until TikTok reviews the app, its posts can only be seen by you (Only me).",
  },
};

function platformState(p) {
  if (p.paused) return ["Paused", "warn"];
  if (p.buffer && p.buffer.connected && p.buffer.problem) return ["Buffer key refused", "warn"];
  if (p.connected && p.problem && !(p.buffer && p.buffer.connected)) return ["Sign-in expired", "warn"];
  if (p.buffer && p.buffer.connected) return p.mode === "live" ? ["Through Buffer", "on"] : ["Buffer, test run", "warn"];
  if (p.connected) return p.mode === "live" ? ["Connected", "on"] : ["Connected, test run", "warn"];
  if (p.configured) return ["Ready to connect", "warn"];
  if (p.buffer && p.buffer.key_saved) return ["No channel in Buffer", "warn"];
  return ["Not connected", ""];
}

function platformNote(key, p) {
  const name = PLAT[key];
  if (p.buffer && p.buffer.connected && p.buffer.problem) return `Buffer no longer accepts the saved API key, so nothing can reach ${name}. Make a new key in Buffer (Settings, API) and save it below.`;
  if (p.buffer && p.buffer.connected) return p.mode === "live"
    ? `Approved videos are published by Buffer as ${p.buffer.account}, public, with the caption and hashtags.`
    : `Buffer is connected, but VIDEO_POSTING is "${p.mode}", so nothing is sent. Set VIDEO_POSTING=live in .env.`;
  if (key === "facebook" && !(p.buffer && p.buffer.connected)) return p.buffer && p.buffer.key_saved
    ? "Your Buffer key works, but Buffer has no Facebook Page connected yet. Connect your Page in Buffer (Channels), then press Check again below."
    : "Facebook goes through Buffer, so there is no separate sign-in: connect your Facebook Page in Buffer, then paste your Buffer key below.";
  if (p.connected && p.problem) return `The saved sign-in for ${p.account} no longer works, so nothing can be sent to ${name}. Press Reconnect and allow access again.`;
  if (p.connected && p.mode === "live") return `Posting as ${p.account}.`;
  if (p.connected) return `Connected as ${p.account}, but VIDEO_POSTING is "${p.mode}", so nothing is sent to ${name}. Set VIDEO_POSTING=live in .env.`;
  if (p.configured) return `The app keys are set. Press Connect to sign in to ${name}.`;
  if (p.mode === "live") return `Not connected yet: approved videos skip ${name} until you connect it below (post there by hand meanwhile).`;
  return p.mode === "webhook" ? `Approved posts go to your webhook (n8n, Make or Zapier), not straight to ${name}.`
    : `Test run: approved posts are saved to data/outbox and nothing is sent to ${name}. Upload them yourself, or connect the account below.`;
}

function copyButton(text) {
  const b = el("button", { type: "button", className: "small ghostcopy", textContent: "Copy" });
  b.onclick = async () => {
    try { await navigator.clipboard.writeText(text); b.textContent = "Copied"; } catch { b.textContent = "Select it"; }
    setTimeout(() => { b.textContent = "Copy"; }, 1600);
  };
  return b;
}

function setupGuide(key, p) {
  const g = SETUP[key];
  const uri = p.redirect_uri || "";
  const httpsOk = key !== "tiktok" || uri.startsWith("https://");
  const steps = g.steps.map((t) => el("li", {}, t));
  steps[0].prepend(el("a", { href: g.portal[1], target: "_blank", rel: "noopener", textContent: g.portal[0] }), ": ");
  steps[steps.length - 1].append(el("div", { className: "uri" }, el("code", { textContent: uri }), copyButton(uri)));
  if (!httpsOk) steps[steps.length - 1].append(el("p", { className: "warnline",
    textContent: "This address is http, so TikTok will refuse it. Put Agent HQ behind an https address (a tunnel or a hosted server) and set TIKTOK_REDIRECT_URI to it." }));
  const names = key === "youtube" ? ["Client ID", "Client secret"] : ["Client key", "Client secret"];
  const idBox = el("input", { type: "password", autocomplete: "off", spellcheck: false, "aria-label": `${PLAT[key]} ${names[0]}`, placeholder: names[0] });
  const secretBox = el("input", { type: "password", autocomplete: "off", spellcheck: false, "aria-label": `${PLAT[key]} ${names[1]}`, placeholder: names[1] });
  const keyMsg = el("p", { className: "msg", role: "status" });
  const save = el("button", { type: "submit", className: "small primary", textContent: "Save the keys" });
  const keyForm = el("form", { className: "keyform" }, el("label", {}, names[0], idBox), el("label", {}, names[1], secretBox), save, keyMsg);
  keyForm.onsubmit = async (ev) => {
    ev.preventDefault();
    save.disabled = true;
    try {
      await api(`/api/platforms/${key}/keys`, "POST", { id: idBox.value, secret: secretBox.value });
      idBox.value = ""; secretBox.value = "";
      keyMsg.textContent = "Saved. Now press Connect."; keyMsg.className = "msg ok";
      $("platforms").dataset.sig = ""; await refresh(true);
    } catch (e) { keyMsg.textContent = e.message; keyMsg.className = "msg err"; }
    finally { save.disabled = false; }
  };
  return el("details", { className: "guide" },
    el("summary", { textContent: `How to connect ${PLAT[key]}` }),
    el("ol", {}, ...steps,
      el("li", {}, `Paste the app's ${names[0]} and ${names[1]} here. They stay on this computer and are never shown again:`, keyForm),
      el("li", {}, g.after)),
    el("p", { className: "limit", textContent: g.limit }));
}

// TikTok and Facebook through Buffer: TikTok's own connection can only leave a draft and Facebook has no connection a personal tool may use,
// so a free Buffer account publishes them. One key carries both channels.
function bufferPanel(key, p) {
  const name = PLAT[key];
  const msg = el("p", { className: "msg", role: "status" });
  const done = async (text) => { msg.textContent = text; msg.className = "msg ok"; $("platforms").dataset.sig = ""; await refresh(true); };
  const fail = (e) => { msg.textContent = e.message; msg.className = "msg err"; };
  const ask = (label, url, after, cls = "small") => {
    const b = el("button", { type: "button", className: cls, textContent: label });
    b.onclick = async () => {
      b.disabled = true;
      try { await api(url, "POST"); b.blur(); await done(after); }
      catch (e) { fail(e); b.disabled = false; }
    };
    return b;
  };
  if (p.buffer.connected) {
    return el("div", {}, el("div", { className: "row" },
      key === "facebook" ? ask("Disconnect Facebook", "/api/connections/facebook/disconnect", "Facebook disconnected.") : "",
      ask("Disconnect Buffer", "/api/buffer/remove", "Buffer disconnected.")), msg);
  }
  if (p.buffer.key_saved) {      // the key works, this service has no channel in Buffer yet
    return el("div", {}, el("div", { className: "row" }, ask(`Check again`, "/api/buffer/refresh", "Checked.", "small primary"),
      ask("Disconnect Buffer", "/api/buffer/remove", "Buffer disconnected.")), msg);
  }
  // "new-password": a browser ignores "off" on these and would fill a saved password into the box, then send it to Buffer
  const keyBox = el("input", { type: "password", autocomplete: "new-password", spellcheck: false, "aria-label": "Buffer API key", placeholder: "Buffer API key" });
  const save = el("button", { type: "submit", className: "small primary", textContent: "Connect Buffer" });
  const form = el("form", { className: "keyform" }, el("label", {}, "API key", keyBox), save, msg);
  form.onsubmit = async (ev) => {
    ev.preventDefault();
    save.disabled = true;
    try { await api("/api/buffer", "POST", { key: keyBox.value }); keyBox.value = ""; save.blur(); keyBox.blur(); await done("Connected."); }
    catch (e) { fail(e); }
    finally { save.disabled = false; }
  };
  return el("details", { className: "guide" },
    el("summary", { textContent: key === "facebook" ? "Connect your Facebook Page (free, through Buffer)" : "Publish TikTok with the caption automatically (free, through Buffer)" }),
    el("ol", {},
      el("li", {}, "Make a free account at ", el("a", { href: "https://buffer.com", target: "_blank", rel: "noopener", textContent: "buffer.com" }), " and verify your email."),
      el("li", {}, `In Buffer, connect your ${name} ${key === "facebook" ? "Page" : "account"} as a channel.`),
      el("li", {}, "Open ", el("a", { href: "https://publish.buffer.com/settings/api", target: "_blank", rel: "noopener", textContent: "Buffer's API settings" }),
        " and create a key with all its permissions switched on."),
      el("li", {}, "Paste the key here. It stays on this computer and is never shown again. The same key carries TikTok and Facebook:", form)),
    el("p", { className: "limit", textContent: key === "facebook" ? "Facebook gets the same caption as TikTok unless you edit it on the post. Videos up to 90 seconds go out as Reels, longer ones as a normal video post."
      : "Switch “Post TikTok from TikTok Studio” off under Schedule, or it takes priority." }));
}

// the "Get started" checklist above the platform cards: what is done, what is next, and what is optional
function renderSetup(m) {
  const box = $("setupcheck");
  const p = m.platforms || {};
  const live = m.video_posting === "live";
  const via = (k) => !!(p[k] && ((p[k].buffer && p[k].buffer.connected) || (p[k].connected && !p[k].problem)));
  const rows = [
    [live, "Switch on real posting", live ? "Real posting is on." : "Posting is in test mode: videos are only saved to data/outbox. Set VIDEO_POSTING=live in the .env file and restart.", false],
    [via("youtube"), "YouTube Shorts", via("youtube") ? `Connected${p.youtube.account ? " as " + p.youtube.account : ""}.` : "Press Connect YouTube Shorts below (one click once the app keys are set).", false],
    [via("tiktok"), "TikTok", via("tiktok") ? "Connected." : "Easiest: paste a Buffer key on the TikTok card below.", false],
    [via("facebook"), "Facebook", via("facebook") ? "Connected through Buffer." : "Paste the same Buffer key on the Facebook card below.", false],
    [!!m.ai, "AI-written captions", m.ai ? "On." : "Without a Gemini key the captions come from simple templates. Add GEMINI_API_KEY to .env for better ones.", true],
  ];
  const connected = ["youtube", "tiktok", "facebook"].filter(via).length;
  const ready = live && connected > 0;
  const sig = JSON.stringify([rows.map((r) => r[0]), connected]);
  if (box.dataset.sig === sig) return;
  box.dataset.sig = sig;
  const list = el("ul", { className: "setuplist" }, ...rows.map(([ok, title, text, optional]) =>
    el("li", { className: ok ? "done" : "todo" },
      el("span", { className: `chip ${ok ? "on" : optional ? "" : "warn"}`, textContent: ok ? "Done" : optional ? "Optional" : "To do" }),
      el("b", { textContent: " " + title + " " }), el("span", { textContent: text }))));
  const head = el("summary", { textContent: ready ? `Get started: ready (${connected} platform${connected === 1 ? "" : "s"} connected)` : "Get started: what is left to set up" });
  const wrap = el("details", { className: "guide" }, head, list,
    el("p", { className: "limit", textContent: "Nothing is ever posted without your OK. WhatsApp approvals and the story desk are optional extras: see SETUP.md." }));
  wrap.open = !ready;
  box.replaceChildren(wrap);
}

function renderPlatforms(m) {
  const box = $("platforms");
  const sig = JSON.stringify(m.platforms);
  if (box.dataset.sig === sig || box.contains(document.activeElement)) return;
  const open = new Set([...box.querySelectorAll("details[open]")].map((d) => d.dataset.key));
  box.dataset.sig = sig;
  box.replaceChildren(...Object.entries(m.platforms).sort((x, y) => ORDER.indexOf(x[0]) - ORDER.indexOf(y[0])).map(([key, p]) => {
    const msg = el("p", { className: "msg", role: "status" });
    const [label, tone] = platformState(p);
    const row = el("div", { className: "plat" },
      el("div", { className: "plat-head" }, el("b", { textContent: p.label }), el("span", { className: `chip ${tone}`, textContent: label })),
      el("p", { className: "plat-note", textContent: platformNote(key, p) }));
    const buttons = el("div", { className: "row" });
    if (p.connected) {
      const b = el("button", { type: "button", textContent: "Disconnect", className: "small" });
      b.onclick = () => act(b, `/api/connections/${key}/disconnect`, null, msg); buttons.append(b);
    }
    if ((!p.connected || p.problem) && p.configured) {
      const b = el("button", { type: "button", textContent: p.connected ? `Reconnect ${PLAT[key]}` : `Connect ${PLAT[key]}`, className: "small" });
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
    if (buttons.childNodes.length) row.append(buttons);
    if (p.buffer) {
      const panel = bufferPanel(key, p);
      panel.dataset.key = "buffer";
      if (open.has("buffer")) panel.open = true;
      row.append(panel);
    }
    if (SETUP[key] && !p.connected && !(p.buffer && p.buffer.connected)) {
      const guide = setupGuide(key, p);
      guide.dataset.key = key;
      if (open.has(key)) guide.open = true;
      row.append(guide);
    }
    row.append(msg);
    return row;
  }));
}

// what Lookout found about the next uploads, above the manager's report
function lookoutNote(l) {
  if (!l || !l.checked_at) return [];
  return [el("p", { className: l.findings.length ? "verdict warn" : "verdict" }, `Next uploads: ${l.verdict}`,
    el("span", { className: "when", textContent: `  checked ${ago(l.checked_at)}` })),
  el("ul", { className: "findings" }, ...l.findings.map((f) => el("li", { className: `lvl-${f.level}` }, el("b", { textContent: "Before it goes: " }), f.text)))];
}

function renderChief(c, l = model && model.lookout) {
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
  box.replaceChildren(...lookoutNote(l), head, list, table);
}

// ---- post cards ---------------------------------------------------------------------------------------------------------
const blobs = new Map();
function blobUrl(path) {
  if (!blobs.has(path)) {
    blobs.set(path, fetch(at(path), { headers: getKey() ? { "X-Admin-Key": getKey() } : {} })
      .then((r) => (r.ok ? r.blob() : null)).then((b) => (b ? URL.createObjectURL(b) : null)).catch(() => null));
  }
  return blobs.get(path);
}
async function setSrc(node, path, bust) {
  const key = `${path}?v=${bust}`;
  const url = await blobUrl(key);
  if (url) node.src = url; else blobs.delete(key);   // not there yet: ask again on the next render
}

// "Publish at": a wall-clock time in the owner's zone. Approving then books the video for that moment.
function publishAtRow(p, msg) {
  const zone = model.brand.time_zone, at = (p.edit || {}).publish_at;
  const pick = el("input", { type: "datetime-local", "aria-label": `Publish time for ${p.title}, ${zoneShort} time`,
    value: at ? new Date(Date.parse(at) + zone.offset * 60000).toISOString().slice(0, 16) : "" });
  const set = el("button", { textContent: "Set time", className: "small" });
  set.onclick = () => act(set, `/api/posts/${p.id}/publish_at`, { at: pick.value }, msg);
  const ahead = at && Date.parse(at) > Date.now();
  return el("div", { className: "publishat" },
    el("label", {}, `Publish at (${zoneShort} time, optional)`, el("span", { className: "row" }, pick, set)),
    el("p", { className: "when", textContent: ahead ? `Approving books it for ${when.format(new Date(at))}.`
      : at ? "That time has passed: approving sends it the usual way." : "Left empty, approving sends it the usual way." }));
}

function photoCard(p, full) {
  const img = el("img", { alt: `Preview of ${p.title}`, width: 120, height: 150 });
  if (p.has_media) setSrc(img, `/api/media/${p.id}/feed`, p.id);
  const body = el("div", {}, el("h3", {}, p.title, el("span", { className: `status ${p.status}`, textContent: LABEL[p.status] || p.status })));
  const msg = el("p", { className: "msg", role: "status" });
  if (p.scheduled_at) body.append(el("div", { className: "when", textContent: `${p.status === "posted" ? "Posted" : "Scheduled"} ${when.format(new Date(p.posted_at || p.scheduled_at))} ${zoneShort} time` }));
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

// a copy YouTube or Buffer holds goes out without anyone pressing anything
const publishesItself = (d) => d.status === "inbox" && /booked on YouTube|handed to Buffer/.test(d.ref || "");

// "scheduled" is wrong when nothing will happen on its own: what is left needs the owner
function statusChip(p) {
  const ds = p.deliveries || [];
  const waiting = p.status === "scheduled" && ds.some((d) => d.status === "inbox")
    && !ds.some((d) => d.status === "scheduled" || publishesItself(d));
  return el("span", { className: `status ${waiting ? "waiting" : p.status}`, textContent: waiting ? "waiting for you" : LABEL[p.status] || p.status });
}

function tailButtons(p, body, msg) {
  const row = el("div", { className: "row" });
  if (p.status === "failed") { const r = el("button", { textContent: "Try again", className: "small" }); r.onclick = () => act(r, `/api/posts/${p.id}/retry`, null, msg); row.append(r); }
  if (["scheduled", "failed"].includes(p.status)) {
    const mine = el("button", { type: "button", className: "small", textContent: "I posted it myself" });
    mine.onclick = () => { mine.disabled = true; body.insertBefore(postedForm(p, msg), msg); };
    row.append(mine);
  }
  const ds = p.deliveries || [];
  const missing = ds.filter((d) => !["posted", "cancelled"].includes(d.status));
  // part of it is out already: the rest can be dropped without calling the whole video cancelled
  const canFinish = ["scheduled", "failed"].includes(p.status) && ds.some((d) => d.status === "posted") && missing.length && !missing.some(publishesItself);
  if (canFinish) {
    const label = `Done without ${missing.map((d) => PLAT[d.platform]).join(" and ")}`;
    const f = el("button", { type: "button", className: "small", textContent: label });
    f.title = "Moves it to Done as it is. The video files are deleted, as for any finished video.";
    f.onclick = () => {
      if (f.textContent === label) { f.textContent = "Press again to confirm"; setTimeout(() => { f.textContent = label; }, 4000); return; }
      act(f, `/api/posts/${p.id}/finish`, null, msg);
    };
    row.append(f);
  }
  if (p.status === "scheduled" && !canFinish) { const r = el("button", { className: "danger small", textContent: "Cancel" }); r.onclick = () => act(r, `/api/posts/${p.id}/reject`, null, msg); row.append(r); }
  if (["posted", "rejected"].includes(p.status)) {
    const r = el("button", { type: "button", className: "small", textContent: "Remove" });
    r.title = "Delete it from Agent HQ (nothing on TikTok or YouTube is touched)";
    r.onclick = () => act(r, `/api/posts/${p.id}/remove`, null, msg);
    row.append(r);
  }
  if (row.childNodes.length) body.append(row);
}

function postedForm(p, msg) {
  const inputs = {};
  const sent = new Set((p.deliveries || []).filter((d) => d.status === "posted").map((d) => d.platform));
  const open = (p.platforms || []).filter((key) => !sent.has(key));   // only ask for what is still to be posted
  const fields = open.map((key) => {
    inputs[key] = el("input", { type: "url", placeholder: key === "youtube" ? "https://youtube.com/shorts/…" : "https://www.tiktok.com/@you/video/…",
      "aria-label": `${PLAT[key]} link (optional)` });
    return el("label", {}, `${PLAT[key]} link `, el("span", { className: "opt", textContent: "optional" }), inputs[key]);
  });
  const save = el("button", { type: "submit", className: "small primary", textContent: "Mark as posted" });
  const form = el("form", { className: "postedform" },
    el("p", { className: "when", textContent: `${(p.deliveries || []).some((d) => /booked on YouTube/.test(d.ref || "")) ? "A video booked on YouTube still publishes by itself. " : ""}This stops the schedule (nothing will be sent) and marks it as posted. Paste the ${open.length === 1 ? "link if you want it" : "links if you want them"} on the card.` }),
    ...fields, el("div", { className: "row" }, save));
  form.onsubmit = (ev) => {
    ev.preventDefault();
    const links = {};
    Object.entries(inputs).forEach(([k, i]) => { if (i.value.trim()) links[k] = i.value.trim(); });
    act(save, `/api/posts/${p.id}/posted`, { links }, msg);
  };
  setTimeout(() => (fields.length ? inputs[open[0]] : save).focus(), 0);
  return form;
}

function editSummary(p) {
  const e = p.edit || {}, m = e.measured || {}, r = e.report || {};
  if (!m.seconds) return "";
  const bits = [`${m.seconds.toFixed(1)} s`, m.size === "1080x1920" ? "9:16" : m.size, m.lufs != null ? `${Math.round(m.lufs)} LUFS` : "no sound"];
  if (e.montage && e.montage.report) bits.push(`made from ${e.montage.report.photos} photos${e.montage.report.voice ? " with a voiceover" : ""}`);
  if (r.removed_quiet_seconds) bits.push(`${r.removed_quiet_seconds.toFixed(1)} s of quiet cut out`);
  if (r.cut_to_limit) bits.push("cut to the length limit");
  const t = e.transcript || {};
  if (t.match != null) bits.push(`voice says ${Math.round(t.match * 100)}% of the script`);
  if (t.captions) bits.push("subtitles ready");
  return `Edit: ${bits.join(" · ")}`;
}

function videoCard(p, full) {
  const bust = `${p.id}-${p.revisions}-${(p.thumb || {}).at}`;
  const cover = el("img", { alt: `Cover of ${p.title}`, width: 120, height: 213, className: "cover" });
  const framed = p.has_media && p.thumb && p.thumb.at !== undefined;   // Frame has made the cover and thumbnail
  if (framed) setSrc(cover, `/api/media/${p.id}/cover`, bust);
  const left = el("div", { className: "media" }, cover);
  if (p.has_media && !(p.edit || {}).freed) {   // a done video keeps only its thumbnail and links
    const watch = el("button", { type: "button", className: "small", textContent: "Watch the edit" });
    watch.onclick = async () => {
      watch.disabled = true;
      const v = el("video", { controls: true, playsInline: true, width: 120, "aria-label": `Edited video for ${p.title}` });
      // straight from the address (Safari/WebKit will not play a video from a blob: link); a blob only when the admin key must ride along
      const url = getKey() ? await blobUrl(`/api/media/${p.id}/video?v=${bust}`) : at(`/api/media/${p.id}/video?v=${bust}`);
      if (url) { v.src = url; cover.replaceWith(v); watch.remove(); v.play().catch(() => {}); } else watch.disabled = false;
    };
    left.append(watch);
  }
  const body = el("div", {}, el("h3", {}, p.title, el("span", { className: "status kindtag", textContent: "video" }), statusChip(p)));
  const msg = el("p", { className: "msg", role: "status" });
  const summary = editSummary(p);
  if (summary) body.append(el("div", { className: "when", textContent: summary }));
  const notes = ((p.edit || {}).issues || []).filter((i) => !i.blocking);
  if (notes.length) body.append(el("div", { className: "when", textContent: `Proof notes: ${notes.map((i) => i.message).join(" ")}` }));
  if (p.error && ["blocked", "failed"].includes(p.status)) body.append(el("div", { className: "issues", textContent: p.error }));
  const due = (d) => d.status === "inbox" && /TikTok Studio/.test(d.ref || "") && d.scheduled_at && new Date(d.scheduled_at) <= new Date();
  const booked = (d) => d.status === "inbox" && /booked on YouTube/.test(d.ref || "");
  const buffered = (d) => d.status === "inbox" && /handed to Buffer/.test(d.ref || "");
  (p.deliveries || []).forEach((d) => body.append(booked(d) ? el("div", { className: "deliv scheduled" },
    el("b", { textContent: PLAT[d.platform] }), ` uploaded, YouTube publishes it ${when.format(new Date(d.scheduled_at))}${d.error ? ": " + d.error : ""}`,
    " · ", el("a", { href: `https://studio.youtube.com/video/${(d.ref || "").split(" ")[0].split(":")[1]}/edit`, target: "_blank", rel: "noopener", textContent: "open YouTube Studio" }))
    : buffered(d) ? el("div", { className: "deliv scheduled" }, el("b", { textContent: PLAT[d.platform] }),
      ` handed to Buffer, which is publishing it${d.error ? ": " + d.error : ""}`)
    : el("div", { className: `deliv ${d.status}` },
    el("b", { textContent: PLAT[d.platform] }),
    ` ${d.status === "inbox" ? /held until/.test(d.ref || "") ? "held until you say upload" : (/TikTok Studio/.test(d.ref || "") ? (due(d) ? "is waiting for you to post it in TikTok Studio, due since" : "to schedule in TikTok Studio") : "waiting in your TikTok inbox") : d.status === "cancelled" ? "not posted" : d.status}${d.status === "cancelled" ? "" : d.posted_at ?" " + when.format(new Date(d.posted_at)) : d.scheduled_at && !/held until/.test(d.ref || "") ? (due(d) ? " " : " for ") + when.format(new Date(d.scheduled_at)) : ""}${d.error ? ": " + d.error : ""}`,
    ...(d.status === "posted" && /^https:\/\//.test(d.ref || "") ? [" · ", el("a", { href: d.ref, target: "_blank", rel: "noopener", textContent: "Open" })]
      : d.status === "posted" && d.ref === "posted by hand" ? [" (by hand)"]
      : d.status === "inbox" && /TikTok Studio/.test(d.ref || "") ? [": ", el("a", { href: "https://www.tiktok.com/tiktokstudio/upload", target: "_blank", rel: "noopener", textContent: "open TikTok Studio" }),
          due(d) ? ", post it now (Everyone), then press \"I posted it myself\"" : ", schedule it for this time (Everyone), then press \"I posted it myself\""]
      : d.status === "inbox" && !/held until/.test(d.ref || "") ? [": open the TikTok app, tap the Agent HQ notification and Post it, then press \"I posted it myself\""] : []))));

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
    body.append(publishAtRow(p, msg), el("div", { className: "row" }, approve, save, reject));

    const note = el("input", { type: "text", maxLength: 300, placeholder: "Ask for different text, e.g. mention oat milk", "aria-label": "What should change in the text" });
    const ask = el("button", { textContent: "Ask Scout" });
    ask.onclick = () => act(ask, `/api/posts/${p.id}/revise`, { note: note.value }, msg);
    body.append(el("div", { className: "row" }, note, ask));

    const s = (p.edit || {}).settings || {};
    const ts = el("input", { type: "number", min: 0, step: 0.5, value: s.trim_start || 0, className: "num", "aria-label": "Seconds to cut from the start" });
    const te = el("input", { type: "number", min: 0, step: 0.5, value: s.trim_end || 0, className: "num", "aria-label": "Seconds to cut from the end" });
    const jc = el("input", { type: "checkbox", checked: s.jump_cuts !== false });
    const hook = el("input", { type: "text", maxLength: 60, value: s.hook || "", placeholder: "Hook line", "aria-label": "Hook line" });
    const labels = el("textarea", { rows: 4, maxLength: 1000, value: (s.labels || []).join(String.fromCharCode(10)), placeholder: "On-screen text, one line per part",
      "aria-label": "On-screen text, one line per part of the video" });
    const vo = el("textarea", { rows: 4, maxLength: 3000, value: (s.voiceover || []).join(String.fromCharCode(10)),
      placeholder: "Voiceover, one line per part", "aria-label": "Voiceover, one line per part (an empty line means no voice)" });
    const pick = (name, value, opts) => el("select", { "aria-label": name }, ...opts.map(([v, t]) => el("option", { value: v, textContent: t, selected: v === value })));
    const lookSel = pick("Look", s.look || "none", [["none", "Natural"], ["bright", "Bright"], ["warm", "Warm"]]);
    const musicSel = pick("Music", s.music || "none", [["none", "Own sound"], ...(model.music || []).map((t) => [t.key, t.own ? `${t.label} (yours)` : t.label])]);
    const recut = el("button", { textContent: "Ask Splice for a new cut" });
    recut.onclick = () => act(recut, `/api/posts/${p.id}/recut`, { settings: { trim_start: ts.value, trim_end: te.value, jump_cuts: jc.checked, hook: hook.value,
      labels: labels.value, voiceover: vo.value, look: lookSel.value, music: musicSel.value } }, msg);
    body.append(el("details", { className: "recut" }, el("summary", { textContent: "Change the cut or the thumbnail" }),
      el("div", { className: "row" }, el("label", { className: "inline" }, "Cut from start (s) ", ts), el("label", { className: "inline" }, "from end (s) ", te),
        el("label", { className: "inline" }, jc, " jump cuts")),
      el("label", {}, "On-screen text ", el("span", { className: "opt", textContent: "one line per part" }), labels),
      el("label", {}, "Voiceover ", el("span", { className: "opt", textContent: "one line per part, read by Echo" }), vo),
      el("div", { className: "row" }, el("label", { className: "inline" }, "Look ", lookSel), el("label", { className: "inline" }, "Music ", musicSel)),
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
  if (window.videoExtras) window.videoExtras(p, body, msg);
  body.append(msg);
  return el("article", { className: "card video" }, left, body);
}

const card = (p, full) => (p.kind === "video" ? videoCard(p, full) : photoCard(p, full));

let lastShown = "";
let showRejected = false;
function renderPosts(posts) {
  const needs = posts.filter((p) => NEEDS.includes(p.status));
  const rejected = posts.filter((p) => p.status === "rejected");
  const done = posts.filter((p) => p.status === "posted");
  const rest = posts.filter((p) => !NEEDS.includes(p.status) && !["posted", "rejected"].includes(p.status));
  $("needcount").textContent = needs.length;
  $("navcount").textContent = needs.length;
  $("restcount").textContent = rest.length;
  $("donecount").textContent = done.length;
  const sig = JSON.stringify([showRejected, ...posts.map((p) => [p.id, p.status, p.caption, p.issues, p.scheduled_at, p.posted_at, p.error, p.notes, p.seo, p.edit, p.thumb, p.deliveries, p.revisions])]);
  if (sig === lastShown) return;
  const active = document.activeElement;
  if (active && ["needs", "rest", "donelist"].some((id) => $(id).contains(active)) && ["TEXTAREA", "INPUT"].includes(active.tagName)) return; // do not wipe what you are typing
  if (document.querySelector("#needs details[open]") && active && $("needs").contains(active)) return;
  lastShown = sig;
  const nodes = (list, full, empty) => (list.length ? list.map((p) => card(p, full)) : [el("p", { className: "empty", textContent: empty })]);
  $("needs").replaceChildren(...nodes(needs, true, "Nothing is waiting for you."));
  $("rest").replaceChildren(...nodes(rest, false, "Nothing scheduled yet."));
  $("donelist").replaceChildren(...nodes(done, false, "Nothing finished yet."));
  if (rejected.length) {
    const t = el("button", { type: "button", className: "small linkbtn",
      textContent: showRejected ? "Hide rejected posts" : `Show rejected posts (${rejected.length})` });
    t.onclick = () => { showRejected = !showRejected; lastShown = ""; renderPosts(model.posts); };
    $("donelist").append(el("div", { className: "row" }, t), ...(showRejected ? rejected.map((p) => card(p, false)) : []));
  }
}

async function refresh(force) {
  try {
    model = await api("/api/state");
    if (useZone(model.brand.time_zone)) { lastShown = ""; teamSig = ""; }
    if (force) lastShown = "";
    renderTop(model); renderFeed(model.events); renderSetup(model); renderPlatforms(model); renderChief(model.chief, model.lookout); renderPosts(model.posts); syncOffice(model); renderTeam(model.team);
    renderMusic(model.music); renderPilot(model.autopilot, model.brand); renderHome(model); renderMe(model.me);
    if (document.body.dataset.view === "learning" && model.learning && model.learning.decisions !== learnSeen) loadLearning();
  } catch (e) { /* the next poll will try again; a missing key opens the key box */ }
}

// ---- new post form ---------------------------------------------------------------------------------------------------
function kind() { return document.querySelector("input[name=kind]:checked").value; }
function showKind() {
  const k = kind(), file = $("image");
  $("videoopts").hidden = k === "photo";
  $("clipopts").hidden = k !== "video";
  $("montageopts").hidden = k !== "montage";
  $("translate").hidden = k !== "montage";
  file.multiple = k === "montage";
  file.accept = k === "video" ? "video/mp4,video/quicktime,video/webm" : "image/jpeg,image/png,image/webp";
  $("filelabel").querySelector(".dz-title").textContent = { photo: "Photo", video: "Video (MP4, MOV or WebM, up to 200 MB)", montage: "Photos (2 to 30, in order)" }[k];
  file.value = ""; showChosen();
}
function showChosen() {
  const files = [...$("image").files], hint = $("filelabel").querySelector(".dz-hint");
  $("filelabel").classList.toggle("has-file", files.length > 0);
  hint.textContent = files.length === 0 ? "Drop a file here, or click to choose" : files.length === 1 ? files[0].name : `${files.length} files chosen`;
}
$("image").addEventListener("change", showChosen);
for (const ev of ["dragenter", "dragover"]) $("filelabel").addEventListener(ev, () => $("filelabel").classList.add("over"));
for (const ev of ["dragleave", "drop"]) $("filelabel").addEventListener(ev, () => $("filelabel").classList.remove("over"));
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
    fd.append("texts", $("slidetexts").value);
    fd.append("sound", document.querySelector("input[name=sound]:checked").value);
    fd.append("captions", document.querySelector("input[name=captions]:checked").value);
    if ($("narration").value.trim()) {
      fd.append("narration", $("narration").value);
      if (pickedVoice()) fd.append("voice", pickedVoice());
      fd.append("tone", pickedTone());
    }
    if (window.extraFields) window.extraFields(fd);
    msg.className = "msg"; msg.textContent = "Sending the photos to Montage…";
  } else if (kind() === "video") {
    path = "/api/videos";
    fd.append("video", file);
    document.querySelectorAll("input[name=platforms]:checked").forEach((c) => fd.append("platforms", c.value));
    fd.append("hook", $("hook").value); fd.append("jump_cuts", $("jumpcuts").checked ? "1" : "0");
    fd.append("highlights", $("highlights").checked ? "1" : "0");
    fd.append("look", document.querySelector("input[name=vlook]:checked").value);
    if ($("vvoiceover").value.trim()) {
      fd.append("voiceover", $("vvoiceover").value);
      if (pickedVoice()) fd.append("voice", pickedVoice());
      fd.append("tone", pickedTone());
    }
    fd.append("music", document.querySelector("input[name=vmusic]:checked").value);
    if ($("labels").value.trim()) fd.append("labels", $("labels").value);
    msg.className = "msg"; msg.textContent = "Uploading to Splice…";
  } else {
    fd.append("image", file);
    msg.className = "msg"; msg.textContent = "Sending to Reel…";
  }
  try {
    await api(path, "POST", fd);
    msg.textContent = "Received. Watch the agents work.";
    $("new").reset(); showKind(); showChosen(); renderVoices();
    refresh(true);
  } catch (e) { msg.textContent = e.message; msg.className = "msg err"; }
});

$("checknow").addEventListener("click", async (ev) => {
  const b = ev.currentTarget; b.disabled = true;
  try { const r = await api("/api/chief/check", "POST"); model.chief = r.chief; model.lookout = r.lookout; renderChief(r.chief, r.lookout); }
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
  history.replaceState(null, "", BASE + "/");
})();

refresh(true);
setInterval(() => refresh(false), 2000);


// ---- voice picker: language, tone, a voice you can hear first, and translating your text --------------------------------
const mk = (tag, cls = "", text = "") => { const n = document.createElement(tag); if (cls) n.className = cls; if (text) n.textContent = text; return n; };
const voiceState = { data: null, urls: new Map(), playing: null, undo: null };
const player = new Audio();
const pickedVoice = () => (document.querySelector("input[name=voice]:checked") || {}).value || "";
const pickedTone = () => (document.querySelector("input[name=tone]:checked") || {}).value || "normal";
const keyHeaders = () => (getKey() ? { "X-Admin-Key": getKey() } : {});
function voiceMsg(text, isErr) { const m = $("vmsg"); m.textContent = text; m.className = "msg" + (isErr ? " err" : ""); }

function renderVoices() {
  const d = voiceState.data;
  if (!d) return;
  const lang = d.languages.find((l) => l.code === $("vlang").value) || d.languages[0];
  const grid = $("vgrid");
  grid.replaceChildren(...lang.voices.map((v) => {
    const card = mk("div", "vcard");
    const lab = mk("label");
    const input = mk("input"); input.type = "radio"; input.name = "voice"; input.value = v.id; input.checked = v.id === lang.default;
    const name = mk("b", "", v.name);
    if (v.id === lang.default) name.append(mk("span", "star", " ★"));
    lab.append(input, name, mk("small", v.gender, v.gender ? (v.gender === "male" ? "Male" : "Female") + (v.id === lang.default ? " · suggested" : "") : "Gemini voice"));
    const play = mk("button", "play", "▶"); play.type = "button"; play.dataset.voice = v.id;
    play.setAttribute("aria-label", `Hear ${v.name}`); play.title = `Hear ${v.name}`;
    play.addEventListener("click", () => playSample(play));
    card.append(lab, play);
    return card;
  }));
  $("translate").hidden = lang.code === "auto";
}

function stopSample() {
  player.pause();
  if (voiceState.playing) { voiceState.playing.textContent = "▶"; voiceState.playing.classList.remove("playing", "loading"); }
  voiceState.playing = null;
}
player.addEventListener("ended", stopSample);

async function playSample(btn) {
  const same = voiceState.playing === btn;
  stopSample();
  if (same) return;                                     // pressing a playing voice again stops it
  const key = `${btn.dataset.voice}|${pickedTone()}`;
  voiceState.playing = btn; btn.classList.add("loading"); btn.textContent = "…"; voiceMsg("");
  try {
    if (!voiceState.urls.has(key)) {
      const r = await fetch(at(`/api/voices/${encodeURIComponent(btn.dataset.voice)}/sample?tone=${encodeURIComponent(pickedTone())}`), { headers: keyHeaders() });
      if (!r.ok) throw new Error((await r.json().catch(() => ({}))).error || "The preview could not be made.");
      voiceState.urls.set(key, URL.createObjectURL(await r.blob()));
    }
    if (voiceState.playing !== btn) return;             // another voice was pressed while this one loaded
    player.src = voiceState.urls.get(key);
    await player.play();
    btn.classList.remove("loading"); btn.classList.add("playing"); btn.textContent = "■";
  } catch (e) {
    if (voiceState.playing === btn) stopSample();
    voiceMsg(e.message, true);
  }
}

async function loadVoices() {
  try {
    const d = await api("/api/voices");
    voiceState.data = d;
    if (!d.available) {
      $("vlang").disabled = true; $("translate").hidden = true;
      voiceMsg("No voice is set up yet: add the free Kokoro voice files to data/models/kokoro.", true);
      return;
    }
    $("vlang").replaceChildren(...d.languages.map((l) => { const o = mk("option", "", l.label); o.value = l.code; return o; }));
    const tones = $("vtones");
    tones.querySelectorAll("label").forEach((n) => n.remove());
    d.tones.forEach((t) => {
      const lab = mk("label"), input = mk("input");
      input.type = "radio"; input.name = "tone"; input.value = t.key; input.checked = t.key === "normal";
      lab.append(input, mk("span", "", t.label)); lab.title = `Reads at ${t.speed}× speed`;
      tones.append(lab);
    });
    renderVoices();
  } catch (e) { voiceMsg(e.message, true); }
}
$("vlang").addEventListener("change", () => { stopSample(); voiceMsg(""); renderVoices(); });
$("vtones").addEventListener("change", stopSample);

$("translate").addEventListener("click", async (ev) => {
  const b = ev.currentTarget, sel = $("vlang");
  const narration = $("narration").value, texts = $("slidetexts").value;
  if (!narration.trim() && !texts.trim()) { voiceMsg("Write the voiceover or the on-screen text first, then translate it.", true); return; }
  const language = sel.options[sel.selectedIndex].textContent;
  b.disabled = true; voiceMsg(`Translating into ${language}…`);
  try {
    const out = await api("/api/translate", "POST", { language: sel.value, narration: narration.split("\n"), texts: texts.split("\n") });
    voiceState.undo = { narration, texts };
    $("narration").value = out.narration.join("\n"); $("slidetexts").value = out.texts.join("\n");
    const m = $("vmsg"); m.className = "msg ok"; m.textContent = `Translated into ${language}. Check it, then send.`;
    const undo = mk("button", "small undo", "Undo"); undo.type = "button";
    undo.addEventListener("click", () => {
      if (!voiceState.undo) return;
      $("narration").value = voiceState.undo.narration; $("slidetexts").value = voiceState.undo.texts;
      voiceState.undo = null; voiceMsg("Back to your original text.");
    });
    m.append(undo);
  } catch (e) { voiceMsg(e.message, true); }
  finally { b.disabled = false; }
});
loadVoices();

// ---- the team room: the agents' meeting and the ideas it ends with ------------------------------------------------------------
const TURN_ORDER = ["chief", "scout", "montage", "echo", "frame", "clock", "judge"];
const AGENT_NAME = { owner: "You", chief: "Chief", scout: "Scout", montage: "Montage", echo: "Echo", frame: "Frame", clock: "Clock", judge: "Judge",
  reel: "Reel", splice: "Splice", proof: "Proof", quill: "Quill", postie: "Postie", toon: "Toon", lookout: "Lookout" };
const FORMAT_LABEL = { photos_to_video: "Photos to video", video: "Video", photo: "Photo" };
let teamSig = "";

function agentDot(key) {
  const d = el("span", { className: "adot", textContent: (AGENT_NAME[key] || key)[0] });
  d.style.setProperty("--agentc", FLOW.colors[key] || "#6b7896");
  d.setAttribute("aria-hidden", "true");
  return d;
}

function talkLines(m) {
  return m.talk.map((t) => {
    const li = el("li", { className: `say ${t.kind}` }, agentDot(t.agent),
      el("div", { className: "bubble" },
        el("p", { className: "who" }, el("b", { textContent: t.name }), el("span", { textContent: ` ${t.role}` }),
          t.to && t.to.length ? el("span", { className: "to", textContent: ` → ${t.to.map((k) => AGENT_NAME[k] || k).join(", ")}` }) : ""),
        el("p", { className: "text", textContent: t.text })));
    li.style.setProperty("--agentc", FLOW.colors[t.agent] || "#6b7896");
    return li;
  });
}

function renderTalk(m) {
  const list = $("talk");
  const nearBottom = list.scrollHeight - list.scrollTop - list.clientHeight < 60;
  if (!m) {
    list.replaceChildren(el("li", { className: "empty", textContent: "No meeting yet. Start one and watch the team talk it through." }));
    $("meetwhen").textContent = "";
    return;
  }
  $("meetwhen").textContent = `${m.topic} · ${m.started_by === "chief" ? "morning meeting" : "you asked"} · ${ago(m.created_at)}`;
  const lines = talkLines(m);
  if (m.status === "running") {
    const i = m.talk.filter((t) => t.kind !== "owner" && t.kind !== "note").length;
    const next = i < TURN_ORDER.length ? AGENT_NAME[TURN_ORDER[i]] : i === TURN_ORDER.length ? "A teammate" : "Chief";
    lines.push(el("li", { className: "say typing" }, el("div", { className: "bubble" },
      el("p", { className: "text", textContent: `${next} is thinking` }, el("span", { className: "dots", "aria-hidden": "true" })))));
  } else if (m.status === "failed") {
    lines.push(el("li", { className: "say failed" }, el("div", { className: "bubble" },
      el("p", { className: "text", textContent: `The meeting stopped: ${m.error}` }))));
  }
  list.replaceChildren(...lines);
  if (nearBottom || m.status === "running") list.scrollTop = list.scrollHeight;
}

function useIdea(idea) {
  const kindValue = idea.format === "photos_to_video" ? "montage" : idea.format;
  const radio = document.querySelector(`input[name=kind][value="${kindValue}"]`);
  if (radio) { radio.checked = true; radio.dispatchEvent(new Event("change", { bubbles: true })); }
  $("title").value = idea.title.slice(0, 120);
  $("brief").value = idea.pitch.slice(0, 600);
  if (kindValue === "montage" && idea.outline && idea.outline.length) $("narration").value = idea.outline.join("\n");
  const msg = $("formmsg");
  msg.className = "msg ok";
  msg.textContent = kindValue === "montage"
    ? "Filled in from the team's idea. Add one picture per line, check the words, then send it to the agents."
    : "Filled in from the team's idea. Add the file, check the words, then send it to the agents.";
  goTo("create");
  $("title").focus({ preventScroll: true });
}

function ideaCard(idea) {
  const msg = el("p", { className: "msg", role: "status" });
  const head = el("div", { className: "idea-head" }, el("h4", { textContent: idea.title }),
    el("span", { className: "status", textContent: FORMAT_LABEL[idea.format] || idea.format }));
  const by = el("p", { className: "by" }, agentDot(idea.from), el("span", { textContent: `Pitched by ${idea.from_name}` }),
    ...(idea.backers.length ? [el("span", { className: "backers", textContent: " · backed by " }),
      ...idea.backers.map((k) => agentDot(k)), el("span", { className: "sr", textContent: idea.backers.map((k) => AGENT_NAME[k]).join(", ") })] : []));
  const parts = [head, by, el("p", { className: "pitch", textContent: idea.pitch })];
  const more = [];
  if (idea.why) more.push(el("p", { className: "why" }, el("b", { textContent: "Why now: " }), idea.why));
  if (idea.first_steps.length) more.push(el("p", { className: "label", textContent: "First steps" }), el("ol", { className: "steps" }, ...idea.first_steps.map((s) => el("li", { textContent: s }))));
  if (idea.outline.length) more.push(el("p", { className: "label", textContent: "Story outline" }), el("ol", { className: "steps" }, ...idea.outline.map((s) => el("li", { textContent: s }))));
  if (more.length) parts.push(el("details", { className: "outline" }, el("summary", { textContent: "Why, first steps" + (idea.outline.length ? " and outline" : "") }), ...more));
  const row = el("div", { className: "row" });
  if (idea.status === "used") {
    row.append(el("span", { className: "chip on", textContent: "You picked this" }));
    const again = el("button", { type: "button", className: "small", textContent: "Fill in the form again" });
    again.onclick = () => useIdea(idea);
    row.append(again);
  } else {
    const use = el("button", { type: "button", className: "small primary", textContent: "Use this idea" });
    use.onclick = async () => {
      use.disabled = true;
      try { await api(`/api/ideas/${idea.id}/use`, "POST"); useIdea(idea); teamSig = ""; refresh(false); }
      catch (e) { msg.textContent = e.message; msg.className = "msg err"; use.disabled = false; }
    };
    const later = el("button", { type: "button", className: "small", textContent: "Not now" });
    later.onclick = () => act(later, `/api/ideas/${idea.id}/dismiss`, null, msg);
    const make = el("button", { type: "button", className: "small", textContent: "Let the team make it" });
    make.title = "Montage writes and draws it, Echo reads it, and it comes to you for approval";
    make.onclick = async () => {
      make.disabled = true;
      try { await api("/api/autopilot/run", "POST", { idea: idea.id }); msg.textContent = "The team is making it: it will wait for your OK under Needs you."; msg.className = "msg ok"; }
      catch (e) { msg.textContent = e.message; msg.className = "msg err"; make.disabled = false; }
    };
    row.append(use, make, later);
  }
  return el("article", { className: `idea ${idea.status}` }, ...parts, row, msg);
}

function renderTeam(t) {
  if (!t) return;
  const sig = JSON.stringify(t);
  if (sig === teamSig) return;
  teamSig = sig;
  const f = document.activeElement;
  const focusKey = f && $("ideas").contains(f) ? [f.closest(".idea")?.dataset.id, f.tagName, f.textContent] : null;
  const engine = $("roomengine");
  engine.textContent = t.engine === "gemini" ? "Thinking with Gemini" : "Rules only (no Gemini key)";
  engine.className = "chip" + (t.engine === "gemini" ? " on" : "");
  const running = t.meeting && t.meeting.status === "running";
  $("meetbtn").disabled = running;
  $("meetbtn").textContent = running ? "Meeting in progress…" : "Start a meeting";
  if (!running && $("meetmsg").textContent.startsWith("The team is meeting")) { $("meetmsg").textContent = ""; $("meetmsg").className = "msg"; }
  if (document.activeElement !== $("meetauto")) $("meetauto").checked = t.auto;
  renderTalk(t.meeting);
  const open = new Set([...$("ideas").querySelectorAll("details[open]")].map((d) => d.closest(".idea")?.dataset.id));
  const cards = t.ideas.map((i) => { const c = ideaCard(i); c.dataset.id = String(i.id); if (open.has(String(i.id))) c.querySelector("details")?.setAttribute("open", ""); return c; });
  const noIdeas = !t.meeting ? "Ideas from the team's meetings show up here."
    : t.meeting.status === "running" ? "The ideas from this meeting show up here when it ends."
    : "This meeting ended without ideas. Older ideas are under Past meetings.";
  $("ideas").replaceChildren(...(cards.length ? cards : [el("p", { className: "empty", textContent: noIdeas })]));
  if (t.history !== histCount) { histCount = t.history; loadHistory(); }
  if (focusKey) {   // put the keyboard focus back where the owner was
    const card = $("ideas").querySelector(`.idea[data-id="${focusKey[0]}"]`);
    const same = card && [...card.querySelectorAll("button, summary")].find((n) => n.tagName === focusKey[1] && n.textContent === focusKey[2]);
    (same || card?.querySelector("button") || $("ideas-h")).focus?.();
  }
}

$("meetform").addEventListener("submit", async (ev) => {
  ev.preventDefault();
  const btn = $("meetbtn"), msg = $("meetmsg");
  btn.disabled = true; msg.textContent = ""; msg.className = "msg";
  try {
    await api("/api/team/meetings", "POST", { topic: $("meettopic").value.trim(), pitch: $("meetpitch").value.trim() });
    msg.textContent = "The team is meeting. Their conversation appears below as they talk."; msg.className = "msg ok";
    $("meetpitch").value = ""; $("meettopic").value = "";
    teamSig = ""; refresh(false);
  } catch (e) { msg.textContent = e.message; msg.className = "msg err"; btn.disabled = false; }
});

$("meetauto").addEventListener("change", async (ev) => {
  const msg = $("meetmsg");
  try {
    await api("/api/team/auto", "POST", { on: ev.target.checked });
    msg.textContent = ev.target.checked ? "Chief will call a meeting every morning after 8:00 AM." : "Morning meetings are off.";
    msg.className = "msg ok";
  } catch (e) { msg.textContent = e.message; msg.className = "msg err"; ev.target.checked = !ev.target.checked; }
});

// ---- the music shelf: pick a track (with a preview), add your own --------------------------------------------------------
let musicSig = "";
const musicUrls = new Map();
let musicPlaying = null;
function stopMusic() {
  player.pause();
  if (musicPlaying) { musicPlaying.textContent = "▶"; musicPlaying.classList.remove("playing", "loading"); }
  musicPlaying = null;
}
player.addEventListener("ended", () => { if (musicPlaying) stopMusic(); });
async function playMusic(btn) {
  const same = musicPlaying === btn;
  stopSample(); stopMusic();
  if (same) return;
  const key = btn.dataset.track;
  musicPlaying = btn; btn.classList.add("loading"); btn.textContent = "…";
  try {
    if (!musicUrls.has(key)) {
      const r = await fetch(at(`/api/music/${encodeURIComponent(key)}/sample`), { headers: keyHeaders() });
      if (!r.ok) throw new Error("The preview could not be made.");
      musicUrls.set(key, URL.createObjectURL(await r.blob()));
    }
    if (musicPlaying !== btn) return;
    player.src = musicUrls.get(key);
    await player.play();
    btn.classList.remove("loading"); btn.classList.add("playing"); btn.textContent = "■";
  } catch (e) { if (musicPlaying === btn) stopMusic(); $("musicmsg").textContent = e.message; $("musicmsg").className = "msg err"; }
}
const MOOD_LABEL = { upbeat: "Upbeat", chill: "Chill", inspiring: "Inspiring", epic: "Epic", hype: "Hype", dark: "Dark", calm: "Calm", funny: "Funny" };
function playBtn(key, label) {
  const b = el("button", { type: "button", className: "play", textContent: "▶", title: `Hear ${label}` });
  b.dataset.track = key; b.setAttribute("aria-label", `Hear ${label}`);
  b.onclick = () => playMusic(b);
  return b;
}
function renderMusicGrid(grid, tracks) {
  const name = grid.dataset.name, current = (document.querySelector(`input[name=${name}]:checked`) || {}).value || grid.dataset.default;
  const option = (value, label, small, track) => {
    const input = el("input", { type: "radio", name, value, checked: value === current });
    return el("div", { className: "mcard" + (track && track.own ? " own" : "") }, el("label", {}, input, el("b", { textContent: label }), el("small", { textContent: small })),
      ...(track ? [playBtn(value, label)] : []));
  };
  const opts = [option("auto", "Auto", "Fits the story's mood"), option("none", grid.dataset.none, name === "vmusic" ? "Just the clip" : "Voice only"),
    ...tracks.map((t) => option(t.key, t.label, (MOOD_LABEL[t.mood] || t.mood) + (t.own ? " · yours" : ""), t))];
  grid.replaceChildren(...opts);
  if (!grid.querySelector("input:checked")) grid.querySelector(`input[value="${grid.dataset.default}"]`).checked = true;
}
function renderMusic(tracks) {
  if (!tracks) return;
  const sig = JSON.stringify(tracks);
  if (sig === musicSig) return;
  musicSig = sig;
  renderMusicGrid($("vmusicgrid"), tracks); renderMusicGrid($("soundgrid"), tracks);
  const own = tracks.filter((t) => t.own);
  $("musiclist").replaceChildren(...tracks.map((t) => {
    const li = el("li", { className: t.own ? "own" : "" }, playBtn(t.key, t.label),
      el("span", { className: "mname", textContent: t.label }), el("span", { className: "mmood", textContent: MOOD_LABEL[t.mood] || t.mood }),
      el("span", { className: "mwho", textContent: t.own ? `yours${t.seconds ? ` · ${Math.round(t.seconds)} s` : ""}` : "built in" }));
    if (t.own) {
      const rm = el("button", { type: "button", className: "small linkbtn", textContent: "Remove" });
      rm.onclick = async () => {
        rm.disabled = true;
        try { await api(`/api/music/${encodeURIComponent(t.key.slice(4))}/remove`, "POST"); musicSig = ""; refresh(false); }
        catch (e) { $("musicmsg").textContent = e.message; $("musicmsg").className = "msg err"; rm.disabled = false; }
      };
      li.append(rm);
    }
    return li;
  }));
  if (!own.length) $("musiclist").append(el("li", { className: "empty", textContent: "No tracks of your own yet." }));
}
(function setupMusicForm() {
  const moods = Object.keys(MOOD_LABEL);
  $("musicmood").replaceChildren(...moods.map((m) => el("option", { value: m, textContent: MOOD_LABEL[m] })));
  $("musicform").addEventListener("submit", async (ev) => {
    ev.preventDefault();
    const file = $("musicfile").files[0], msg = $("musicmsg");
    if (!file) return;
    const fd = new FormData();
    fd.append("music", file); fd.append("name", $("musicname").value || file.name.replace(/\.[^.]+$/, "")); fd.append("mood", $("musicmood").value);
    $("musicadd").disabled = true; msg.textContent = "Adding the track…"; msg.className = "msg";
    try {
      const r = await api("/api/music", "POST", fd);
      msg.textContent = `Added "${r.track.name}" (${MOOD_LABEL[r.track.mood]}). The agents will use it for ${MOOD_LABEL[r.track.mood].toLowerCase()} videos.`; msg.className = "msg ok";
      $("musicform").reset(); musicSig = ""; refresh(false);
    } catch (e) { msg.textContent = e.message; msg.className = "msg err"; }
    $("musicadd").disabled = false;
  });
})();

// ---- autopilot -------------------------------------------------------------------------------------------------------------
let pilotSig = "";
(function setupPilot() {
  const hours = [...Array(24).keys()];
  $("pilot-hour").replaceChildren(...hours.map((h) => el("option", { value: h, textContent: `${(h % 12) || 12}:00 ${h < 12 ? "AM" : "PM"}` })));
  const msg = $("pilotmsg");
  const save = async (extra) => {
    try {
      const r = await api("/api/autopilot", "POST", { on: $("pilot-on").checked, per_day: $("pilot-per").value, hour: $("pilot-hour").value,
        captions: $("pilot-cap").value, style: $("pilot-style").value, max_waiting: $("pilot-wait").value, ...(extra || {}) });
      msg.textContent = r.on ? `Autopilot is on: up to ${r.per_day} video${r.per_day > 1 ? "s" : ""} a day from ${$("pilot-hour").selectedOptions[0].textContent}. Each one waits for your OK.`
        : "Autopilot is off: the team only makes what you send."; msg.className = "msg ok";
      pilotSig = ""; refresh(false);
    } catch (e) { msg.textContent = e.message; msg.className = "msg err"; }
  };
  $("pilot-on").addEventListener("change", () => save());
  $("animform").addEventListener("submit", async (ev) => {
    ev.preventDefault();
    const btn = $("anim-go"), topic = $("anim-topic").value.trim();
    if (!topic) { msg.textContent = "Write what the cartoon should be about."; msg.className = "msg err"; return; }
    btn.disabled = true;
    try {
      const r = await api("/api/animate", "POST", { topic, style: $("anim-style").value });
      msg.textContent = r.request === "queued" ? `In line (number ${r.place}): Toon starts it as soon as the video before it is made. Ask for as many as you like.`
        : "Toon is planning and animating it now. It will wait for your OK under Needs you (and on WhatsApp)."; msg.className = "msg ok";
      $("anim-topic").value = "";
    } catch (e) { msg.textContent = e.message; msg.className = "msg err"; }
    btn.disabled = false; pilotSig = ""; refresh(false);
  });
  $("pilot-save").addEventListener("click", () => save());
  $("pilot-now").addEventListener("click", async () => {
    const btn = $("pilot-now"); btn.disabled = true;
    try { const r = await api("/api/autopilot/run", "POST", {}); msg.textContent = r.request === "queued" ? `In line (number ${r.place}): it starts as soon as the video before it is made.` : "The team is making a video from the next idea. It will wait for your OK under Needs you."; msg.className = "msg ok"; }
    catch (e) { msg.textContent = e.message; msg.className = "msg err"; }
    btn.disabled = false; pilotSig = ""; refresh(false);
  });
  $("notify-on").addEventListener("change", async (ev) => {
    try {
      await api("/api/settings/notify", "POST", { on: ev.target.checked });
      msg.textContent = ev.target.checked ? "You will get a Windows notification when a video waits for your OK." : "Notifications are off."; msg.className = "msg ok";
    } catch (e) { msg.textContent = e.message; msg.className = "msg err"; ev.target.checked = !ev.target.checked; }
  });
})();
function renderPilot(p, b) {
  if (!p) return;
  const sig = JSON.stringify([p, b && b.notify]);
  if (sig === pilotSig) return;
  pilotSig = sig;
  const editing = [$("pilot-per"), $("pilot-hour"), $("pilot-cap"), $("pilot-style"), $("pilot-wait")].includes(document.activeElement);
  $("pilot-on").checked = p.on;
  if (!editing) { $("pilot-per").value = p.per_day; $("pilot-hour").value = String(p.hour); $("pilot-cap").value = p.captions; $("pilot-style").value = p.style || "animated"; $("pilot-wait").value = p.max_waiting; $("pilot-per").max = p.max_per_day || 20; }
  if (document.activeElement !== $("notify-on")) $("notify-on").checked = !!(b && b.notify);
  const chip = $("pilotchip");
  chip.textContent = p.busy ? "Making a video…" : p.on ? `On · ${p.made_today}/${p.per_day} today` : "Off";
  chip.className = "chip" + (p.busy || p.on ? " on" : "");
  const last = p.last && p.last.title ? ` Last: "${p.last.title}".` : "";
  $("pilot-sub").textContent = (p.on ? `Waiting for you: ${p.waiting}` + (p.max_waiting ? ` (it pauses at ${p.max_waiting}).` : " (it never pauses).") : "Off: the team only makes what you send.")
    + (p.in_line ? ` In line: ${p.in_line}.` : "")
    + last + (p.writer === "rules" ? " No Gemini key: it can only make ideas that have an outline." : "");
  $("pilot-now").disabled = false;
  $("anim-go").disabled = false;   // never blocked: a new request waits in line
}

// ---- past meetings: every earlier meeting's chat and ideas, so nothing is missed ------------------------------------------
let histCount = -1;
let histOpen = null;
async function loadHistory() {
  try {
    const { meetings } = await api("/api/team/history");
    const past = meetings.filter((m) => !m.current);
    $("histcount").textContent = past.length;
    $("histlist").replaceChildren(...(past.length ? past.map((m) => {
      const b = el("button", { type: "button", className: "histitem" + (histOpen === m.id ? " on" : "") },
        el("b", { textContent: m.topic }),
        el("small", { textContent: `${new Date(m.created_at).toLocaleString(undefined, { month: "short", day: "numeric", hour: "numeric", minute: "2-digit" })}`
          + ` · ${m.idea_count} idea${m.idea_count === 1 ? "" : "s"}${m.status === "failed" ? " · stopped" : ""}` }));
      b.dataset.id = String(m.id);
      b.onclick = () => openPast(m.id);
      return el("li", {}, b);
    }) : [el("li", { className: "empty", textContent: "No earlier meetings yet." })]));
    if (histOpen && !past.some((m) => m.id === histOpen)) { histOpen = null; $("histview").replaceChildren(el("p", { className: "empty", textContent: "Pick a meeting to read it." })); }
  } catch (e) { /* the next refresh tries again */ }
}
async function openPast(id) {
  histOpen = id;
  document.querySelectorAll("#histlist .histitem").forEach((b) => b.classList.toggle("on", b.dataset.id === String(id)));
  const view = $("histview");
  view.replaceChildren(el("p", { className: "empty", textContent: "Loading…" }));
  try {
    const { meeting: m, ideas } = await api(`/api/team/meetings/${id}`);
    const talk = el("ol", { className: "talk", "aria-label": "What was said" }, ...talkLines(m));
    if (m.status === "failed") talk.append(el("li", { className: "say failed" }, el("div", { className: "bubble" }, el("p", { className: "text", textContent: `The meeting stopped: ${m.error}` }))));
    const cards = ideas.map((i) => { const c = ideaCard(i); c.dataset.id = String(i.id); return c; });
    view.replaceChildren(
      el("h4", { textContent: m.topic }),
      el("p", { className: "when", textContent: `${m.started_by === "chief" ? "Chief called it" : "You asked"} · ${new Date(m.created_at).toLocaleString()}` + (m.pitch ? ` · your idea: ${m.pitch}` : "") }),
      talk,
      el("h4", { textContent: ideas.length ? "Ideas from this meeting" : "No ideas came out of this meeting" }),
      el("div", { className: "ideas" }, ...cards));
  } catch (e) { view.replaceChildren(el("p", { className: "msg err", textContent: e.message })); }
}

// ---- screens: one at a time, picked in the sidebar (the address remembers it, so Back and refresh keep your place) ----------
const SCREENS = {
  home: ["Home", "What needs you, and your team at work."],
  review: ["Review", "Approve, change or reject what the team made. Scheduled and finished videos are listed separately below."],
  create: ["Create", "Send a photo, a video or a set of pictures to the team."],
  team: ["Team room", "The agents talk it through and pitch ideas. Earlier meetings are under Past meetings."],
  autopilot: ["Autopilot", "Let the team make videos by itself. You only approve."],
  learning: ["Learning", "How the team adapts to you: lessons from your own decisions."],
  account: ["Account", "Your sign-in, two-step codes, WhatsApp approvals, and (for the admin) people and brands."],
  schedule: ["Schedule", "When posts go out, your time zone and upload spacing."],
  music: ["Music", "The tracks the agents choose from, and your own."],
  platforms: ["Platforms", "Connect TikTok, YouTube and Facebook."],
  activity: ["Activity", "The manager's report and everything the team did."],
};
function goTo(view, push = true) {
  if (!SCREENS[view]) view = "home";
  document.querySelectorAll("[data-views]").forEach((s) => { s.hidden = !s.dataset.views.split(" ").includes(view); });
  document.querySelectorAll(".sidenav [data-go]").forEach((b) => {
    const on = b.dataset.go === view;
    b.classList.toggle("on", on);
    if (on) b.setAttribute("aria-current", "page"); else b.removeAttribute("aria-current");
  });
  $("viewtitle").textContent = SCREENS[view][0];
  $("viewhint").textContent = SCREENS[view][1];
  document.body.dataset.view = view;
  if (push && location.hash !== `#${view}`) history.pushState(null, "", `#${view}`);
  window.scrollTo({ top: 0 });
  if (view === "home") window.dispatchEvent(new Event("resize"));   // the 3D office sizes itself to its screen
  if (view === "learning") loadLearning();
  if (view === "account") loadAccount();
}
document.addEventListener("click", (e) => {
  const b = e.target.closest("[data-go]");
  if (b) { e.preventDefault(); goTo(b.dataset.go); }
});
if ("scrollRestoration" in history) history.scrollRestoration = "manual";   // every screen opens at its top
window.addEventListener("popstate", () => goTo(location.hash.slice(1), false));
goTo(location.hash.slice(1) || "home", false);

function renderHome(m) {
  const needs = m.posts.filter((p) => NEEDS.includes(p.status));
  $("t-needs").textContent = needs.length;
  $("t-needs-sub").textContent = needs.length === 1 ? "video to approve" : needs.length ? "posts to approve" : "all clear";
  // a draft sitting in an inbox from earlier is not "coming up": only what is still ahead, or due and about to be sent
  const next = m.posts.filter((p) => p.status === "scheduled").flatMap((p) => (p.deliveries || [])
    .filter((d) => d.scheduled_at && (d.status === "scheduled" ? new Date(d.scheduled_at) > new Date(Date.now() - 3600e3)
      : d.status === "inbox" && !/held until/.test(d.ref || "") && new Date(d.scheduled_at) > new Date()))
    .map((d) => ({ at: new Date(d.scheduled_at), plat: d.platform, title: p.title })))
    .sort((a, b) => a.at - b.at)[0];
  $("t-next").textContent = next ? next.at.toLocaleTimeString([], { hour: "numeric", minute: "2-digit" }) : "None";
  $("t-next-sub").textContent = next ? `${PLAT[next.plat]} · ${next.at.toLocaleDateString([], { weekday: "short" })}` : "nothing scheduled";
  const p = m.autopilot || {};
  $("t-pilot").textContent = p.busy ? "Working" : p.on ? "On" : "Off";
  $("t-pilot-sub").textContent = p.on ? `${p.made_today || 0} of ${p.per_day} made today` : "turn it on to auto-make videos";
  $("t-ideas").textContent = ((m.team || {}).ideas || []).filter((i) => i.status === "new").length;
}

// ---- learning: the lessons the team took from your decisions ---------------------------------------------------------------
var learnSeen = -1;   // var: the first screen may be opened before this line runs
const EVENT_LABEL = { approved: "Approved", rejected: "Rejected", revised: "Asked for changes", edited: "Edited the text", posted: "Posted by hand",
  idea_used: "Picked an idea", idea_dismissed: "Set an idea aside" };
async function loadLearning() {
  try {
    const s = await api("/api/learning");
    learnSeen = s.total;
    $("lessons").replaceChildren(...(s.lessons.length ? s.lessons.map((l) => {
      const forget = el("button", { type: "button", className: "small linkbtn", textContent: "Forget" });
      forget.onclick = async () => { forget.disabled = true; try { await api(`/api/learning/lessons/${l.id}/forget`, "POST"); loadLearning(); } catch (e) { forget.disabled = false; } };
      return el("li", {}, el("span", { textContent: l.text }), el("small", { textContent: l.source === "gemini" ? "by Chief (Gemini)" : "from your decisions" }), forget);
    }) : [el("li", { className: "empty", textContent: s.total ? "Press Learn now to turn your decisions into lessons." : "No lessons yet: approve or reject a few posts and the team starts learning." })]));
    const chip = (i, kind) => el("span", { className: `tchip ${kind}`, textContent: `${i.label} · ${kind === "like" ? i.yes : i.no}/${i.yes + i.no}` });
    $("taste").replaceChildren(
      ...(s.taste.likes.length ? s.taste.likes.map((i) => chip(i, "like")) : []),
      ...(s.taste.dislikes.length ? s.taste.dislikes.map((i) => chip(i, "dislike")) : []),
      ...(!s.taste.likes.length && !s.taste.dislikes.length ? [el("p", { className: "empty", textContent: "It shows after two or more decisions about the same thing." })] : []));
    const res = s.results || [];
    $("results").replaceChildren(...(res.length ? res.map((r) => el("li", {}, el("b", { textContent: `${r.views.toLocaleString()} views` }),
      el("span", { textContent: ` ${r.title || "a video"} · ${r.likes} likes` }),
      r.judged && r.judged !== "usual" ? el("span", { className: `tchip ${r.judged === "hit" ? "like" : "dislike"}`, textContent: r.judged === "hit" ? "hit" : "flop" }) : "")) :
      [el("li", { className: "empty", textContent: "No numbers yet: they come from YouTube once a day, or press Read YouTube results." })]));
    const opened = s.openings || [];
    $("openings").replaceChildren(...(opened.length ? opened.map((o) => el("li", {}, el("b", { textContent: `${o.views.toLocaleString()} views` }),
      el("span", { textContent: ` ${{ question: "Question", shock: "Shock", promise: "Promise" }[o.kind] || o.kind} · ${o.videos} video${o.videos === 1 ? "" : "s"}` }))) :
      [el("li", { className: "empty", textContent: "Pick a suggested opening on Create; the numbers appear once those videos are out." })]));
    $("decisions").replaceChildren(...(s.recent.length ? s.recent.map((d) => el("li", {}, el("b", { textContent: EVENT_LABEL[d.event] || d.event }),
      el("span", { textContent: ` ${d.title}` }), d.note ? el("em", { textContent: ` "${d.note}"` }) : "", el("small", { textContent: ` · ${ago(d.created_at)}` })))
      : [el("li", { className: "empty", textContent: "Nothing yet." })]));
  } catch (e) { $("learnmsg").textContent = e.message; $("learnmsg").className = "msg err"; }
}
$("learn-results").addEventListener("click", async () => {
  const b = $("learn-results"); b.disabled = true;
  try { await api("/api/learning/results", "POST"); $("learnmsg").textContent = "Read the latest numbers from YouTube."; $("learnmsg").className = "msg ok"; await loadLearning(); }
  catch (e) { $("learnmsg").textContent = e.message; $("learnmsg").className = "msg err"; }
  b.disabled = false;
});
$("learn-now").addEventListener("click", async () => {
  const b = $("learn-now"); b.disabled = true;
  try { await api("/api/learning/reflect", "POST"); $("learnmsg").textContent = "Chief looked at your decisions again."; $("learnmsg").className = "msg ok"; await loadLearning(); }
  catch (e) { $("learnmsg").textContent = e.message; $("learnmsg").className = "msg err"; }
  b.disabled = false;
});
if (document.body.dataset.view === "learning") loadLearning();

// ---- account: sign-in, two-step codes, WhatsApp, and (for the admin) people and brands ------------------------------------------
let meSig = "";
function renderMe(me) {
  const sig = JSON.stringify(me || null);
  if (sig === meSig) return;
  meSig = sig;
  $("nav-account").hidden = !me;
  const pick = $("wspick");
  if (!me || !me.workspaces || me.workspaces.length < 2) { pick.hidden = true; return; }
  pick.hidden = false;
  $("wsselect").replaceChildren(...me.workspaces.map((w) => el("option", { value: w.url, textContent: `${w.name} · ${w.role}`, selected: w.slug === me.workspace })));
}
$("wsselect").addEventListener("change", (e) => { location.href = e.target.value; });
const hub = (path, method = "GET", body) => api(path, method, body);
function acctMsg(t, bad) { $("acctmsg").textContent = t; $("acctmsg").className = "msg" + (bad ? " err" : " ok"); }
async function loadAccount() {
  let me;
  try { me = await hub("/api/hub/me"); } catch (e) { return acctMsg(e.message, true); }
  if (!me.user) { location.href = "/login"; return; }
  const u = me.user;
  $("acct-who").textContent = `${u.name || u.email} (${u.email})${u.admin ? " · admin" : ""}`;
  try {                       // what this brand still needs, in order
    const s = await api("/api/onboarding");
    $("setup-count").textContent = `${s.done} of ${s.total} done`;
    $("setup-list").replaceChildren(...s.steps.map((x) => el("li", {}, el("b", { textContent: `${x.done ? "✅" : "⬜"} ${x.title}` }), x.done ? "" : el("div", { className: "hint", textContent: x.hint }))));
  } catch (e) { $("setup-count").textContent = ""; }
  // two-step
  const tfa = $("tfa");
  if (u.totp_on) {
    const code = el("input", { type: "text", placeholder: "Code to turn it off", maxLength: 6, inputMode: "numeric" });
    const off = el("button", { type: "button", className: "small", textContent: "Turn off" });
    off.onclick = async () => { try { await hub("/api/hub/2fa/off", "POST", { code: code.value }); acctMsg("Two-step sign-in is off."); loadAccount(); } catch (e) { acctMsg(e.message, true); } };
    tfa.replaceChildren(el("p", { className: "on", textContent: "✓ On: your sign-in needs a code." }), el("div", { className: "rowform" }, code, off));
  } else {
    const start = el("button", { type: "button", className: "small primary", textContent: "Turn on" });
    start.onclick = async () => {
      try {
        const r = await hub("/api/hub/2fa/start", "POST");
        const qr = el("div", { className: "qr" });
        if (window.QRCode) new QRCode(qr, { text: r.uri, width: 168, height: 168, colorDark: "#050505", colorLight: "#ffffff" });
        const code = el("input", { type: "text", placeholder: "6-digit code", maxLength: 6, inputMode: "numeric" });
        const ok = el("button", { type: "button", className: "small primary", textContent: "Confirm" });
        ok.onclick = async () => { try { await hub("/api/hub/2fa/confirm", "POST", { code: code.value }); acctMsg("Two-step sign-in is on."); loadAccount(); } catch (e) { acctMsg(e.message, true); } };
        tfa.replaceChildren(el("p", { className: "hint", textContent: "Scan this with your authenticator app (or type the key), then enter the code it shows." }),
          qr, el("p", { className: "mono", textContent: r.secret }), el("div", { className: "rowform" }, code, ok));
      } catch (e) { acctMsg(e.message, true); }
    };
    tfa.replaceChildren(el("p", { className: "hint", textContent: "Off." }), start);
  }
  // WhatsApp
  const wa = $("wa"), st = me.whatsapp || {};
  const parts = [];
  if (u.admin) {
    const token = el("input", { type: "password", placeholder: st.has_token ? "Access token (saved)" : "Access token", autocomplete: "off" });
    const phone = el("input", { type: "text", placeholder: st.has_phone_id ? "Phone number ID (saved)" : "Phone number ID", autocomplete: "off" });
    const secret = el("input", { type: "password", placeholder: st.has_secret ? "App secret (saved)" : "App secret", autocomplete: "off" });
    const save = el("button", { type: "button", className: "small", textContent: "Save keys" });
    save.onclick = async () => { try { await hub("/api/hub/whatsapp/keys", "POST", { token: token.value, phone_id: phone.value, secret: secret.value }); acctMsg("WhatsApp keys saved."); loadAccount(); } catch (e) { acctMsg(e.message, true); } };
    parts.push(el("details", { className: "guide", open: !st.ready }, el("summary", { textContent: st.ready ? "WhatsApp keys (saved)" : "Set up WhatsApp (once)" }),
      el("ol", {}, ...["At developers.facebook.com create an app (type Business), add the WhatsApp product.",
        "In WhatsApp > API Setup: add your own number as a recipient (up to 5, free), and copy the Phone number ID.",
        "Make a permanent access token (Business settings > System users, with whatsapp_business_messaging) and copy the App secret from App settings > Basic.",
        "Give this laptop a public address with a free tunnel (for example ngrok with its free static domain) pointing at port 5057.",
        `In WhatsApp > Configuration set the webhook URL to https://<your tunnel address>${st.webhook_path || "/webhooks/whatsapp"}, the verify token below, and subscribe to "messages".`]
        .map((t) => el("li", { textContent: t }))),
      el("p", { className: "mono", textContent: `Verify token: ${st.verify_token || ""}` }), token, phone, secret, save));
  }
  if (st.ready) {
    if (u.whatsapp) {
      const unlink = el("button", { type: "button", className: "small", textContent: "Unlink my WhatsApp" });
      unlink.onclick = async () => { await hub("/api/hub/whatsapp/unlink", "POST"); loadAccount(); };
      parts.push(el("p", { className: "on", textContent: "✓ Your WhatsApp is linked. Write to the business number in your own words: \"what's waiting\", \"make a video about…\", \"approve 14\", \"autopilot off\", \"health\" or \"help\"." }), unlink);
      if (u.admin && st.queue) parts.push(el("p", { className: "hint", textContent: `${st.queue} video request${st.queue === 1 ? "" : "s"} from WhatsApp in line.` }));
      if (u.admin && st.last_error && st.last_error.error)
        parts.push(el("p", { className: "hint", textContent: `Last WhatsApp problem (${String(st.last_error.at || "").slice(0, 16).replace("T", " ")} UTC, ${st.last_error.where}): ${st.last_error.error}` }));
    } else {
      const link = el("button", { type: "button", className: "small primary", textContent: "Link my WhatsApp" });
      link.onclick = async () => {
        try { const r = await hub("/api/hub/whatsapp/link", "POST"); acctMsg(""); link.replaceWith(el("p", { className: "big", textContent: `Send "LINK ${r.code}" to the business WhatsApp number within 15 minutes.` })); }
        catch (e) { acctMsg(e.message, true); }
      };
      parts.push(link);
    }
  } else if (!u.admin) parts.push(el("p", { className: "hint", textContent: "The admin has not set up WhatsApp yet." }));
  wa.replaceChildren(...parts);
  // AI pictures (Cloudflare): the admin only; saved keys are never sent back to the page
  $("cfcard").hidden = !u.admin;
  $("backupcard").hidden = !u.admin;
  if (u.admin) {
    const cf = me.pictures || {};
    const account = el("input", { type: "text", placeholder: cf.has_account ? "Account ID (saved)" : "Account ID", autocomplete: "off" });
    const key = el("input", { type: "password", placeholder: cf.has_token ? "API token (saved)" : "API token", autocomplete: "off" });
    // the answer shows inside this card: the page's own message line is far below it, out of sight
    const say = (t, bad) => { $("cfmsg").textContent = t; $("cfmsg").className = "msg" + (bad ? " err" : " ok"); };
    const act = (label, step, done, body) => {
      const b = el("button", { type: "button", className: "small", textContent: label });
      b.onclick = async () => {
        b.disabled = true;
        say("");
        try { await hub(`/api/hub/pictures/${step}`, "POST", body ? body() : {}); await loadAccount(); say(done); }
        catch (e) { say(`Not saved or not working: ${e.message}`, true); }
        b.disabled = false;
      };
      return b;
    };
    const buttons = [act("Save keys", "keys", "Cloudflare keys saved.", () => ({ account: account.value, token: key.value }))];
    if (cf.ready) buttons.push(act("Test", "test", "It works: Cloudflare made a picture."), act("Remove", "remove", "Cloudflare keys removed."));
    $("cf").replaceChildren(el("details", { className: "guide", open: !cf.ready },
      el("summary", { textContent: cf.ready ? "Cloudflare keys (saved)" : "Set up free pictures (once)" }),
      el("ol", {}, ...["Make a free account at dash.cloudflare.com.",
        "Open Workers AI, choose Use REST API, then Create a Workers AI API Token.",
        "Copy the token and the Account ID shown on that page, paste them here, save and press Test."]
        .map((t) => el("li", { textContent: t }))),
      account, key, el("div", { className: "rowform" }, ...buttons)));
  }
  // admin: people and brands
  $("admin").hidden = !u.admin;
  if (u.admin) loadPeople();
}
async function loadPeople() {
  try {
    const r = await hub("/api/hub/people");
    const roleSel = (user, slug) => {
      const s = el("select", { "aria-label": `Role in ${slug}` }, el("option", { value: "none", textContent: "No access" }),
        ...r.roles.map((x) => el("option", { value: x, textContent: x, selected: user.roles[slug] === x })));
      s.onchange = async () => { try { await hub(`/api/hub/people/${user.id}/role`, "POST", { slug, role: s.value }); acctMsg("Role saved."); } catch (e) { acctMsg(e.message, true); } };
      return el("label", { className: "inline" }, `${slug} `, s);
    };
    $("people").replaceChildren(...r.users.map((u) => {
      const rm = el("button", { type: "button", className: "small linkbtn", textContent: "Remove" });
      rm.onclick = async () => { try { await hub(`/api/hub/people/${u.id}/remove`, "POST"); loadPeople(); } catch (e) { acctMsg(e.message, true); } };
      const reset = el("button", { type: "button", className: "small linkbtn", textContent: "Reset link", title: "A link for choosing a new password (valid one hour)" });
      reset.onclick = async () => { try { const d = await hub(`/api/hub/people/${u.id}/reset-link`, "POST"); showLink(d.url); renderLinks(d.invites); } catch (e) { acctMsg(e.message, true); } };
      return el("tr", {}, el("td", {}, el("b", { textContent: u.name || u.email }), el("small", { textContent: ` ${u.email}${u.admin ? " · admin" : ""}${u.totp_on ? " · 2-step" : ""}${u.whatsapp ? " · WhatsApp" : ""}` })),
        el("td", {}, ...(u.admin ? [el("span", { className: "hint", textContent: "Owner everywhere" })] : r.workspaces.map((w) => roleSel(u, w.slug)))), el("td", {}, reset, " ", u.admin ? "" : rm));
    }));
    $("inv-ws").replaceChildren(...r.workspaces.map((w) => el("option", { value: w.slug, textContent: w.name })));
    renderLinks((await hub("/api/hub/invites")).invites);
    $("wslist").replaceChildren(...r.workspaces.map((w) => el("li", {}, el("b", { textContent: w.name }), " ",
      el("a", { href: w.slug === "main" ? "/" : `/w/${w.slug}/`, textContent: "open" }))));
  } catch (e) { acctMsg(e.message, true); }
}
function showLink(url) { $("linkurl").value = url; $("linkbox").hidden = false; $("linkurl").select(); acctMsg("Link made. Copy it now: it is shown only once."); }
function renderLinks(list) {
  $("pendinglinks").replaceChildren(...list.map((l) => {
    const cancel = el("button", { type: "button", className: "small linkbtn", textContent: "Cancel" });
    cancel.onclick = async () => { try { renderLinks((await hub(`/api/hub/invites/${l.id}/revoke`, "POST")).invites); } catch (e) { acctMsg(e.message, true); } };
    const what = l.kind === "reset" ? `Password reset for ${l.email}` : `Invite${l.email ? " for " + l.email : ""}: ${Object.entries(l.roles).map(([s, r]) => `${s} ${r}`).join(", ")}`;
    return el("li", {}, el("span", { textContent: `${what} · valid until ${new Date(l.expires_at * 1000).toLocaleString()} ` }), cancel);
  }));
}
$("inviteform").addEventListener("submit", async (ev) => {
  ev.preventDefault();
  try {
    const d = await hub("/api/hub/invites", "POST", { roles: { [$("inv-ws").value]: $("inv-role").value }, email: $("inv-email").value, days: Number($("inv-days").value) });
    $("inv-email").value = ""; showLink(d.url); renderLinks(d.invites);
  } catch (e) { acctMsg(e.message, true); }
});
$("linkcopy").addEventListener("click", async () => { try { await navigator.clipboard.writeText($("linkurl").value); acctMsg("Copied."); } catch { $("linkurl").select(); } });
$("acct-out").addEventListener("click", async () => { await hub("/auth/logout", "POST").catch(() => {}); location.href = "/login"; });
$("pwform").addEventListener("submit", async (ev) => {
  ev.preventDefault();
  try { await hub("/api/hub/password", "POST", { old: $("pw-old").value, new: $("pw-new").value }); $("pwform").reset(); acctMsg("Password changed."); }
  catch (e) { acctMsg(e.message, true); }
});
$("personform").addEventListener("submit", async (ev) => {
  ev.preventDefault();
  const slug = (model && model.me && model.me.workspace) || "main";
  try {
    await hub("/api/hub/people", "POST", { email: $("p-email").value, name: $("p-name").value, password: $("p-pass").value, roles: { [slug]: $("p-role").value } });
    $("personform").reset(); acctMsg("Person added. Give them their e-mail and temporary password."); loadPeople();
  } catch (e) { acctMsg(e.message, true); }
});
$("wsform").addEventListener("submit", async (ev) => {
  ev.preventDefault();
  try {
    const r = await hub("/api/hub/workspaces", "POST", { name: $("ws-name").value, handle: $("ws-handle").value, voice: $("ws-voice").value,
      call_to_action: $("ws-cta").value, hashtags: $("ws-tags").value, keywords: $("ws-keys").value });
    $("wsform").reset(); acctMsg(`Brand created. Open it at ${r.url}`); loadPeople(); meSig = ""; refresh(false);
  } catch (e) { acctMsg(e.message, true); }
});
if (document.body.dataset.view === "account") loadAccount();

// ---- the prompt box: write what you want and Agent HQ does it, the same way as on WhatsApp (app/webprompt.py) ----
// Nothing is approved or posted on a sentence alone: it asks "Do this?" with Yes / No first. Only textContent is used for replies.
(async function promptBox() {
  let me;
  try { me = await hub("/api/hub/me"); } catch { return; }
  if (!me || !me.user) return;
  let last = 0, timer = null;
  const box = el("section", { id: "ask-panel", hidden: true, role: "dialog", "aria-label": "Ask Agent HQ" });
  box.style.cssText = "position:fixed;right:16px;bottom:72px;width:min(420px,calc(100vw - 32px));height:min(560px,calc(100vh - 120px));display:grid;grid-template-rows:auto 1fr auto;gap:8px;padding:12px;z-index:50;border-radius:18px;background:rgba(14,14,16,.96);border:1px solid rgba(255,255,255,.18);box-shadow:0 12px 40px rgba(0,0,0,.6)";
  const log = el("div", { id: "ask-log", "aria-live": "polite" });
  log.style.cssText = "overflow:auto;display:grid;gap:8px;align-content:start;padding-right:4px";
  const input = el("input", { type: "text", id: "ask-input", placeholder: "Ask anything: make a video about..., approve 14, what's scheduled?", maxLength: 1000, autocomplete: "off" });
  input.style.cssText = "flex:1;min-width:0";
  const send = el("button", { type: "submit", className: "small primary", textContent: "Send" });
  const form = el("form", {}, input, send);
  form.style.cssText = "display:flex;gap:8px";
  const head = el("div", {}, el("b", { textContent: "Ask Agent HQ" }), el("span", { className: "hint", textContent: " · it asks before anything goes public" }));
  box.append(head, log, form);
  const open = el("button", { type: "button", id: "ask-open", textContent: "✦ Ask", className: "primary", title: "Write what you want in plain words" });
  open.style.cssText = "position:fixed;right:16px;bottom:16px;z-index:50;padding:10px 18px;border-radius:999px";
  document.body.append(box, open);

  const bubble = (m) => {
    const b = el("div", {}, el("div", { textContent: m.text || "" }));
    b.style.cssText = `padding:8px 12px;border-radius:14px;white-space:pre-wrap;max-width:92%;${m.who === "you" ? "justify-self:end;background:rgba(255,255,255,.14)" : "justify-self:start;background:rgba(255,255,255,.06)"}`;
    const tapIt = (id) => call("/api/hub/ask/tap", { id });
    if (m.buttons) {
      const row = el("div", {}); row.style.cssText = "display:flex;gap:6px;flex-wrap:wrap;margin-top:8px";
      for (const x of m.buttons) row.append(el("button", { type: "button", className: "small", textContent: x.title, onclick: () => tapIt(x.id) }));
      b.append(row);
    }
    if (m.rows) {
      const row = el("div", {}); row.style.cssText = "display:grid;gap:4px;margin-top:8px";
      for (const x of m.rows) row.append(el("button", { type: "button", className: "small", textContent: x.description ? `${x.title} · ${x.description}` : x.title, onclick: () => tapIt(x.id) }));
      b.append(row);
    }
    return b;
  };
  const show = (messages) => {
    for (const m of messages || []) { if (m.id > last) { log.append(bubble(m)); last = m.id; } }
    if (messages && messages.length) log.scrollTop = log.scrollHeight;
  };
  async function call(path, body) {
    try { show((await hub(path, "POST", { ...body, after: last })).messages); }
    catch (e) { show([{ id: last + 0.5, who: "bot", text: e.message }]); }
  }
  const poll = async () => { try { show((await hub(`/api/hub/ask?after=${last}`)).messages); } catch { /* signed out: the next action says so */ } };
  open.onclick = () => {
    box.hidden = !box.hidden;
    clearInterval(timer);
    if (!box.hidden) { input.focus(); poll(); timer = setInterval(poll, 3000); }
  };
  form.addEventListener("submit", (ev) => { ev.preventDefault(); const text = input.value.trim(); if (!text) return; input.value = ""; call("/api/hub/ask", { text }); });
})();

// ---- Schedule screen: the best posting hours from the channel's own results (app/timing.py) ----
async function loadTiming() {
  const box = $("timing");
  if (!box) return;
  try { box.textContent = (await api("/api/timing")).text; } catch { box.textContent = ""; }
}
loadTiming();
setInterval(loadTiming, 10 * 60 * 1000);

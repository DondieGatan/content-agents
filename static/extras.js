// The character library, opening lines, "Make part 2", "another language", reply drafts and the backup.
// Loaded after app.js and create.js and uses their helpers (api, el, $, goTo, voiceState, renderVoices, kind).
(() => {
  const HOOK_LABEL = { question: "Question", shock: "Shock", promise: "Promise" };
  const note = (node, text, bad) => { node.textContent = text; node.className = bad ? "msg err" : "msg"; };
  const small = (text, onClick) => el("button", { type: "button", className: "small", textContent: text, onclick: onClick });
  const copy = (button, text) => navigator.clipboard.writeText(text)
    .then(() => { button.textContent = "Copied"; }, () => { button.textContent = "Select and copy"; });
  const fire = (node, ...names) => names.forEach((n) => node.dispatchEvent(new Event(n, { bubbles: true })));

  // ---- the character library ----------------------------------------------------------------------------------------------
  let cast = [];
  const ticked = new Set();
  const lineOf = (c) => `${c.name}: ${c.look}`;
  function setCharacters(text) { const box = $("pchars"); box.value = text; fire(box, "input", "change"); }
  function showCast() {
    $("castlist").replaceChildren(...(cast.length ? cast.map((c) => {
      const tick = el("input", { type: "checkbox", checked: ticked.has(c.id) });
      tick.addEventListener("change", () => {
        const lines = $("pchars").value.split("\n").filter((l) => l.trim() && l !== lineOf(c));
        if (tick.checked) { ticked.add(c.id); lines.push(lineOf(c)); } else ticked.delete(c.id);
        setCharacters(lines.join("\n"));
      });
      const remove = small("✕", async () => {
        if (remove.textContent === "✕") { remove.textContent = "Sure?"; setTimeout(() => { remove.textContent = "✕"; }, 4000); return; }
        try { cast = (await api(`/api/characters/${c.id}/remove`, "POST")).characters; ticked.delete(c.id); showCast(); }
        catch (e) { note($("castmsg"), e.message, true); }
      });
      remove.setAttribute("aria-label", `Remove ${c.name} from the library`);
      return el("span", { className: "castchip", title: c.look }, el("label", {}, tick, ` ${c.name}${c.picture ? " 🖼" : ""}`), remove);
    }) : [el("span", { className: "opt", textContent: "None saved yet." })]));
  }
  async function loadCast() {
    try { cast = (await api("/api/characters")).characters; showCast(); } catch { /* asked again the next time it opens */ }
  }
  // tick the saved characters whose line is in the text, so their pictures guide the drawing again
  async function retick(text) {
    await loadCast();
    const lines = text.split("\n").map((l) => l.trim());
    cast.filter((c) => lines.includes(lineOf(c))).forEach((c) => ticked.add(c.id));
    showCast();
  }
  document.querySelector("details.prompts").addEventListener("toggle", (ev) => { if (ev.target.open) loadCast(); });
  $("castsave").addEventListener("click", async () => {
    const body = new FormData(), picture = $("castpicture").files[0];
    body.append("name", $("castname").value); body.append("look", $("castlook").value);
    if (picture) body.append("picture", picture);
    try {
      const out = await api("/api/characters", "POST", body);
      cast = out.characters;
      $("castname").value = ""; $("castlook").value = ""; $("castpicture").value = "";
      note($("castmsg"), `${out.character.name} is saved. Tick the name to use them.`);
      showCast();
    } catch (e) { note($("castmsg"), e.message, true); }
  });
  // the first ticked character that has a picture guides what Agent HQ draws
  window.castReference = async () => {
    const who = cast.find((c) => ticked.has(c.id) && c.picture);
    if (!who) return null;
    const r = await fetch(at(`/api/characters/${who.id}/picture`), { headers: keyHeaders() });
    return r.ok ? new File([await r.blob()], "character.jpg", { type: "image/jpeg" }) : null;
  };

  // ---- three opening lines ------------------------------------------------------------------------------------------------
  let chosen = null;      // {kind, line}: remembered with the video only if line 1 still says it
  const narration = $("narration");
  function useLine(hook) {
    const lines = narration.value.split("\n"), before = narration.value;
    lines[0] = hook.line;
    narration.value = lines.join("\n");
    chosen = hook;
    fire(narration, "input");
    $("hookmsg").className = "msg";
    $("hookmsg").replaceChildren("Used as line 1. ", small("Undo", () => { narration.value = before; chosen = null; fire(narration, "input"); note($("hookmsg"), ""); }));
  }
  $("hookgo").addEventListener("click", async () => {
    const go = $("hookgo");
    go.disabled = true; note($("hookmsg"), "Writing three openings…"); $("hooklist").replaceChildren();
    try {
      const { hooks } = await api("/api/hooks", "POST", { title: $("title").value, brief: $("brief").value,
        lines: narration.value.split("\n").filter((l) => l.trim()) });
      $("hooklist").replaceChildren(...hooks.map((h) => el("li", {}, el("b", { textContent: HOOK_LABEL[h.kind] || h.kind }),
        el("span", { textContent: h.line }), small("Use as line 1", () => useLine(h)))));
      note($("hookmsg"), "");
    } catch (e) { note($("hookmsg"), e.message, true); }
    go.disabled = false;
  });
  window.extraFields = (form) => {
    form.append("characters", $("pchars").value);
    form.append("style", $("pstyle").value);
    if (chosen && narration.value.split("\n")[0].trim() === chosen.line) form.append("hook_kind", chosen.kind);
  };
  $("new").addEventListener("reset", () => { chosen = null; ticked.clear(); showCast(); $("hooklist").replaceChildren(); note($("hookmsg"), ""); });

  // ---- part 2, and another language -----------------------------------------------------------------------------------------
  const nextTitle = (title) => {
    const m = title.match(/\bpart\s*(\d+)/i);
    return (m ? title.replace(m[0], m[0].replace(m[1], String(Number(m[1]) + 1))) : `${title} (part 2)`).slice(0, 120);
  };
  const pick = (name, value) => {
    const radio = [...document.querySelectorAll(`input[name="${name}"]`)].find((r) => r.value === value);
    if (radio) { radio.checked = true; fire(radio, "change"); }
  };
  const languageOf = (voice) => voice && voiceState.data && voiceState.data.languages.find((l) => l.voices.some((v) => v.id === voice));
  function partTwo(p) {
    const plan = p.edit.montage, form = $("new");
    form.reset();
    pick("kind", "montage");
    $("title").value = nextTitle(p.title);
    $("brief").value = (p.brief || "").slice(0, 600);
    document.querySelectorAll("input[name=platforms]").forEach((c) => { c.checked = (p.platforms || []).includes(c.value); });
    pick("sound", plan.sound);
    pick("captions", plan.captions);
    const voice = (plan.voice || {}).id, language = languageOf(voice);
    if (language) { $("vlang").value = language.code; renderVoices(); pick("voice", voice); }
    pick("tone", (plan.voice || {}).tone || "normal");
    setTimeout(() => {                                   // after the form's own reset has put the remembered values back
      if (plan.characters) { setCharacters(plan.characters); retick(plan.characters); }
      if (plan.style) { $("pstyle").value = plan.style; fire($("pstyle"), "change"); }
      const last = (plan.narration || []).slice(-2).join(" ");
      note($("formmsg"), `Set up like "${p.title}": same voice, music and captions. Write the new lines and add the pictures.${last ? ` It ended: "${last}"` : ""}`);
      $("formmsg").className = "msg ok";
    });
    goTo("create");
  }
  function languageControl(p, msg) {
    const data = voiceState.data, plan = p.edit.montage;
    if (!data || !data.translate || p.edit.freed) return null;
    const now = (languageOf((plan.voice || {}).id) || {}).code;
    const options = data.languages.filter((l) => l.code !== "auto" && l.code !== now);
    if (!options.length) return null;
    const select = el("select", { "aria-label": `Language for ${p.title}` }, ...options.map((l) => el("option", { value: l.code, textContent: l.label })));
    const go = small("Make it in this language", async () => {
      go.disabled = true; note(msg, "Translating and sending it to the team…");
      try { await api(`/api/posts/${p.id}/translate`, "POST", { language: select.value }); note(msg, "The new version is being made. It will wait for your OK."); refresh(true); }
      catch (e) { note(msg, e.message, true); go.disabled = false; }
    });
    return el("span", { className: "langpick" }, select, go);
  }
  window.videoExtras = (p, body, msg) => {
    const plan = (p.edit || {}).montage;
    if (!plan || plan.animated || ["new", "editing", "checking_edit", "thumbnail", "drafting", "reviewing"].includes(p.status)) return;
    const row = el("div", { className: "row" }, small("Make part 2", () => partTwo(p)));
    const language = languageControl(p, msg);
    if (language) row.append(language);
    body.append(row);
  };

  // ---- reply drafts: nothing is ever sent from here -------------------------------------------------------------------------
  let about = [];      // the video title behind each pasted line, when the comments came from YouTube
  $("cm-fetch").addEventListener("click", async () => {
    const b = $("cm-fetch");
    b.disabled = true; note($("cm-msg"), "Reading…");
    try {
      const out = await api("/api/comments");
      const some = out.comments.slice(0, 10);
      about = some.map((c) => ({ text: c.text, title: c.title }));
      $("cm-in").value = some.map((c) => c.text).join("\n");
      note($("cm-msg"), some.length ? `${some.length} newest comments, from your last ${out.videos} video(s).` : "No comments on your latest videos yet.");
    } catch (e) { note($("cm-msg"), e.message, true); }
    b.disabled = false;
  });
  $("cm-draft").addEventListener("click", async () => {
    const b = $("cm-draft"), comments = $("cm-in").value.split("\n").map((l) => l.trim()).filter(Boolean);
    b.disabled = true; note($("cm-msg"), "Drafting…"); $("cm-list").replaceChildren();
    try {
      const { replies } = await api("/api/replies", "POST", { comments });
      $("cm-list").replaceChildren(...comments.map((text, i) => {
        const from = about.find((a) => a.text === text);
        const box = el("textarea", { rows: 2, value: replies[i] || "", placeholder: "Better left unanswered", "aria-label": `Reply to: ${text}` });
        const button = small("Copy", () => copy(button, box.value));
        return el("li", {}, el("p", { textContent: text }), from ? el("small", { textContent: `on "${from.title}"` }) : "", box, button);
      }));
      note($("cm-msg"), "Check each draft, copy it and send it yourself. Nothing is posted from here.");
    } catch (e) { note($("cm-msg"), e.message, true); }
    b.disabled = false;
  });

  // ---- the backup (admin) --------------------------------------------------------------------------------------------------
  $("backupform").addEventListener("submit", async (ev) => {
    ev.preventDefault();
    const msg = $("bk-msg"), go = $("bk-go");
    if ($("bk-new").value !== $("bk-again").value) return note(msg, "The two backup passwords are not the same.", true);
    go.disabled = true; note(msg, "Packing…");
    try {
      const r = await fetch("/api/hub/backup", { method: "POST", headers: { "Content-Type": "application/json", "X-Requested-With": "agent-hq" },
        body: JSON.stringify({ password: $("bk-account").value, secret: $("bk-new").value }) });
      if (!r.ok) throw new Error((await r.json().catch(() => ({}))).error || `Failed (${r.status})`);
      const name = (r.headers.get("Content-Disposition") || "").match(/filename="?([^";]+)/);
      const url = URL.createObjectURL(await r.blob());
      el("a", { href: url, download: name ? name[1] : "agent-hq-backup.hqbackup" }).click();
      setTimeout(() => URL.revokeObjectURL(url), 30000);
      $("backupform").reset();
      note(msg, "Downloaded. Keep it somewhere other than this computer, and keep the password: without it the file cannot be opened.");
    } catch (e) { note(msg, e.message, true); }
    go.disabled = false;
  });

  // ---- trends: YouTube's popular videos and the owner's TikTok notes ---------------------------------------------------------
  const link = (href, text) => el("a", { href, textContent: text, target: "_blank", rel: "noopener noreferrer" });
  function showTrends(t) {
    const yt = t.youtube;
    $("tr-check").disabled = !yt.connected;
    $("tr-when").textContent = !yt.connected ? "Connect YouTube under Platforms to see these."
      : yt.error ? `Could not check: ${yt.error}`
      : yt.checked_at ? `Checked ${new Date(yt.checked_at).toLocaleString()} for: ${yt.searches.join(", ")}`
      : "Not checked yet. It is checked once a day.";
    $("tr-videos").replaceChildren(...yt.videos.slice(0, 8).map((v) => el("li", {},
      link(`https://www.youtube.com/shorts/${encodeURIComponent(v.id)}`, v.title),
      el("small", { textContent: `${v.views.toLocaleString()} views · ${v.channel}` }))));
    $("tr-notes").replaceChildren(...(t.notes.length ? t.notes.slice(0, 10).map((n) => el("li", {},
      el("span", { textContent: n.text || n.title }),
      n.title && n.text !== n.title ? el("small", { textContent: n.title }) : "",
      n.link.startsWith("https://") ? link(n.link, "Open on TikTok") : "",
      small("Remove", async () => {
        try { showTrends(await api(`/api/trends/notes/${n.id}/remove`, "POST")); } catch (e) { note($("tr-msg"), e.message, true); }
      }))) : [el("li", { className: "empty", textContent: "Nothing added yet." })]));
  }
  async function loadTrends() {
    try { showTrends(await api("/api/trends")); } catch { /* asked again the next time the screen opens */ }
  }
  window.addEventListener("hashchange", () => { if (location.hash === "#team") loadTrends(); });
  if (location.hash === "#team") loadTrends();
  $("tr-check").addEventListener("click", async () => {
    $("tr-check").disabled = true; note($("tr-msg"), "Looking at YouTube…");
    try { showTrends(await api("/api/trends/check", "POST")); note($("tr-msg"), ""); }
    catch (e) { note($("tr-msg"), e.message, true); $("tr-check").disabled = false; }
  });
  $("tr-form").addEventListener("submit", async (ev) => {
    ev.preventDefault();
    try { showTrends(await api("/api/trends/notes", "POST", { text: $("tr-text").value })); $("tr-text").value = ""; note($("tr-msg"), "Added."); }
    catch (e) { note($("tr-msg"), e.message, true); }
  });
  $("tr-suggest").addEventListener("click", async () => {
    try {
      await api("/api/team/meetings", "POST", { topic: "What should we make next, going by this week's trends?" });
      note($("tr-msg"), "The team is meeting. Their ideas appear below."); refresh(false);
    } catch (e) { note($("tr-msg"), e.message, true); }
  });
})();

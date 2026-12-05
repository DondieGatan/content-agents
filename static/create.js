// Create > Photos to video: pick who writes the picture prompts and what draws the pictures, and see the chosen photos in order
// beside their lines. Only "Gemini", "this computer" and "Agent HQ pictures" send anything to the server; the rest is copy and paste.
(() => {
  const byId = (id) => document.getElementById(id);
  const make = (tag, cls = "", text = "") => { const n = document.createElement(tag); if (cls) n.className = cls; if (text) n.textContent = text; return n; };
  const button = (text, onClick, label) => {
    const b = make("button", "small", text);
    b.type = "button"; b.onclick = onClick;
    if (label) { b.setAttribute("aria-label", label); b.title = label; }
    return b;
  };
  const input = byId("image"), narration = byId("narration"), chars = byId("pchars"), style = byId("pstyle");
  const storyLines = () => narration.value.replace(/\s+$/, "").split("\n").map((l) => l.trim());
  const isSlides = () => document.querySelector("input[name=kind]:checked").value === "montage";

  // ---- picture prompts --------------------------------------------------------------------------------------------------
  const STYLES = {
    blocky: "original blocky video-game characters and a blocky world, bright 3D render",
    cartoon: "colourful 3D cartoon, soft light",
    stick: "simple hand-drawn stick figures on a plain background, bold black lines",
    own: "",
  };
  const KEEP = "agent-hq-characters";
  try { chars.value = localStorage.getItem(KEEP) || ""; style.value = localStorage.getItem(KEEP + "-style") || "blocky"; } catch { /* not remembered */ }
  chars.addEventListener("input", () => { try { localStorage.setItem(KEEP, chars.value); } catch { /* fine */ } });
  style.addEventListener("change", () => { try { localStorage.setItem(KEEP + "-style", style.value); } catch { /* fine */ } });

  const TOOLS = {
    gemini: ["Gemini", "https://gemini.google.com/app"],
    chatgpt: ["ChatGPT", "https://chatgpt.com/"],
    copilot: ["Copilot", "https://copilot.microsoft.com/"],
    grok: ["Grok", "https://grok.com/"],
    claude: ["Claude", "https://claude.ai/new"],
  };
  const writer = byId("pwriter"), maker = byId("pmaker");
  let scenes = [];            // what each picture shows, one per voiceover line
  const made = new Map();     // line number -> {file, scene}: the picture Agent HQ drew for it
  let ready = null;           // which tools this Agent HQ has: {gemini, local, pictures}
  let run = 0, busy = false;  // `run` goes up when the form is cleared, so a late answer is dropped

  const who = () => chars.value.trim().replace(/\s*\n\s*/g, "; ").replace(/\.$/, "");
  function promptFor(scene, i, total) {
    return [
      `Picture ${i + 1} of ${total} for one story. Make a vertical 9:16 image.`,
      STYLES[style.value] ? `Style: ${STYLES[style.value]}.` : "",
      who() ? `Characters (keep them exactly the same in every picture): ${who()}.` : "",
      i ? "Use the same characters, colours and style as the earlier pictures." : "",
      `Show this moment: ${scene}`,
      "Original characters only, no logos. No text, letters, captions or watermarks in the image.",
      "Keep the lower third calm so captions fit there.",
    ].filter(Boolean).join("\n");
  }
  // an image model (not a chat) draws what it reads, so its prompt is the scene first, with no counting or instructions to a helper
  const drawingPrompt = (scene) => [
    scene.replace(/\.$/, "") + ".", STYLES[style.value] ? `Style: ${STYLES[style.value]}.` : "", who() ? `Characters: ${who()}.` : "",
    "Vertical composition, calm lower third. Original characters only, no logos, no text, no watermark.",
  ].filter(Boolean).join(" ");

  function chatRequest(lines) {
    return [
      "I am making a vertical short video. For each voiceover line below, describe the one picture on screen while it is read:",
      "who is there, what they do, their faces, where they are and how close the camera is. One or two plain sentences each.",
      "Keep the same characters and places from picture to picture. Original characters only, no brands, no words in the picture.",
      STYLES[style.value] ? `Style: ${STYLES[style.value]}.` : "",
      who() ? `Characters: ${who()}.` : "",
      `Answer with exactly ${lines.length} numbered lines, one line per picture, and nothing else.`,
      "",
      ...lines.map((l, i) => `${i + 1}. ${l}`),
    ].filter((l, i) => l || i >= 6).join("\n");
  }
  function readAnswer(text, total) {
    const found = new Map();
    let at = 0;
    for (const line of text.split("\n")) {
      const m = line.match(/^\s*(?:[-*#>]+\s*)?(?:\*\*)?(?:picture\s*|line\s*)?(\d{1,3})\s*(?:\*\*)?\s*[.):\-]\s*(.*)$/i);
      const words = (m ? m[2] : line).replace(/\*\*/g, "").trim();
      if (m) at = Number(m[1]);
      if (at >= 1 && at <= total && words) found.set(at, `${found.get(at) || ""} ${words}`.trim());
      else if (!words && !m) at = 0;
    }
    return found;
  }

  async function copy(text, done) {
    try { await navigator.clipboard.writeText(text); done.textContent = "Copied"; }
    catch { done.textContent = "Select and copy"; }
    setTimeout(() => { done.textContent = done.dataset.label; }, 1600);
  }
  const copyButton = (label, text) => { const b = button(label, () => copy(text(), b)); b.dataset.label = label; return b; };
  const openLink = (a, key, before = "") => { a.href = TOOLS[key][1]; a.target = "_blank"; a.rel = "noopener noreferrer"; a.textContent = `${before}Open ${TOOLS[key][0]} ↗`; };
  const say = (text, bad = false) => { const m = byId("promptmsg"); m.className = bad ? "msg err" : "msg"; m.replaceChildren(text); };

  // ---- pictures drawn here: each goes into the photo strip at its line's place ------------------------------------------
  function place(i, file) {
    const files = [...input.files], old = files.indexOf(made.get(i)?.file);
    if (old >= 0) files[old] = file;
    else {
      const later = [...made].filter(([k, m]) => k > i && files.includes(m.file)).sort((a, b) => a[0] - b[0])[0];
      files.splice(later ? files.indexOf(later[1].file) : files.length, 0, file);
    }
    made.set(i, { file, scene: scenes[i] });
    setFiles(files);
  }
  async function draw(i) {
    const mine = run, scene = scenes[i], body = new FormData();
    body.append("prompt", drawingPrompt(scene));
    const saved = window.castReference ? await window.castReference() : null;      // a saved character's own picture
    const first = made.get(0)?.file;
    if (saved) { body.append("reference", saved); body.append("sheet", "1"); }
    else if (i && first && [...input.files].includes(first)) body.append("reference", first);      // else picture 1 keeps them the same
    const got = await api("/api/picture", "POST", body);
    if (mine !== run || scenes[i] !== scene) return;      // cleared or rewritten while it was being drawn
    const bytes = Uint8Array.from(atob(got.image), (c) => c.charCodeAt(0));
    const end = got.type === "image/png" ? "png" : "jpg";
    place(i, new File([bytes], `picture-${String(i + 1).padStart(2, "0")}.${end}`, { type: got.type, lastModified: Date.now() }));
  }
  async function drawSome(which) {
    if (busy) return;
    busy = true;
    const mine = run;
    document.querySelectorAll(".drawbtn").forEach((b) => { b.disabled = true; });
    let n = 0;
    try {
      for (const i of which) {
        say(`Drawing picture ${i + 1}${which.length > 1 ? ` (${++n} of ${which.length})` : ""}…`);
        await draw(i);
        if (mine !== run) return;
      }
      showPrompts();
      say("Done: the pictures are in your photos above. Check each one before sending.");
    } catch (e) {
      if (mine === run) { showPrompts(); say(e.message, true); }
    } finally {
      busy = false;
      document.querySelectorAll(".drawbtn").forEach((b) => { b.disabled = false; });
    }
  }
  const drawn = (i) => made.get(i)?.scene === scenes[i] && [...input.files].includes(made.get(i).file);

  // ---- the list of prompts ----------------------------------------------------------------------------------------------
  function showPrompts() {
    const list = byId("promptlist"), here = maker.value === "here";
    list.replaceChildren();
    byId("promptmsg").replaceChildren();
    byId("promptmsg").className = "msg";
    if (!scenes.length) return;
    const all = scenes.map((s, i) => promptFor(s, i, scenes.length));
    all.forEach((text, i) => {
      const item = make("li"), head = make("div", "prompt-head"), acts = make("span", "acts");
      acts.append(copyButton("Copy", () => (here ? drawingPrompt(scenes[i]) : text)));
      if (here) {
        const b = button(drawn(i) ? "Draw again" : "Draw it", () => drawSome([i]), `Draw picture ${i + 1}`);
        b.classList.add("drawbtn");
        b.disabled = busy;
        acts.append(b);
      }
      head.append(make("b", "", `Picture ${i + 1}${here && drawn(i) ? " ✓" : ""}`), acts);
      const body = make("pre", "", here ? drawingPrompt(scenes[i]) : text);
      body.tabIndex = 0;
      item.append(head, body);
      list.append(item);
    });
    const msg = byId("promptmsg");
    if (here) {
      const b = button("Draw all the missing ones", () => drawSome(scenes.map((_, i) => i).filter((i) => !drawn(i))));
      b.classList.add("drawbtn");
      b.disabled = busy;
      msg.append(b);
    } else {
      msg.append(copyButton("Copy all", () => all.join("\n\n---\n\n")));
      if (TOOLS[maker.value]) { const a = make("a"); openLink(a, maker.value); msg.append(a); }
      msg.append(make("span", "opt", " Keep one chat for the whole story and attach picture 1 to the later prompts."));
    }
  }

  // ---- the two choices --------------------------------------------------------------------------------------------------
  const missing = (value) => ready && ((value === "gemini" && !ready.gemini && "No Gemini key is saved.")
    || (value === "local" && !ready.local && "Ollama is not running on this computer."));
  function showChoices() {
    const chat = writer.value.startsWith("chat-") ? writer.value.slice(5) : "";
    byId("pchat").hidden = !chat;
    byId("makeprompts").hidden = !!chat;
    if (chat) openLink(byId("popenchat"), chat, "2. ");
    const notes = [missing(writer.value) || ""];
    if (writer.value === "local") notes.push("Writing here is free but slow: about a minute for every four lines.");
    if (maker.value === "here") notes.push(ready && !ready.pictures ? "Save your Cloudflare keys on the Account page first."
      : "Drawn with FLUX on your free daily Cloudflare allowance. Quality is below Nano Banana.");
    else if (maker.value !== "other") notes.push("Draw them in that app with your own account, save them, then add them as photos above.");
    byId("ptoolnote").textContent = notes.filter(Boolean).join(" ");
  }
  const CHOICES = [[writer, "agent-hq-writer"], [maker, "agent-hq-maker"]];
  const recall = () => CHOICES.forEach(([sel, key]) => {
    try { const kept = localStorage.getItem(key); if ([...sel.options].some((o) => o.value === kept)) sel.value = kept; } catch { /* not remembered */ }
  });
  recall();
  CHOICES.forEach(([sel, key]) => sel.addEventListener("change", () => { try { localStorage.setItem(key, sel.value); } catch { /* fine */ } showChoices(); }));
  maker.addEventListener("change", showPrompts);
  style.addEventListener("change", showPrompts);
  chars.addEventListener("change", showPrompts);
  showChoices();
  document.querySelector("details.prompts").addEventListener("toggle", async (ev) => {
    if (!ev.target.open) return;
    try { ready = await api("/api/create-tools"); } catch { return; }
    showChoices();
  });

  byId("makeprompts").addEventListener("click", async () => {
    const lines = storyLines().filter(Boolean), go = byId("makeprompts"), mine = run, by = writer.value;
    if (!lines.length) return say("Write your voiceover lines first, one line per picture.", true);
    if (by === "template") { scenes = lines; return showPrompts(); }
    go.disabled = true;
    scenes = [];
    showPrompts();
    const got = [];
    try {
      while (got.length < lines.length) {
        say(`Writing the prompts… ${got.length} of ${lines.length}`);
        const out = await api("/api/prompts", "POST", { writer: by, lines, start: got.length, characters: who(), style: style.value });
        if (mine !== run) return;
        got.push(...out.scenes);
      }
      const gaps = got.filter((s) => !s).length;
      scenes = got.map((s, i) => s || lines[i]);
      showPrompts();
      if (gaps) byId("promptmsg").append(make("span", "opt", ` ${gaps} line(s) got no description, so your own words are used there.`));
    } catch (e) {
      if (mine === run) say(e.message, true);
    } finally {
      go.disabled = false;
    }
  });
  const request = byId("pcopyrequest");
  request.dataset.label = request.textContent;
  request.addEventListener("click", () => {
    const lines = storyLines().filter(Boolean);
    if (!lines.length) return say("Write your voiceover lines first, one line per picture.", true);
    copy(chatRequest(lines), request);
  });
  byId("puse").addEventListener("click", () => {
    const lines = storyLines().filter(Boolean), found = readAnswer(byId("panswer").value, lines.length);
    if (!lines.length) return say("Write your voiceover lines first, one line per picture.", true);
    if (!found.size) return say("I could not find numbered lines in that answer. Paste the whole list: 1. ..., 2. ...", true);
    scenes = lines.map((l, i) => found.get(i + 1) || l);
    showPrompts();
    if (found.size < lines.length) byId("promptmsg").append(make("span", "opt", ` Only ${found.size} of ${lines.length} were in the answer; your own words fill the rest.`));
  });

  // ---- the chosen photos, in order, beside their lines ------------------------------------------------------------------
  const urls = new Map();     // one preview address per chosen file, kept until the file is dropped
  function setFiles(files) {
    const box = new DataTransfer();
    files.forEach((f) => box.items.add(f));
    input.files = box.files;
    input.dispatchEvent(new Event("change"));
  }
  function move(from, to) {
    const files = [...input.files];
    files.splice(to, 0, ...files.splice(from, 1));
    setFiles(files);
  }

  function showStrip() {
    const strip = byId("photostrip"), note = byId("photocount"), files = isSlides() ? [...input.files] : [];
    for (const [f, u] of urls) if (!files.includes(f)) { URL.revokeObjectURL(u); urls.delete(f); }
    strip.replaceChildren();
    byId("photoorder").hidden = !files.length;
    if (!files.length) return;
    const lines = storyLines(), spoken = narration.value.trim() ? lines.length : 0;
    files.forEach((f, i) => {
      const item = make("li"), img = make("img"), tools = make("div", "strip-tools");
      if (!urls.has(f)) urls.set(f, URL.createObjectURL(f));
      img.src = urls.get(f); img.alt = f.name;
      const back = button("◀", () => move(i, i - 1), `Move photo ${i + 1} earlier`);
      const on = button("▶", () => move(i, i + 1), `Move photo ${i + 1} later`);
      back.disabled = i === 0; on.disabled = i === files.length - 1;
      tools.append(back, on, button("✕", () => setFiles(files.filter((_, k) => k !== i)), `Remove photo ${i + 1}`));
      item.append(make("b", "", String(i + 1)), img, make("small", "", spoken ? lines[i] || "(no words)" : f.name), tools);
      strip.append(item);
    });
    const mismatch = spoken && spoken !== files.length;
    note.textContent = mismatch ? `${files.length} photos for ${spoken} voiceover lines: each photo gets one line.`
      : `${files.length} photos, in the order they will play.`;
    note.className = mismatch ? "msg err" : "note";
  }

  byId("bysaved").addEventListener("click", () => setFiles([...input.files].sort((a, b) => a.lastModified - b.lastModified)));
  input.addEventListener("change", showStrip);
  narration.addEventListener("input", showStrip);
  document.querySelectorAll("input[name=kind]").forEach((r) => r.addEventListener("change", showStrip));
  byId("new").addEventListener("reset", () => setTimeout(() => {
    try { chars.value = localStorage.getItem(KEEP) || ""; style.value = localStorage.getItem(KEEP + "-style") || "blocky"; } catch { /* fine */ }
    run += 1; scenes = []; made.clear(); byId("panswer").value = "";
    recall(); showChoices(); showPrompts();
    showStrip();
  }));
})();

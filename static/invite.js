// The page behind an invite link or a password-reset link. Only textContent is used for anything that came from the server.
(async () => {
  const $ = (id) => document.getElementById(id);
  const token = decodeURIComponent(location.pathname.split("/").filter(Boolean).pop() || "");
  const call = async (path, body) => {
    const r = await fetch(path, body === undefined ? {} : { method: "POST", headers: { "Content-Type": "application/json", "X-Requested-With": "agent-hq" }, body: JSON.stringify(body) });
    const d = await r.json().catch(() => ({}));
    if (!r.ok) throw new Error(d.error || `Failed (${r.status})`);
    return d;
  };
  let info;
  try { info = await call(`/api/hub/invite/${encodeURIComponent(token)}`); }
  catch (e) { $("bad-msg").textContent = e.message; $("bad").hidden = false; return; }
  const reset = info.kind === "reset";
  $("intro").textContent = reset ? `Choose a new password for ${info.email}.` : "You were invited to Agent HQ. Make your account:";
  $("name-row").hidden = reset;
  $("email-row").hidden = reset || !!info.email;
  if (info.email && !reset) { $("email").value = info.email; $("email").readOnly = true; }
  if (!reset && (info.roles || []).length) {
    $("roles").hidden = false;
    for (const r of info.roles) { const li = document.createElement("li"); li.textContent = `${r.name}: ${r.role}`; $("roles").appendChild(li); }
  }
  $("go").textContent = reset ? "Save my password" : "Create my account";
  $("form").hidden = false;
  $("form").addEventListener("submit", async (ev) => {
    ev.preventDefault();
    $("msg").textContent = "";
    if ($("password").value !== $("again").value) { $("msg").textContent = "The two passwords are not the same."; return; }
    $("go").disabled = true;
    try {
      const d = await call(`/auth/invite/${encodeURIComponent(token)}`, { name: $("name").value, email: $("email").value, password: $("password").value });
      if (d.kind === "reset") { $("form").hidden = true; $("done").hidden = false; } else location.replace("/");
    } catch (e) { $("msg").textContent = e.message; $("go").disabled = false; }
  });
})();

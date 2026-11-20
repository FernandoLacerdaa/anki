/*
 * Sign-in for the web pages (/dashboard, /upload).
 *
 * The API requires a signed-in device on every call. Rather than threading a token through each
 * page's own fetch code, this wraps window.fetch once: calls to /api/v1 carry the saved token, and
 * a 401 — no token yet, or one that expired or was signed out from the phone — clears it and shows
 * the sign-in card. Signing in stores the new token and reloads, so the page starts over signed in.
 *
 * Accounts are created in the phone app; the web only signs in. The card takes its colours from the
 * page's own tokens, so it matches whichever page loaded it.
 */
(function () {
  var KEY = "anki.token";
  var nativeFetch = window.fetch.bind(window);

  function token() {
    try { return localStorage.getItem(KEY); } catch (e) { return null; }
  }
  function save(value) {
    try { value ? localStorage.setItem(KEY, value) : localStorage.removeItem(KEY); } catch (e) { /* private mode */ }
  }

  window.fetch = function (input, init) {
    var url = typeof input === "string" ? input : input.url;
    if (url.indexOf("/api/v1/") === -1 || url.indexOf("/api/v1/auth/signin") !== -1) return nativeFetch(input, init);
    init = Object.assign({}, init);
    var headers = new Headers(init.headers || {});
    var current = token();
    if (current) headers.set("Authorization", "Bearer " + current);
    init.headers = headers;
    return nativeFetch(input, init).then(function (response) {
      if (response.status === 401) { save(null); showSignIn(); }
      return response;
    });
  };

  var C = {
    page: "var(--ink, var(--page, #0b0b10))",
    card: "var(--surface, var(--surface-1, #16161d))",
    text: "var(--on-ink, var(--text-primary, #f4f4f8))",
    muted: "var(--muted, var(--text-muted, #a3a2b3))",
    field: "var(--raised, var(--page, #1f1f28))",
    line: "var(--hairline, var(--border, rgba(255,255,255,0.1)))",
    accent: "var(--accent, #8b7cf6)",
    danger: "var(--danger, var(--status-critical, #f0717a))",
  };

  function node(tag, style, attrs) {
    var n = document.createElement(tag);
    if (style) n.style.cssText = style;
    Object.keys(attrs || {}).forEach(function (k) { k === "text" ? (n.textContent = attrs[k]) : n.setAttribute(k, attrs[k]); });
    return n;
  }

  var shown = false;
  function showSignIn() {
    if (shown) return;
    shown = true;
    var field = "display:block;width:100%;box-sizing:border-box;margin:6px 0 14px;padding:12px 14px;border-radius:12px;" +
      "border:1px solid " + C.line + ";background:" + C.field + ";color:" + C.text + ";font:inherit;font-size:15px;";
    var overlay = node("div", "position:fixed;inset:0;z-index:100;display:flex;align-items:center;justify-content:center;" +
      "padding:16px;background:" + C.page + ";font:15px/1.45 system-ui,-apple-system,'Segoe UI',Roboto,sans-serif;");
    var form = node("form", "width:min(360px,100%);background:" + C.card + ";color:" + C.text +
      ";border-radius:20px;padding:28px 24px 22px;box-sizing:border-box;");
    form.appendChild(node("p", "margin:0 0 4px;font-size:12px;letter-spacing:.12em;text-transform:uppercase;color:" + C.muted, { text: "Palmful" }));
    form.appendChild(node("h1", "margin:0 0 20px;font-size:24px;font-weight:600;", { text: "Sign in" }));
    form.appendChild(node("label", "font-size:13px;color:" + C.muted, { text: "Email", for: "anki-email" }));
    var email = node("input", field, { id: "anki-email", type: "email", autocomplete: "email", required: "" });
    form.appendChild(email);
    form.appendChild(node("label", "font-size:13px;color:" + C.muted, { text: "Password", for: "anki-password" }));
    var password = node("input", field, { id: "anki-password", type: "password", autocomplete: "current-password", required: "" });
    form.appendChild(password);
    var error = node("p", "min-height:20px;margin:0 0 8px;font-size:13px;color:" + C.danger, { role: "alert" });
    form.appendChild(error);
    var button = node("button", "width:100%;padding:13px;border:0;border-radius:12px;background:" + C.accent +
      ";color:" + C.page + ";font:inherit;font-weight:600;cursor:pointer;", { type: "submit", text: "Sign in" });
    form.appendChild(button);
    form.appendChild(node("p", "margin:16px 0 0;font-size:13px;text-align:center;color:" + C.muted,
      { text: "New here, or forgot your password? Use the phone app." }));

    form.addEventListener("submit", function (event) {
      event.preventDefault();
      button.disabled = true;
      button.textContent = "Signing in…";
      error.textContent = "";
      nativeFetch("/api/v1/auth/signin", {
        method: "POST",
        headers: { "Content-Type": "application/json" },
        body: JSON.stringify({ email: email.value, password: password.value, device: "web" }),
      }).then(function (r) {
        return r.json().catch(function () { return {}; }).then(function (body) {
          if (!r.ok) throw new Error(body.detail || "Couldn't sign in.");
          save(body.token);
          location.reload();
        });
      }).catch(function (e) {
        error.textContent = e.message === "Failed to fetch" ? "Can't reach the server." : e.message;
        button.disabled = false;
        button.textContent = "Sign in";
      });
    });

    overlay.appendChild(form);
    document.body.appendChild(overlay);
    email.focus();
  }

  function addSignOut() {
    var link = node("button", "position:fixed;top:14px;right:16px;z-index:5;background:none;border:0;cursor:pointer;" +
      "font:13px system-ui,-apple-system,sans-serif;color:" + C.muted, { type: "button", text: "Sign out" });
    link.addEventListener("click", function () {
      fetch("/api/v1/auth/signout", { method: "POST" }).finally(function () { save(null); location.reload(); });
    });
    document.body.appendChild(link);
  }

  document.addEventListener("DOMContentLoaded", function () {
    if (token()) addSignOut(); else showSignIn();
  });
})();

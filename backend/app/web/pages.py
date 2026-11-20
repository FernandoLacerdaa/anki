"""The public pages a store listing links to: help, privacy policy, terms, and account deletion.

Google Play asks for a privacy-policy URL and, for any app with sign-up, a web page where someone who
no longer has the app can delete their account. They are served by the API itself so they can't
drift from what the service actually does, and every name in them (app, operator, support address,
AI provider) comes from settings — renaming the app is a config change, not an edit here.

These are plain server-rendered pages: no sign-in, no cookies, no third-party scripts.
"""

from datetime import date
from pathlib import Path
from html import escape

from fastapi import APIRouter
from fastapi import Response
from fastapi.responses import FileResponse, HTMLResponse, RedirectResponse

from app.config import get_settings

STATIC_DIR = Path(__file__).resolve().parent.parent / "static"

router = APIRouter(include_in_schema=False)

POLICY_DATE = date(2026, 11, 19)

_AI_PROVIDERS = {"anthropic": "Anthropic", "openai": "OpenAI", "local": "a model we run ourselves", "mock": "none"}

_STYLE = """
:root{--ink:#0b0b10;--surface:#16161d;--on-ink:#f4f4f8;--muted:#a3a2b3;--accent:#8b7cf6;--danger:#f0717a;
--hair:rgba(255,255,255,.12);--ok:#6fcf8b}
*{box-sizing:border-box}
body{margin:0;background:var(--ink);color:var(--on-ink);font:16px/1.6 system-ui,-apple-system,"Segoe UI",Roboto,sans-serif;
-webkit-font-smoothing:antialiased}
main{max-width:720px;margin:0 auto;padding:32px 16px 64px}
nav{display:flex;flex-wrap:wrap;gap:6px 18px;margin-bottom:32px;font-size:14px}
nav b{color:var(--accent);margin-right:auto;font-size:16px}
a{color:var(--accent)}
nav a{color:var(--muted);text-decoration:none}nav a:hover{color:var(--on-ink)}
h1{font-size:30px;line-height:1.2;margin:0 0 8px}
h2{font-size:19px;margin:36px 0 8px}
p,li{color:#e6e6ec}.muted{color:var(--muted);font-size:14px}
details{background:var(--surface);border-radius:14px;padding:14px 18px;margin:10px 0}
summary{cursor:pointer;font-weight:600}
.card{background:var(--surface);border-radius:18px;padding:22px;margin:22px 0}
label{display:block;font-size:14px;color:var(--muted);margin:14px 0 6px}
input{width:100%;padding:12px 14px;border-radius:12px;border:1px solid var(--hair);background:var(--ink);
color:var(--on-ink);font:inherit}
button,.button{display:inline-block;margin-top:18px;padding:12px 22px;border:0;border-radius:999px;
background:var(--accent);color:#0b0b10;font:600 16px system-ui,sans-serif;cursor:pointer;text-decoration:none}
button.danger{background:var(--danger)}button:disabled{opacity:.5;cursor:default}
#result{margin-top:14px;min-height:1.5em}.error{color:var(--danger)}.ok{color:var(--ok)}
"""


def _page(title: str, body: str) -> HTMLResponse:
    s = get_settings()
    app = escape(s.app_name)
    html = f"""<!doctype html><html lang="en"><head><meta charset="utf-8">
<meta name="viewport" content="width=device-width,initial-scale=1">
<title>{escape(title)} · {app}</title><link rel="icon" href="/favicon.svg" type="image/svg+xml"><style>{_STYLE}</style></head><body><main>
<nav><b>{app}</b><a href="/support">Help</a><a href="/privacy">Privacy</a><a href="/terms">Terms</a>
<a href="/delete-account">Delete account</a></nav>
{body}
<p class="muted" style="margin-top:48px">Questions? <a href="mailto:{escape(s.support_email)}">{escape(s.support_email)}</a></p>
</main></body></html>"""
    return HTMLResponse(html, headers={"Cache-Control": "no-cache"})


def _names() -> dict[str, str]:
    s = get_settings()
    return {
        "app": escape(s.app_name),
        "op": escape(s.operator_name),
        "mail": escape(s.support_email),
        "ai": escape(_AI_PROVIDERS.get(s.llm_provider, s.llm_provider)),
        "date": POLICY_DATE.strftime("%B %-d, %Y"),
    }


@router.get("/favicon.svg")
async def favicon_svg() -> FileResponse:
    """The Palmful mark, for browser tabs on every page this server renders."""
    return FileResponse(STATIC_DIR / "favicon.svg", media_type="image/svg+xml", headers={"Cache-Control": "max-age=86400"})


@router.get("/favicon.ico")
async def favicon() -> Response:
    """Browsers that ignore the <link rel=icon> still ask for this; send them to the SVG."""
    return RedirectResponse("/favicon.svg", status_code=301)


@router.get("/support")
async def support() -> HTMLResponse:
    n = _names()
    faq = [
        (
            "I forgot my password",
            "On the sign-in screen tap <b>Forgot password?</b>, type your email, and we'll send a 6-digit "
            "code. It works for 15 minutes. Choosing a new password signs you out on every other device.",
        ),
        (
            "The reset code never arrived",
            "Check spam and promotions, and wait a minute. Codes only go to the address you signed up "
            "with — if you're not sure which one that was, try your other addresses. You can ask for a new "
            f"code after a few minutes. Still stuck? Email <a href='mailto:{n['mail']}'>{n['mail']}</a> "
            "from the address on the account.",
        ),
        (
            "Too many attempts",
            "After several wrong passwords or codes we pause sign-in for that email for about 15 minutes, "
            "to stop anyone guessing. Wait, then try again — or reset your password.",
        ),
        (
            "Signing in on my watch",
            "Open the app on your watch: it shows a 6-letter code. On your phone go to "
            "<b>Account → Your watch</b> and type that code. The watch signs itself in within a few "
            "seconds. Codes expire after 10 minutes; the watch makes a new one.",
        ),
        (
            "I lost my phone or watch",
            "Sign in on any other device and open <b>Account → Devices</b>. Remove the lost one, or tap "
            "<b>Sign out everywhere else</b>. Its access stops immediately.",
        ),
        (
            "Changing my email",
            "<b>Account → Email → Change</b>. We send a code to the new address, and your account only "
            "moves once you type it, so a typo can't lock you out. We also let your old address know.",
        ),
        (
            "Upload and lesson limits",
            "Each account has a number of uploads per 30 days and lessons per day, shown in "
            "<b>Account</b> together with when the next one frees up.",
        ),
        (
            "Getting a copy of my data",
            "<b>Account → Download my data</b> gives you a file with your account, Study Spaces, concepts "
            "and full answer history.",
        ),
        (
            "Deleting my account",
            "In the app: <b>Account → Delete account</b>. Without the app: use "
            "<a href='/delete-account'>this page</a>. Everything is removed and can't be recovered.",
        ),
    ]
    items = "".join(f"<details><summary>{q}</summary><p>{a}</p></details>" for q, a in faq)
    return _page(
        "Help",
        f"""<h1>Help</h1><p>Answers to what people ask most. If yours isn't here, email
<a href="mailto:{n['mail']}">{n['mail']}</a> — include the email you sign in with and what you saw
on screen. We reply within two working days.</p>{items}""",
    )


@router.get("/privacy")
async def privacy() -> HTMLResponse:
    n = _names()
    return _page(
        "Privacy policy",
        f"""<h1>Privacy policy</h1><p class="muted">Last updated {n['date']}</p>
<p>{n['app']} is run by {n['op']} ("we"). This page says what we collect, why, who else sees it, and
how to get it back or deleted. We don't sell your data, show ads, or use advertising or analytics trackers.</p>

<h2>What we collect</h2><ul>
<li><b>Account:</b> your email, an optional name, and your password — stored only as a one-way hash
we can't reverse.</li>
<li><b>What you upload:</b> the documents and photos you add, the text we read from them, and the
concepts and lessons we make from them.</li>
<li><b>How you learn:</b> which lessons you saw and how you answered, used to decide what to teach
next, your streak and progress.</li>
<li><b>Signed-in devices:</b> whether each is a phone, watch or browser, and when it was last used, so
you can sign them out.</li>
<li><b>Technical logs:</b> request times and errors, kept briefly to keep the service running.</li></ul>

<h2>Who else sees it</h2>
<p>To turn your uploads into lessons, their text is sent to our AI provider ({n['ai']}), which processes
it on our behalf and under terms that don't let them use it to train their models. We use a hosting
provider to store data and an email provider to send codes. Nobody else receives your data, unless the
law requires it.</p>

<h2>How long we keep it</h2>
<p>For as long as you have an account. When you delete your account, your devices are signed out at once
and everything — uploads, Study Spaces, progress, history — is permanently erased shortly after.
Backups roll over within 30 days.</p>

<h2>Your choices</h2><ul>
<li><b>Get a copy:</b> Account → Download my data.</li>
<li><b>Correct it:</b> change your name or email in Account.</li>
<li><b>Delete it:</b> Account → Delete account, or <a href="/delete-account">on the web</a>.</li>
<li><b>Ask us anything:</b> <a href="mailto:{n['mail']}">{n['mail']}</a>.</li></ul>

<h2>Security</h2>
<p>Traffic is encrypted in transit. Sign-in tokens and reset codes are stored only as hashes, and repeated
wrong guesses are slowed down.</p>

<h2>Children</h2>
<p>{n['app']} isn't directed at children under 13, and we don't knowingly collect their data. If you think
a child has signed up, write to us and we'll delete the account.</p>

<h2>Changes</h2>
<p>If we change this policy in a way that matters, we'll say so in the app before it takes effect.</p>""",
    )


@router.get("/terms")
async def terms() -> HTMLResponse:
    n = _names()
    return _page(
        "Terms of use",
        f"""<h1>Terms of use</h1><p class="muted">Last updated {n['date']}</p>
<p>By creating an account you agree to these terms. They're short on purpose.</p>
<h2>Your content</h2><p>You keep every right to what you upload. You give us permission to store and
process it only to run {n['app']} for you. Only upload material you're allowed to use.</p>
<h2>Lessons are AI-generated</h2><p>Lessons are written by AI from your material and can contain
mistakes. Use them to learn, not as the final word for exams, medical, legal or financial decisions.</p>
<h2>Fair use</h2><p>Accounts have upload and lesson limits, shown in the app. Don't try to get around them,
break the service, or access other people's accounts.</p>
<h2>Your account</h2><p>Keep your password to yourself. You can delete your account at any time. We may
suspend accounts that break these terms, and will tell you why.</p>
<h2>The service</h2><p>We work to keep {n['app']} running and your data safe, but it is provided as it is,
without guarantees, to the extent the law allows. We may change or end features, and will give notice
in the app before ending the service.</p>
<h2>Contact</h2><p>{n['op']} — <a href="mailto:{n['mail']}">{n['mail']}</a></p>""",
    )


@router.get("/delete-account")
async def delete_account_page() -> HTMLResponse:
    n = _names()
    return _page(
        "Delete your account",
        f"""<h1>Delete your {n['app']} account</h1>
<p>This permanently deletes your account and everything in it: uploads, Study Spaces, progress and
history. Every device is signed out at once. It can't be undone.</p>
<p class="muted">Have the app? You can also do this in <b>Account → Delete account</b>.
Forgot your password? Reset it in the app first, or email
<a href="mailto:{n['mail']}">{n['mail']}</a> from the address on the account and we'll delete it for you.</p>
<form class="card" id="f">
<label for="email">Email</label><input id="email" type="email" autocomplete="username" required>
<label for="pw">Password</label><input id="pw" type="password" autocomplete="current-password" required>
<button class="danger" id="go" type="submit">Delete my account forever</button>
<div id="result" role="status"></div></form>
<script>
const f=document.getElementById('f'),out=document.getElementById('result'),go=document.getElementById('go');
f.addEventListener('submit',async e=>{{e.preventDefault();
 if(!confirm('Delete your account and everything in it? This cannot be undone.'))return;
 go.disabled=true;out.className='';out.textContent='Deleting…';
 try{{const r=await fetch('/api/v1/auth/delete-account',{{method:'POST',headers:{{'Content-Type':'application/json'}},
  body:JSON.stringify({{email:document.getElementById('email').value,password:document.getElementById('pw').value}})}});
  if(r.status===202){{f.innerHTML='<p class="ok"><b>Your account is being deleted.</b> You\\'ve been signed out everywhere. We sent a confirmation to your email.</p>';return;}}
  const d=await r.json().catch(()=>({{}}));out.className='error';out.textContent=d.detail||'Something went wrong. Try again.';
 }}catch(_){{out.className='error';out.textContent='Couldn\\'t reach the server. Check your connection and try again.';}}
 go.disabled=false;}});
</script>""",
    )

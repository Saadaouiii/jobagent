import html

CSS =  """
<style>
@import url('https://fonts.googleapis.com/css2?family=Space+Grotesk:wght@500;700&family=Inter:wght@400;500;600&family=JetBrains+Mono:wght@700&display=swap');
html, body, [class*="css"] { font-family: 'Inter', sans-serif; }

/* Aurora background */
.stApp {
  background:
    radial-gradient(1100px 600px at 5% -10%, rgba(0,240,255,.20), transparent 60%),
    radial-gradient(900px 520px at 95% 0%, rgba(255,43,214,.18), transparent 60%),
    radial-gradient(900px 600px at 50% 115%, rgba(124,92,255,.22), transparent 60%),
    #07070B;
  background-attachment: fixed;
}
[data-testid="stSidebar"] {
  background: rgba(10,10,16,.75); backdrop-filter: blur(14px);
  border-right: 1px solid rgba(255,255,255,.06);
}
[data-testid="stHeader"] { background: transparent; }

/* Hero with animated shimmering gradient */
.hero { text-align: center; padding: 3.5rem 0 1.8rem; }
.hero-title {
  font-family: 'Space Grotesk', sans-serif; font-size: 3.1rem; font-weight: 700;
  line-height: 1.1; margin: 0;
  background: linear-gradient(90deg, #00F0FF, #FF2BD6, #7C5CFF, #00F0FF);
  background-size: 300% 100%; animation: shine 7s linear infinite;
  -webkit-background-clip: text; -webkit-text-fill-color: transparent;
}
@keyframes shine { to { background-position: 300% 0; } }
.hero-sub { color: #8E90A6; margin-top: .8rem; font-size: 1.05rem; }

/* Example prompt buttons */
.stButton > button {
  background: rgba(255,255,255,.04); color: #EDEDF2;
  border: 1px solid rgba(255,255,255,.10); border-radius: 14px;
  transition: all .2s;
}
.stButton > button:hover {
  border-color: #00F0FF; color: #FFFFFF;
  box-shadow: 0 0 22px -6px rgba(0,240,255,.7);
}

/* Glowing chat input */
[data-testid="stChatInput"] {
  border-radius: 16px; border: 1px solid rgba(0,240,255,.35);
  box-shadow: 0 0 28px -10px rgba(0,240,255,.6);
}

.search-tag {
  display: inline-block; color: #00F0FF; font-size: .78rem; letter-spacing: .02em;
  padding: 4px 12px; margin: .4rem 0 .5rem; border-radius: 999px;
  background: rgba(0,240,255,.08); border: 1px solid rgba(0,240,255,.25);
}

/* Frosted glass job cards */
.job-card {
  background: rgba(255,255,255,.035); border: 1px solid rgba(255,255,255,.08);
  backdrop-filter: blur(12px); -webkit-backdrop-filter: blur(12px);
  border-radius: 18px; padding: 18px 20px; margin: 12px 0;
  display: flex; gap: 18px; align-items: flex-start; transition: all .2s ease;
}
.job-card:hover {
  border-color: rgba(0,240,255,.55); transform: translateY(-3px);
  box-shadow: 0 0 0 1px rgba(0,240,255,.2), 0 14px 40px -12px rgba(0,240,255,.45);
}

/* Neon score ring */
.ring {
  flex: 0 0 60px; height: 60px; border-radius: 50%; display: grid; place-items: center;
  background: conic-gradient(var(--c) calc(var(--p) * 1%), rgba(255,255,255,.08) 0);
  filter: drop-shadow(0 0 8px var(--c));
}
.ring span {
  width: 48px; height: 48px; border-radius: 50%; background: #0C0C14;
  display: grid; place-items: center;
  font-family: 'JetBrains Mono', monospace; font-weight: 700; font-size: .85rem; color: #FFFFFF;
}

.job-body { flex: 1; min-width: 0; }
.job-title { font-family: 'Space Grotesk', sans-serif; font-size: 1.08rem; font-weight: 700; color: #FFFFFF; margin: 0; }
.job-meta { color: #8E90A6; font-size: .84rem; margin: .3rem 0 .7rem; }

.chips { display: flex; flex-wrap: wrap; gap: 6px; margin-bottom: .8rem; }
.chip { font-size: .74rem; padding: 3px 10px; border-radius: 999px; border: 1px solid; }
.chip.ok   { color: #00F0FF; border-color: rgba(0,240,255,.35); background: rgba(0,240,255,.07); }
.chip.warn { color: #FBBF24; border-color: rgba(251,191,36,.35); background: rgba(251,191,36,.07); }
.chip.bad  { color: #FF4D6D; border-color: rgba(255,77,109,.4);  background: rgba(255,77,109,.08); }

/* Gradient "View job" button */
.job-link {
  display: inline-block; font-size: .84rem; font-weight: 700; padding: 8px 18px; border-radius: 12px;
  background: linear-gradient(90deg, #00F0FF, #FF2BD6); color: #07070B !important;
  text-decoration: none !important; transition: all .2s;
}
.job-link:hover { box-shadow: 0 0 24px -4px rgba(255,43,214,.7); transform: translateY(-1px); }
</style>
"""

HERO = (
    '<div class="hero">'
    '<p class="hero-title">Find your next job, just by talking.</p>'
    '<p class="hero-sub">Tell me who you are and what you want. I search, rank and explain every match.</p>'
    '</div>'
)


def esc(text):
    """Escape job data before putting it in HTML (titles can contain < > &...)."""
    return html.escape(str(text or ""))


def safe_url(url):
    return url if str(url).startswith(("http://", "https://")) else "#"


def ring_color(score):
    if score >= 0.65:
        return "#00F0FF"   # strong match: green
    if score >= 0.5:
        return "#B26BFF"      # good match: violet
    return "#FBBF24"      # weak match: amber


def job_card_html(n, r):
    j = r["job"]
    pct = round(r["score"] * 100)
    meta = " · ".join(esc(x) for x in (j.company, j.location,
                                         "Remote" if j.remote else "", j.posted_at) if x)

    chips = [f'<span class="chip ok">{esc(x)}</span>'
             for x in r["reasons"] if not x.startswith("EXCLUDES")]
    chips += [f'<span class="chip warn">not mentioned: {esc(x)}</span>' for x in r.get("missing", [])]
    chips += [f'<span class="chip bad">excludes: {esc(x)}</span>' for x in r.get("excluded", [])]

    # No indentation inside the HTML string: Streamlit's markdown would turn it into a code block
    return (
        f'<div class="job-card">'
        f'<div class="ring" style="--p:{pct}; --c:{ring_color(r["score"])}"><span>{pct}%</span></div>'
        f'<div class="job-body">'
        f'<p class="job-title">{n}. {esc(j.title)}</p>'
        f'<div class="job-meta">{meta}</div>'
        f'<div class="chips">{"".join(chips)}</div>'
        f'<a class="job-link" href="{esc(safe_url(j.url))}" target="_blank">View job ↗</a>'
        f'</div></div>'
    )
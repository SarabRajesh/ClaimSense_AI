"""Visual theme (CSS) and small HTML helpers for the Streamlit dashboard."""

CSS = """
@import url('https://fonts.googleapis.com/css2?family=Inter:wght@400;500;600;700;800&display=swap');
html, body, [class*="css"] { font-family: 'Inter', 'Segoe UI', sans-serif; }
.stApp { background: linear-gradient(180deg, #F4F7FB 0%, #EAF0F7 100%); }
.block-container { padding-top: 1.6rem; max-width: 1280px; }
.hero {
  background: linear-gradient(120deg, #0B2545 0%, #13315C 55%, #0E7C86 100%);
  color: #fff; border-radius: 20px; padding: 28px 32px; margin-bottom: 22px;
  display: flex; justify-content: space-between; align-items: center;
  box-shadow: 0 14px 34px rgba(11, 37, 69, .25);
}
.hero h1 { margin: 0; font-size: 2.2rem; font-weight: 800; letter-spacing: -0.02em; color: #fff; }
.hero p { margin: 4px 0 0 0; opacity: .85; font-size: 1rem; }
.eyebrow { text-transform: uppercase; letter-spacing: .14em; font-size: .72rem; opacity: .8; font-weight: 600; }
.hero-pill {
  background: rgba(255,255,255,.12); border: 1px solid rgba(255,255,255,.28);
  padding: 8px 16px; border-radius: 999px; font-size: .86rem; font-weight: 600; white-space: nowrap;
}
.kpi {
  background: #fff; border-radius: 16px; padding: 18px 20px;
  box-shadow: 0 4px 18px rgba(11, 37, 69, .07); border-left: 4px solid #0E7C86; margin-bottom: 12px;
}
.kpi .label { color: #5B6B82; font-size: .74rem; text-transform: uppercase; letter-spacing: .08em; font-weight: 700; }
.kpi .value { color: #0B2545; font-size: 1.8rem; font-weight: 800; margin-top: 4px; }
.badge { display: inline-block; padding: 4px 12px; border-radius: 999px; font-size: .74rem; font-weight: 700; letter-spacing: .05em; }
.badge-PASS { background: #E3F6EC; color: #11703B; }
.badge-NEEDS_REVIEW { background: #FFF4DB; color: #8A5A00; }
.badge-FAIL { background: #FDE5E5; color: #A11D1D; }
.badge-ERROR { background: #E7EBF0; color: #3E4C5E; }
.stTabs [data-baseweb="tab-list"] { gap: 8px; }
.stTabs [data-baseweb="tab"] {
  background: #fff; border-radius: 12px; padding: 8px 18px; height: auto;
  box-shadow: 0 2px 8px rgba(11, 37, 69, .06);
}
.stTabs [aria-selected="true"] { color: #0E7C86 !important; font-weight: 700; }
div[data-testid="stVerticalBlockBorderWrapper"] { background: #fff; border-radius: 16px; }
"""


def badge(status: str) -> str:
    label = status.replace("_", " ").title()
    return f'<span class="badge badge-{status}">{label}</span>'


def kpi_html(label: str, value: str) -> str:
    return f'<div class="kpi"><div class="label">{label}</div><div class="value">{value}</div></div>'

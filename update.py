"""
בונה דף אינטרנט (דשבורד) עם מצב ה-S&P 500 ושומר אותו בתיקיית site/index.html
רץ אוטומטית כל יום דרך GitHub Actions.
"""
import os
from datetime import datetime

import yfinance as yf

SYMBOL = "^GSPC"
NAME = "S&P 500"


def pct(new, old):
    return (new / old - 1) * 100


def chip(value):
    cls = "up" if value >= 0 else "down"
    arrow = "▲" if value >= 0 else "▼"
    return f'<span class="{cls}">{arrow} {value:+.2f}%</span>'


def build_chart(values, width=800, height=260, pad=10):
    lo, hi = min(values), max(values)
    span = (hi - lo) or 1
    step = (width - 2 * pad) / (len(values) - 1)
    pts = [
        (pad + i * step, height - pad - (v - lo) / span * (height - 2 * pad))
        for i, v in enumerate(values)
    ]
    line = " ".join(f"{x:.1f},{y:.1f}" for x, y in pts)
    area = f"{pad},{height - pad} {line} {width - pad},{height - pad}"
    return (
        f'<svg viewBox="0 0 {width} {height}" preserveAspectRatio="none" '
        f'role="img" aria-label="גרף שנה אחרונה">'
        f'<polygon points="{area}" fill="var(--accent-soft)"/>'
        f'<polyline points="{line}" fill="none" stroke="var(--accent)" '
        f'stroke-width="2" vector-effect="non-scaling-stroke"/></svg>'
    )


def main():
    hist = yf.Ticker(SYMBOL).history(period="1y")["Close"].dropna()
    if len(hist) < 22:
        raise RuntimeError("לא התקבלו מספיק נתונים")

    last_date = hist.index[-1]
    last, prev = hist.iloc[-1], hist.iloc[-2]
    week_ago, month_ago = hist.iloc[-6], hist.iloc[-22]
    this_year = hist[hist.index.year == last_date.year]
    ytd_base = this_year.iloc[0] if len(this_year) else hist.iloc[0]
    high_52, low_52 = hist.max(), hist.min()

    cards = [
        ("שינוי יומי", chip(pct(last, prev))),
        ("5 ימי מסחר", chip(pct(last, week_ago))),
        ("חודש אחרון", chip(pct(last, month_ago))),
        ("מתחילת השנה", chip(pct(last, ytd_base))),
        ("שיא 52 שבועות", f"{high_52:,.0f}<small>{pct(last, high_52):+.1f}% מהשיא</small>"),
        ("שפל 52 שבועות", f"{low_52:,.0f}<small>{pct(last, low_52):+.1f}% מהשפל</small>"),
    ]
    cards_html = "".join(
        f'<div class="card"><div class="label">{k}</div><div class="val">{v}</div></div>'
        for k, v in cards
    )

    recent = hist.tail(10)[::-1]
    rows = []
    for i, (d, v) in enumerate(recent.items()):
        before = hist.loc[:d].iloc[-2] if len(hist.loc[:d]) > 1 else v
        rows.append(f"<tr><td>{d:%d/%m/%Y}</td><td>{v:,.2f}</td><td>{chip(pct(v, before))}</td></tr>")

    updated = datetime.utcnow().strftime("%d/%m/%Y %H:%M UTC")

    html = f"""<!DOCTYPE html>
<html lang="he" dir="rtl">
<head>
<meta charset="utf-8">
<meta name="viewport" content="width=device-width, initial-scale=1">
<title>מעקב {NAME}</title>
<style>
:root {{
  --bg:#f6f7f9; --surface:#fff; --text:#1b1f24; --muted:#6b7280; --line:#e5e7eb;
  --accent:#2563eb; --accent-soft:rgba(37,99,235,.12); --up:#0a8f3c; --down:#c62828;
}}
@media (prefers-color-scheme: dark) {{
  :root {{
    --bg:#0f1216; --surface:#181c22; --text:#e8eaed; --muted:#9aa3af; --line:#2a2f37;
    --accent:#60a5fa; --accent-soft:rgba(96,165,250,.15); --up:#4ade80; --down:#f87171;
  }}
}}
* {{ box-sizing:border-box; }}
body {{ margin:0; background:var(--bg); color:var(--text);
  font-family:Arial,"Segoe UI",sans-serif; padding:24px 16px; }}
main {{ max-width:860px; margin:0 auto; }}
h1 {{ margin:0 0 4px; font-size:22px; }}
.sub {{ color:var(--muted); font-size:14px; }}
.price {{ font-size:44px; font-weight:bold; margin:16px 0 4px; direction:ltr; text-align:right; }}
.panel {{ background:var(--surface); border:1px solid var(--line); border-radius:12px;
  padding:16px; margin-top:16px; }}
.chart svg {{ width:100%; height:240px; display:block; }}
.grid {{ display:grid; grid-template-columns:repeat(auto-fit,minmax(150px,1fr)); gap:12px; margin-top:16px; }}
.card {{ background:var(--surface); border:1px solid var(--line); border-radius:12px; padding:14px; }}
.label {{ color:var(--muted); font-size:13px; margin-bottom:6px; }}
.val {{ font-size:20px; font-weight:bold; direction:ltr; text-align:right; }}
.val small {{ display:block; font-size:12px; font-weight:normal; color:var(--muted); margin-top:2px; }}
.up {{ color:var(--up); }} .down {{ color:var(--down); }}
table {{ width:100%; border-collapse:collapse; }}
th,td {{ text-align:right; padding:8px 6px; border-bottom:1px solid var(--line); font-size:14px; }}
th {{ color:var(--muted); font-weight:normal; }}
td:nth-child(2),td:nth-child(3) {{ direction:ltr; text-align:right; }}
h2 {{ font-size:16px; margin:0 0 8px; }}
footer {{ color:var(--muted); font-size:12px; margin-top:20px; text-align:center; }}
</style>
</head>
<body>
<main>
  <h1>מעקב {NAME}</h1>
  <div class="sub">סגירה אחרונה: {last_date:%d/%m/%Y}</div>
  <div class="price">{last:,.2f}</div>
  <div>{chip(pct(last, prev))} <span class="sub">מהיום הקודם</span></div>

  <div class="panel chart">
    <h2>שנה אחרונה</h2>
    {build_chart(list(hist.values))}
  </div>

  <div class="grid">{cards_html}</div>

  <div class="panel">
    <h2>10 ימי המסחר האחרונים</h2>
    <table>
      <tr><th>תאריך</th><th>סגירה</th><th>שינוי</th></tr>
      {"".join(rows)}
    </table>
  </div>

  <footer>עודכן: {updated} · הנתונים לצורך מידע בלבד ואינם ייעוץ השקעות</footer>
</main>
</body>
</html>"""

    os.makedirs("site", exist_ok=True)
    with open("site/index.html", "w", encoding="utf-8") as f:
        f.write(html)
    print("נוצר site/index.html")


if __name__ == "__main__":
    main()

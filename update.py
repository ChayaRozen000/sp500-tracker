"""
מעקב יומי אחרי Next Vision (NXSN) בבורסה בתל אביב:
1. בונה דשבורד (site/index.html) עם גרף אינטראקטיבי
2. שולח מייל יומי דרך Resend (בלי SMS ובלי Gmail)

רץ אוטומטית דרך GitHub Actions.
"""
import json
import os
import urllib.error
import urllib.request
from datetime import datetime
from zoneinfo import ZoneInfo

import yfinance as yf

SYMBOL = "NXSN.TA"
NAME = "Next Vision"
NAME_HE = "נקסט ויזן"
TICKER = "NXSN"
DIVISOR = 100  # Yahoo מחזיר מחירים של מניות ת"א באגורות; מחלקים ל-100 לקבלת שקלים
ALERT_PCT = 5.0  # תנועה יומית (באחוזים, למעלה או למטה) שמפעילה מייל התראה
UNIT_THRESHOLD = 1000  # מחיר גולמי מתחת לערך הזה כבר בשקלים (באגורות המחיר הוא אלפים)
SITE_URL = os.environ.get("SITE_URL", "https://chayarozen000.github.io/sp500-tracker")


def normalize_prices(raw):
    """Yahoo לפעמים מערבב באותה סדרה מחירים באגורות ובשקלים.
    מחירי המניה באגורות הם אלפים, ובשקלים עשרות/מאות - לכן מה שמתחת לסף כבר בשקלים."""
    s = raw.where(raw < UNIT_THRESHOLD, raw / DIVISOR)
    med = s.rolling(11, center=True, min_periods=3).median()
    ok = (s / med - 1).abs() < 0.6  # זורק נקודות חריגות בעליל
    dropped = int((~ok).sum())
    if dropped:
        print(f"הוסרו {dropped} נקודות חריגות")
    s = s[ok]
    print(f"טווח: מינימום {s.min():.2f} ב-{s.idxmin():%d/%m/%Y}, מקסימום {s.max():.2f} ב-{s.idxmax():%d/%m/%Y}")
    return s


def pct(new, old):
    return (new / old - 1) * 100


def chip(value):
    cls = "up" if value >= 0 else "down"
    arrow = "▲" if value >= 0 else "▼"
    return f'<span class="{cls}">{arrow} {value:+.2f}%</span>'


def chip_inline(value):
    color = "#0a8f3c" if value >= 0 else "#c62828"
    arrow = "▲" if value >= 0 else "▼"
    return f'<span style="color:{color};font-weight:bold">{arrow} {value:+.2f}%</span>'


def sparkline(values):
    blocks = "▁▂▃▄▅▆▇█"
    lo, hi = min(values), max(values)
    span = (hi - lo) or 1
    return "".join(blocks[min(7, int((v - lo) / span * 7.999))] for v in values)


# ---------------------------------------------------------------- דף האתר
PAGE = """<!DOCTYPE html>
<html lang="he" dir="rtl">
<head>
<meta charset="utf-8">
<meta name="viewport" content="width=device-width, initial-scale=1">
<title>מעקב __NAME_HE__</title>
<style>
:root{--bg:#f4f6fa;--surface:#fff;--text:#161b22;--muted:#6b7280;--line:#e6e9ef;
--up:#0a8f3c;--down:#d32f2f;--accent:#2563eb;--chip:#eef2f8;}
@media (prefers-color-scheme:dark){:root{--bg:#0d1117;--surface:#161b22;--text:#e6edf3;
--muted:#8b949e;--line:#262c36;--up:#3fb950;--down:#f85149;--accent:#58a6ff;--chip:#21262d;}}
*{box-sizing:border-box}
body{margin:0;background:var(--bg);color:var(--text);font-family:Arial,"Segoe UI",sans-serif;padding:20px 14px 40px}
main{max-width:880px;margin:0 auto}
.top{display:flex;justify-content:space-between;align-items:flex-start;gap:12px;flex-wrap:wrap}
h1{margin:0;font-size:22px}
.sub{color:var(--muted);font-size:13px;margin-top:2px}
.price{font-size:46px;font-weight:bold;margin:14px 0 2px;direction:ltr;text-align:right}
.row{display:flex;gap:10px;align-items:center;flex-wrap:wrap}
.panel{background:var(--surface);border:1px solid var(--line);border-radius:14px;padding:14px;margin-top:16px}
.head{display:flex;justify-content:space-between;align-items:center;gap:10px;flex-wrap:wrap;margin-bottom:6px}
.tabs{display:flex;gap:6px}
.tabs button{border:0;background:var(--chip);color:var(--text);padding:6px 12px;border-radius:999px;
font-size:13px;cursor:pointer;font-family:inherit}
.tabs button.on{background:var(--accent);color:#fff}
.chartwrap{position:relative;direction:ltr}
.chartwrap svg{display:block;width:100%;touch-action:pan-y}
.gl{stroke:var(--line);stroke-width:1}
.al{fill:var(--muted);font-size:11px;font-family:Arial,sans-serif}
.vl{stroke:var(--muted);stroke-width:1;stroke-dasharray:3 3}
.tip{position:absolute;display:none;pointer-events:none;background:var(--surface);color:var(--text);
border:1px solid var(--line);border-radius:10px;padding:8px 10px;font-size:12px;line-height:1.5;
box-shadow:0 4px 14px rgba(0,0,0,.15);direction:rtl;text-align:right;white-space:nowrap}
.tip b{font-size:15px}
.grid{display:grid;grid-template-columns:repeat(auto-fit,minmax(150px,1fr));gap:12px;margin-top:16px}
.card{background:var(--surface);border:1px solid var(--line);border-radius:14px;padding:14px}
.label{color:var(--muted);font-size:13px;margin-bottom:6px}
.val{font-size:20px;font-weight:bold;direction:ltr;text-align:right}
.val small{display:block;font-size:12px;font-weight:normal;color:var(--muted);margin-top:2px}
.up{color:var(--up)}.down{color:var(--down)}
table{width:100%;border-collapse:collapse}
th,td{text-align:right;padding:9px 6px;border-bottom:1px solid var(--line);font-size:14px}
th{color:var(--muted);font-weight:normal}
td:nth-child(2),td:nth-child(3){direction:ltr}
h2{font-size:16px;margin:0}
footer{color:var(--muted);font-size:12px;margin-top:22px;text-align:center}
</style>
</head>
<body>
<main>
  <div class="top"><div>
    <h1>__NAME_HE__ <span class="sub">· __NAME__ · __TICKER__</span></h1>
    <div class="sub">בורסת תל אביב · סגירה אחרונה: __LAST_DATE__</div>
  </div></div>
  <div class="price">__LAST_PRICE__ ₪</div>
  <div class="row">__DAY_CHIP__ <span class="sub"><span dir="ltr">__DAY_AMOUNT__ ₪</span> מהיום הקודם</span></div>

  <div class="panel">
    <div class="head">
      <div class="row"><h2>מחיר המניה</h2><span id="rangeChg"></span></div>
      <div class="tabs">
        <button data-r="22">חודש</button>
        <button data-r="63">3 חודשים</button>
        <button data-r="126" class="on">חצי שנה</button>
        <button data-r="9999">שנה</button>
      </div>
    </div>
    <div class="chartwrap" id="chart"></div>
  </div>

  <div class="grid">__CARDS__</div>

  <div class="panel">
    <h2 style="margin-bottom:6px">10 ימי המסחר האחרונים</h2>
    <table>
      <tr><th>תאריך</th><th>סגירה (₪)</th><th>שינוי</th></tr>
      __ROWS__
    </table>
  </div>

  <footer>עודכן: __UPDATED__ · הנתונים לצורך מידע בלבד ואינם ייעוץ השקעות</footer>
</main>
<script>
(function(){
const D=__DATA__;
const wrap=document.getElementById('chart');
const chg=document.getElementById('rangeChg');
let range=126;
const nf=new Intl.NumberFormat('en-US',{minimumFractionDigits:2,maximumFractionDigits:2});
const fd=s=>{const p=s.split('-');return p[2]+'/'+p[1]+'/'+p[0];};
const fs=s=>{const p=s.split('-');return p[2]+'/'+p[1];};
function draw(){
  const data=D.slice(-range),n=data.length;
  const W=wrap.clientWidth||600,H=300,L=6,R=56,T=14,B=26;
  const vals=data.map(p=>p.c);
  let lo=Math.min.apply(null,vals),hi=Math.max.apply(null,vals);
  const pv=(hi-lo)*0.1||1;lo-=pv;hi+=pv;
  const x=i=>L+i/(n-1)*(W-L-R);
  const y=v=>T+(1-(v-lo)/(hi-lo))*(H-T-B);
  const first=vals[0],last=vals[n-1],up=last>=first;
  const tot=(last/first-1)*100;
  chg.innerHTML='<span class="'+(up?'up':'down')+'">'+(up?'▲ +':'▼ ')+tot.toFixed(2)+'%</span>';
  let line='',grid='',xl='';
  data.forEach((p,i)=>{line+=(i?'L':'M')+x(i).toFixed(1)+','+y(p.c).toFixed(1);});
  const area=line+'L'+x(n-1).toFixed(1)+','+(H-B)+'L'+x(0).toFixed(1)+','+(H-B)+'Z';
  for(let k=0;k<=4;k++){
    const v=lo+(hi-lo)*k/4,yy=y(v);
    grid+='<line class="gl" x1="'+L+'" x2="'+(W-R)+'" y1="'+yy+'" y2="'+yy+'"/>'+
      '<text class="al" x="'+(W-R+8)+'" y="'+(yy+4)+'">'+v.toLocaleString('en-US',{maximumFractionDigits:v>=100?0:2})+'</text>';
  }
  for(let k=0;k<=4;k++){
    const i=Math.round(k*(n-1)/4);
    const anchor=k===0?'start':(k===4?'end':'middle');
    xl+='<text class="al" text-anchor="'+anchor+'" x="'+x(i)+'" y="'+(H-6)+'">'+fs(data[i].d)+'</text>';
  }
  wrap.innerHTML='<svg width="'+W+'" height="'+H+'" style="color:'+(up?'var(--up)':'var(--down)')+'">'+
    '<defs><linearGradient id="g" x1="0" y1="0" x2="0" y2="1">'+
    '<stop offset="0" stop-color="currentColor" stop-opacity=".30"/>'+
    '<stop offset="1" stop-color="currentColor" stop-opacity="0"/></linearGradient></defs>'+
    grid+xl+
    '<path d="'+area+'" fill="url(#g)"/>'+
    '<path d="'+line+'" fill="none" stroke="currentColor" stroke-width="2.2" stroke-linejoin="round" stroke-linecap="round"/>'+
    '<circle cx="'+x(n-1)+'" cy="'+y(last)+'" r="4" fill="currentColor"/>'+
    '<line class="vl" id="vl" y1="'+T+'" y2="'+(H-B)+'" style="display:none"/>'+
    '<circle id="dot" r="5" fill="currentColor" stroke="var(--surface)" stroke-width="2" style="display:none"/>'+
    '</svg><div class="tip" id="tip"></div>';
  const svg=wrap.querySelector('svg'),vl=wrap.querySelector('#vl'),
        dot=wrap.querySelector('#dot'),tip=wrap.querySelector('#tip');
  function show(ev){
    const r=svg.getBoundingClientRect();
    let i=Math.round((ev.clientX-r.left-L)/(W-L-R)*(n-1));
    i=Math.max(0,Math.min(n-1,i));
    const p=data[i],px=x(i),py=y(p.c),c=(p.c/first-1)*100;
    vl.setAttribute('x1',px);vl.setAttribute('x2',px);vl.style.display='';
    dot.setAttribute('cx',px);dot.setAttribute('cy',py);dot.style.display='';
    tip.innerHTML='<b>'+nf.format(p.c)+' ₪</b><br>'+fd(p.d)+'<br><span class="'+(c>=0?'up':'down')+'">'+
      (c>=0?'+':'')+c.toFixed(2)+'% מתחילת התקופה</span>';
    tip.style.display='block';
    const tw=tip.offsetWidth,th=tip.offsetHeight;
    tip.style.left=Math.max(0,Math.min(W-tw,px-tw/2))+'px';
    tip.style.top=(py-th-14<0?py+14:py-th-14)+'px';
  }
  function hide(){vl.style.display='none';dot.style.display='none';tip.style.display='none';}
  svg.addEventListener('pointermove',show);
  svg.addEventListener('pointerdown',show);
  svg.addEventListener('pointerleave',hide);
}
document.querySelectorAll('.tabs button').forEach(b=>{
  b.addEventListener('click',()=>{
    range=Math.min(+b.dataset.r,D.length);
    document.querySelectorAll('.tabs button').forEach(o=>o.classList.remove('on'));
    b.classList.add('on');draw();
  });
});
window.addEventListener('resize',draw);
draw();
})();
</script>
</body>
</html>
"""


def build_site(s, data, cards_html, rows_html):
    html = (
        PAGE.replace("__NAME_HE__", NAME_HE)
        .replace("__NAME__", NAME)
        .replace("__TICKER__", TICKER)
        .replace("__LAST_DATE__", s["last_date"].strftime("%d/%m/%Y"))
        .replace("__LAST_PRICE__", f'{s["last"]:,.2f}')
        .replace("__DAY_CHIP__", chip(s["day"]))
        .replace("__DAY_AMOUNT__", f'{s["last"] - s["prev"]:+.2f}')
        .replace("__CARDS__", cards_html)
        .replace("__ROWS__", rows_html)
        .replace("__UPDATED__", datetime.utcnow().strftime("%d/%m/%Y %H:%M UTC"))
        .replace("__DATA__", json.dumps(data))
    )
    os.makedirs("site", exist_ok=True)
    with open("site/index.html", "w", encoding="utf-8") as f:
        f.write(html)
    print("נוצר site/index.html")


# ---------------------------------------------------------------- מייל
def build_email(s, spark):
    alert = abs(s["day"]) >= ALERT_PCT
    banner = ""
    if alert:
        up = s["day"] > 0
        word = "זינוק" if up else "ירידה חדה"
        bg, fg = ("#e8f5e9", "#0a6b2d") if up else ("#ffebee", "#a61b1b")
        banner = (
            f'<div style="background:{bg};color:{fg};padding:12px 20px;font-weight:bold;font-size:15px">'
            f'🔔 התראה: {word} של {abs(s["day"]):.1f}% ביום המסחר האחרון</div>'
        )
    color = "#0a8f3c" if s["month"] >= 0 else "#c62828"
    rows = [
        ("5 ימי מסחר", chip_inline(s["week"])),
        ("חודש אחרון", chip_inline(s["month"])),
        ("מתחילת השנה", chip_inline(s["ytd"])),
        ("שיא 52 שבועות", f'₪{s["high"]:,.2f} ({s["from_high"]:+.1f}%)'),
        ("שפל 52 שבועות", f'₪{s["low"]:,.2f}'),
    ]
    table = "".join(
        f'<tr><td style="padding:8px 0;border-bottom:1px solid #eef0f3;color:#6b7280">{k}</td>'
        f'<td style="padding:8px 0;border-bottom:1px solid #eef0f3;text-align:left;direction:ltr">{v}</td></tr>'
        for k, v in rows
    )
    html = f"""
<div dir="rtl" style="font-family:Arial,sans-serif;max-width:520px;margin:0 auto;background:#fff;
border:1px solid #e5e7eb;border-radius:12px;overflow:hidden">
  <div style="background:#0f172a;color:#fff;padding:16px 20px">
    <div style="font-size:13px;opacity:.75">עדכון יומי · {s["last_date"]:%d/%m/%Y}</div>
    <div style="font-size:20px;font-weight:bold;margin-top:2px">{NAME_HE} ({TICKER})</div>
  </div>
  {banner}
  <div style="padding:20px">
    <div style="font-size:38px;font-weight:bold;direction:ltr;text-align:right">₪{s["last"]:,.2f}</div>
    <div style="margin-top:2px">{chip_inline(s["day"])}
      <span style="color:#6b7280;font-size:13px">(<span dir="ltr">{s["last"] - s["prev"]:+.2f} ₪</span> מהיום הקודם)</span></div>
    <div style="font-size:26px;line-height:1;letter-spacing:1px;color:{color};margin:18px 0 4px;
      direction:ltr;text-align:right">{spark}</div>
    <div style="font-size:12px;color:#9ca3af;margin-bottom:12px">30 ימי המסחר האחרונים</div>
    <table style="width:100%;border-collapse:collapse;font-size:14px">{table}</table>
    <div style="text-align:center;margin-top:20px">
      <a href="{SITE_URL}" style="background:#2563eb;color:#fff;text-decoration:none;padding:11px 22px;
      border-radius:8px;font-weight:bold;display:inline-block">לגרף המלא באתר</a>
    </div>
  </div>
</div>"""
    prefix = "🔔 התראה: " if alert else ""
    subject = f'{prefix}{NAME_HE}: ₪{s["last"]:,.2f} (\u200e{s["day"]:+.2f}%) – {s["last_date"]:%d/%m/%Y}'
    return subject, html


def send_email(subject, html):
    key = os.environ.get("RESEND_API_KEY")
    to = os.environ.get("MAIL_TO")
    if not key or not to:
        print("לא הוגדרו RESEND_API_KEY / MAIL_TO - מדלג על שליחת מייל")
        return
    payload = json.dumps(
        {"from": "מעקב מניות <onboarding@resend.dev>", "to": [to], "subject": subject, "html": html}
    ).encode("utf-8")
    req = urllib.request.Request(
        "https://api.resend.com/emails",
        data=payload,
        method="POST",
        headers={
            "Authorization": f"Bearer {key}",
            "Content-Type": "application/json",
            "User-Agent": "stock-tracker/1.0",
        },
    )
    try:
        with urllib.request.urlopen(req, timeout=30) as r:
            print("מייל נשלח:", r.status)
    except urllib.error.HTTPError as e:
        print("שגיאת שליחה:", e.read().decode("utf-8", "replace"))
        raise


# ---------------------------------------------------------------- ראשי
def main():
    raw = yf.Ticker(SYMBOL).history(period="1y", auto_adjust=False)["Close"].dropna()
    hist = normalize_prices(raw)
    if len(hist) < 22:
        raise RuntimeError("לא התקבלו מספיק נתונים")

    last_date = hist.index[-1]
    last, prev = float(hist.iloc[-1]), float(hist.iloc[-2])
    this_year = hist[hist.index.year == last_date.year]
    ytd_base = float(this_year.iloc[0]) if len(this_year) else float(hist.iloc[0])
    high, low = float(hist.max()), float(hist.min())

    s = {
        "last_date": last_date,
        "last": last,
        "prev": prev,
        "day": pct(last, prev),
        "week": pct(last, float(hist.iloc[-6])),
        "month": pct(last, float(hist.iloc[-22])),
        "ytd": pct(last, ytd_base),
        "high": high,
        "low": low,
        "from_high": pct(last, high),
    }

    cards = [
        ("שינוי יומי", chip(s["day"])),
        ("5 ימי מסחר", chip(s["week"])),
        ("חודש אחרון", chip(s["month"])),
        ("מתחילת השנה", chip(s["ytd"])),
        ("שיא 52 שבועות", f'{high:,.2f} ₪<small>{s["from_high"]:+.1f}% מהשיא</small>'),
        ("שפל 52 שבועות", f'{low:,.2f} ₪<small>{pct(last, low):+.1f}% מהשפל</small>'),
    ]
    cards_html = "".join(
        f'<div class="card"><div class="label">{k}</div><div class="val">{v}</div></div>'
        for k, v in cards
    )

    rows = []
    for i in range(len(hist) - 1, len(hist) - 11, -1):
        d, v, before = hist.index[i], float(hist.iloc[i]), float(hist.iloc[i - 1])
        rows.append(f"<tr><td>{d:%d/%m/%Y}</td><td>{v:,.2f}</td><td>{chip(pct(v, before))}</td></tr>")

    data = [{"d": d.strftime("%Y-%m-%d"), "c": round(float(v), 2)} for d, v in hist.items()]
    build_site(s, data, cards_html, "".join(rows))

    # מייל: רק אם יש סגירה חדשה של היום (או בהרצה ידנית)
    today_il = datetime.now(ZoneInfo("Asia/Jerusalem")).date()
    if last_date.date() == today_il or os.environ.get("FORCE_EMAIL") == "1":
        subject, html = build_email(s, sparkline(list(hist.tail(30).values)))
        send_email(subject, html)
    else:
        print("אין סגירה חדשה היום - לא נשלח מייל")


if __name__ == "__main__":
    main()

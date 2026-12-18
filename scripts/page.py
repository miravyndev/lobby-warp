"""Renders the bilingual (Persian/English) landing page from status data."""

from __future__ import annotations

import html
import json

from colos import flag_emoji
from config import BRAND, PAGES_URL, RAW_BASE, REPO, VARIANTS

CSS = """
:root{
  --bg:#08060f; --card:rgba(255,255,255,.045); --line:rgba(255,255,255,.10);
  --txt:#f4f2ff; --dim:#a9a4c7; --violet:#8b5cf6; --cyan:#22d3ee; --pink:#f472b6;
  --green:#34d399; --red:#fb7185;
}
*{box-sizing:border-box}
html{scroll-behavior:smooth}
body{margin:0;background:var(--bg);color:var(--txt);
  font-family:"Vazirmatn","Segoe UI",Tahoma,system-ui,-apple-system,sans-serif;
  line-height:1.85;letter-spacing:.1px;overflow-x:hidden}
body::before{content:"";position:fixed;inset:0;z-index:-2;background:
  radial-gradient(60% 45% at 15% 0%,rgba(139,92,246,.30),transparent 60%),
  radial-gradient(55% 40% at 88% 10%,rgba(34,211,238,.20),transparent 60%),
  radial-gradient(50% 40% at 50% 100%,rgba(244,114,182,.12),transparent 65%),var(--bg)}
body::after{content:"";position:fixed;inset:0;z-index:-1;opacity:.35;
  background-image:linear-gradient(rgba(255,255,255,.035) 1px,transparent 1px),
  linear-gradient(90deg,rgba(255,255,255,.035) 1px,transparent 1px);
  background-size:48px 48px;mask-image:radial-gradient(60% 60% at 50% 20%,#000,transparent)}
main{max-width:1060px;margin:0 auto;padding:48px 22px 60px}
a{color:var(--cyan);text-decoration:none}
code,.mono{font-family:ui-monospace,"Cascadia Code",Consolas,monospace;direction:ltr;unicode-bidi:embed}
.hero{text-align:center;padding:18px 0 10px}
.brand{display:inline-flex;gap:10px;align-items:center;font-weight:800;font-size:1.05rem;
  padding:8px 18px;border:1px solid var(--line);border-radius:999px;background:var(--card);
  backdrop-filter:blur(10px)}
.brand span{color:var(--violet)}
h1{font-size:clamp(1.6rem,4vw,2.5rem);line-height:1.5;margin:22px auto 8px;max-width:820px;
  background:linear-gradient(100deg,#fff 15%,#cfc6ff 55%,#8be9f7 95%);
  -webkit-background-clip:text;background-clip:text;color:transparent}
.lead{color:var(--dim);max-width:760px;margin:0 auto 6px;font-size:1rem}
.lead.en{direction:ltr;font-size:.92rem}
.chips{display:flex;flex-wrap:wrap;gap:10px;justify-content:center;margin-top:20px}
.chip{padding:7px 14px;border-radius:999px;font-size:.83rem;border:1px solid var(--line);
  background:rgba(255,255,255,.04);color:var(--dim)}
.chip b{color:var(--txt)}
.warn{margin:26px 0 0;padding:16px 18px;border-radius:16px;border:1px solid rgba(251,113,133,.45);
  background:rgba(251,113,133,.10);font-size:.92rem}
.warn.en{direction:ltr;font-size:.85rem;margin-top:10px;color:var(--dim)}
.stats{display:grid;grid-template-columns:repeat(auto-fit,minmax(170px,1fr));gap:14px;margin:34px 0 8px}
.stat{background:var(--card);border:1px solid var(--line);border-radius:18px;padding:16px 18px;
  backdrop-filter:blur(12px)}
.stat .k{font-size:.78rem;color:var(--dim)}
.stat .v{font-size:1.45rem;font-weight:800;margin-top:4px;direction:ltr;text-align:right}
.stat .v small{font-size:.8rem;color:var(--dim);font-weight:500}
section{margin-top:46px}
h2{font-size:1.35rem;margin:0 0 6px;display:flex;gap:10px;align-items:baseline;flex-wrap:wrap}
h2 small{color:var(--dim);font-weight:500;font-size:.85rem;direction:ltr}
.sub{color:var(--dim);font-size:.9rem;margin:0 0 18px}
.cards{display:grid;grid-template-columns:repeat(auto-fit,minmax(310px,1fr));gap:16px}
.card{background:var(--card);border:1px solid var(--line);border-radius:20px;padding:20px;
  backdrop-filter:blur(12px);display:flex;flex-direction:column;gap:10px;position:relative;overflow:hidden}
.card::before{content:"";position:absolute;inset:0 0 auto 0;height:2px;
  background:linear-gradient(90deg,var(--violet),var(--cyan),var(--pink))}
.card h3{margin:0;font-size:1.08rem}
.card .en{direction:ltr;color:var(--dim);font-size:.82rem;margin-top:-6px}
.card p{margin:0;color:var(--dim);font-size:.9rem}
.copy-row{display:flex;align-items:center;gap:8px;background:rgba(0,0,0,.28);
  border:1px solid var(--line);border-radius:12px;padding:7px 10px}
.copy-row .tag{font-size:.7rem;color:var(--cyan);white-space:nowrap;direction:ltr}
.copy-row code{flex:1;font-size:.72rem;overflow:hidden;text-overflow:ellipsis;white-space:nowrap;color:#d9d4ff}
.copy-btn{cursor:pointer;border:1px solid rgba(139,92,246,.55);background:rgba(139,92,246,.18);
  color:#fff;border-radius:9px;padding:5px 11px;font-family:inherit;font-size:.78rem;transition:.15s}
.copy-btn:hover{background:rgba(139,92,246,.35)}
.table-wrap{overflow-x:auto;border:1px solid var(--line);border-radius:18px;background:var(--card)}
table{width:100%;border-collapse:collapse;font-size:.88rem}
th,td{padding:11px 14px;text-align:right;border-bottom:1px solid rgba(255,255,255,.06)}
th{color:var(--dim);font-weight:600;font-size:.78rem}
tr:last-child td{border-bottom:none}
td.ltr{direction:ltr;text-align:left;font-family:ui-monospace,Consolas,monospace;font-size:.82rem}
.flag{font-size:1.1rem;margin-inline-end:6px}
.ping{color:var(--green);font-weight:700}
.steps{display:grid;grid-template-columns:repeat(auto-fit,minmax(230px,1fr));gap:14px}
.step{background:var(--card);border:1px solid var(--line);border-radius:18px;padding:16px 18px;font-size:.9rem}
.step b{display:block;margin-bottom:4px}
.step .n{display:inline-flex;width:26px;height:26px;border-radius:8px;align-items:center;justify-content:center;
  background:linear-gradient(135deg,var(--violet),var(--cyan));font-size:.8rem;font-weight:800;margin-inline-end:8px}
.limits{background:linear-gradient(180deg,rgba(255,255,255,.05),rgba(255,255,255,.02));
  border:1px solid var(--line);border-radius:20px;padding:20px 22px}
.limits p{margin:.5rem 0;color:var(--dim);font-size:.9rem}
.limits p.en{direction:ltr;font-size:.85rem}
footer{text-align:center;color:var(--dim);font-size:.85rem;margin-top:54px;padding-top:22px;
  border-top:1px solid var(--line)}
footer .heart{color:var(--pink)}
@media(max-width:640px){main{padding-top:28px}.stat .v{font-size:1.25rem}}
"""


def _e(value) -> str:
    return html.escape(str(value), quote=True)


def _ms(value) -> str:
    try:
        return f"{int(value)} ms"
    except Exception:
        return "—"


def _default_variants():
    out = []
    for v in VARIANTS:
        out.append({
            "id": v["id"],
            "title_fa": v["title_fa"],
            "title_en": v["title_en"],
            "desc_fa": v["desc_fa"],
            "desc_en": v["desc_en"],
            "singbox_url": f"{RAW_BASE}/sub/{v['id']}.singbox.json",
            "clash_url": f"{RAW_BASE}/sub/{v['id']}.clash.yaml",
        })
    return out


def render(status: dict) -> str:
    ok = bool(status.get("ok"))
    runner = status.get("runner") or {}
    scan = status.get("scan") or {}
    verify = status.get("verify") or {}
    published = status.get("published") or {}
    endpoints = published.get("endpoints") or []
    variants = status.get("variants") or _default_variants()
    countries = published.get("countries") or {}

    latencies = [ep.get("latency_ms", 0) for ep in endpoints if ep.get("latency_ms")]
    min_ping = f"{min(latencies)} ms" if latencies else "—"
    country_count = len([c for c in countries if c != "XX"])
    country_flags = " ".join(flag_emoji(c) for c in sorted(countries)) or "—"
    checked = (scan.get("tls_ok") or 0)
    updated = status.get("generated_at_tehran") or "—"
    updated_utc = status.get("generated_at") or "—"
    runner_loc = runner.get("country") or "—"

    warn_html = ""
    if not ok:
        err = _e(status.get("error") or "unknown error")
        warn_html = (
            f'<div class="warn">آخرین اجرای خودکار ناموفق بود (<code>{err}</code>). '
            "ساب‌کریپشن‌های موفق قبلی دست‌نخورده مانده‌اند و لینک‌های زیر همچنان همان نسخهٔ قبلی را نشان می‌دهند.</div>"
            f'<div class="warn en">The latest run failed (<code>{err}</code>). Previous good '
            "subscriptions were left untouched; the links below still serve the last good copy.</div>"
        )

    cards_html = []
    for v in variants:
        cards_html.append(f"""
      <article class="card">
        <h3>{_e(v['title_fa'])}</h3>
        <div class="en">{_e(v['title_en'])}</div>
        <p>{_e(v['desc_fa'])}</p>
        <div class="copy-row">
          <span class="tag">sing-box</span>
          <code dir="ltr">{_e(v['singbox_url'])}</code>
          <button class="copy-btn" data-copy="{_e(v['singbox_url'])}">کپی</button>
        </div>
        <div class="copy-row">
          <span class="tag">Clash / mihomo</span>
          <code dir="ltr">{_e(v['clash_url'])}</code>
          <button class="copy-btn" data-copy="{_e(v['clash_url'])}">کپی</button>
        </div>
      </article>""")
    cards = "".join(cards_html)

    if endpoints:
        rows = []
        for ep in endpoints:
            rows.append(
                "        <tr>"
                f'<td><span class="flag">{flag_emoji(ep.get("cc", ""))}</span>{_e(ep.get("country", ep.get("cc", "")))}'
                f' <span style="color:var(--dim);font-size:.78rem">{_e(ep.get("city", ""))}</span></td>'
                f'<td class="ltr">{_e(ep.get("ip", ""))}:{_e(ep.get("port", 2408))}</td>'
                f'<td class="ltr">{_e(ep.get("exit_ip", ""))}</td>'
                f'<td class="ltr">{_e(ep.get("colo", ""))}</td>'
                f'<td class="ping">{_ms(ep.get("latency_ms"))}</td>'
                "</tr>"
            )
        nodes_html = (
            '<div class="table-wrap"><table><thead><tr>'
            "<th>کشور / شهر</th><th>اندپوینت (ورود)</th><th>IP خروج</th><th>کولو</th><th>پینگ پروب</th>"
            "</tr></thead><tbody>" + "".join(rows) + "</tbody></table></div>"
        )
    else:
        nodes_html = (
            '<div class="table-wrap"><table><tbody><tr><td style="padding:22px;color:var(--dim)">'
            "هنوز اندپوینت تأییدشده‌ای منتشر نشده است. / No verified endpoint has been published yet."
            "</td></tr></tbody></table></div>"
        )

    scan_line = (
        f"{_e(scan.get('candidates', 0))} IP اسکن شد · {_e(checked)} پاسخ TLS سالم · "
        f"{_e(verify.get('tested', 0))} تونل واقعی تست شد · {_e(verify.get('alive', 0))} سالم ماند"
    )

    return f"""<!doctype html>
<html lang="fa" dir="rtl">
<head>
<meta charset="utf-8">
<meta name="viewport" content="width=device-width,initial-scale=1">
<title>The Lobby | لابی — ساب‌کریپشن تمیز WARP</title>
<meta name="description" content="Clean, tunnel-tested Cloudflare WARP subscriptions with country flags, Iranian streaming split and YouTube ad blocking. Auto-refreshed every hour.">
<style>{CSS}</style>
</head>
<body>
<main>
  <header class="hero">
    <div class="brand">The Lobby <span>|</span> لابی</div>
    <h1>اندپوینت‌های تمیز WARP؛ هر ساعت اسکن، تست و تازه‌سازی</h1>
    <p class="lead">این مخزن خودش کانفیگ می‌سازد: آدرس‌های تمیز کلاودفلر را پیدا می‌کند، هر کدام را از داخل یک تونل واقعی WireGuard تست می‌کند و فقط آن‌هایی را که جواب می‌دهند، با پرچم کشور و برند «The Lobby | لابی» منتشر می‌کند.</p>
    <p class="lead en">This repo generates its own configs: it scans Cloudflare edge IPs, opens a real WireGuard tunnel to each candidate, probes <code>generate_204</code> through it, and publishes only the ones that answer — labelled with the flag of the colo they actually reached.</p>
    <div class="chips">
      <div class="chip">تازه‌سازی خودکار: <b>هر ساعت</b></div>
      <div class="chip">تست واقعی ترافیک: <b>بله</b></div>
      <div class="chip">فرمت‌ها: <b>sing-box · mihomo · Clash</b></div>
      <div class="chip">لوکیشن رانر: <b>{_e(runner_loc)}</b></div>
    </div>
    {warn_html}
  </header>

  <section class="stats">
    <div class="stat"><div class="k">اندپوینت زنده</div><div class="v">{_e(published.get('count', 0))}</div></div>
    <div class="stat"><div class="k">کشور</div><div class="v">{country_count} <small>{country_flags}</small></div></div>
    <div class="stat"><div class="k">بهترین پینگ پروب</div><div class="v">{min_ping}</div></div>
    <div class="stat"><div class="k">آخرین به‌روزرسانی (تهران)</div><div class="v" style="font-size:1.02rem">{_e(updated)}</div></div>
  </section>
  <p class="sub" style="margin-top:12px">{scan_line} · UTC {_e(updated_utc)}</p>

  <section id="subs">
    <h2>ساب‌کریپشن‌ها <small>Subscriptions</small></h2>
    <p class="sub">هر ساب دو نسخه دارد: JSON برای sing-box (و کلاینت‌های سازگار) و YAML برای mihomo / Clash Meta. لینک را کپی کنید و در برنامه اضافه کنید؛ با هر بار به‌روزرسانی ساب، نسخهٔ تازه جای قبلی را می‌گیرد.</p>
    <div class="cards">{cards}
    </div>
  </section>

  <section id="nodes">
    <h2>اندپوینت‌های تأییدشده <small>Verified endpoints</small></h2>
    <p class="sub">هر ردیف در همین اجرا از داخل تونل عبور کرده است؛ پینگ، زمان پروب <code>generate_204</code> از داخل تونل است.</p>
    {nodes_html}
  </section>

  <section id="how">
    <h2>چطور استفاده کنم؟ <small>How to use</small></h2>
    <div class="steps">
      <div class="step"><b><span class="n">۱</span>در درفش</b>لینک ساب را در بخش ساب‌کریپشن‌ها اضافه کنید. درفش خودش فرمت را تشخیص می‌دهد و موتور مناسب (mihomo یا sing-box) را انتخاب می‌کند.</div>
      <div class="step"><b><span class="n">۲</span>در sing-box</b>فایل <code>*.singbox.json</code> را مستقیم به‌عنوان کانفیگ بارگذاری کنید؛ اندپوینت‌ها با گروه <code>AUTO</code> (سریع‌ترین) و <code>PROXY</code> (انتخاب دستی) آماده‌اند.</div>
      <div class="step"><b><span class="n">۳</span>در mihomo / Clash</b>آدرس <code>*.clash.yaml</code> را به‌عنوان Provider یا کانفیگ کامل وارد کنید؛ پورت محلی <code>7890</code> است.</div>
      <div class="step"><b><span class="n">۴</span>کدام نسخه؟</b>اگر فیلیمو، نماوا یا گپ‌فیلم تماشا می‌کنید نسخهٔ «پخش ایرانی مستقیم» را بردارید؛ برای یوتیوب کم‌تبلیغ نسخهٔ «بدون تبلیغ»؛ برای هر دو، «ترکیبی».</div>
    </div>
  </section>

  <section id="limits">
    <h2>محدودیت‌ها را صادقانه بگویم <small>Honest limits</small></h2>
    <div class="limits">
      <p>WARP از نوع anycast است: خروجی همیشه نزدیک‌ترین دیتاسنتر کلاودفلر به دستگاهی است که تست را انجام می‌دهد. رانر رایگان گیت‌هاب که این ورک‌فلو روی آن اجرا می‌شود در کشور <b>{_e(runner_loc)}</b> است، پس امروز خروجی‌ها از کولوهای همان کشورند و برچسب هر کانفیگ از کولویی می‌آید که پروب واقعاً به آن رسیده است — هیچ کشوری الکی برچسب نمی‌خورد. اگر همین مخزن را فورک کنید و ورک‌فلو را روی رانر یا سرور دیگری اجرا کنید، همان کشورها اسکن و برچسب‌گذاری می‌شوند (نسخهٔ خودمیزبان).</p>
      <p>کلاودفلر در ایران دیتاسنتر ندارد، پس «خروج ایران» با WARP ممکن نیست. برای همین نسخهٔ «پخش ایرانی مستقیم» به‌جای تونل ایران، دامنه‌های فیلیمو، نماوا و گپ‌فیلم را از بیرون تونل (DIRECT) مسیریابی می‌کند تا با اینترنت خود کاربر و IP ایرانی باز شوند؛ بقیهٔ ترافیک از WARP می‌رود. خروج واقعی از ایران فقط با سرور ایرانی ممکن است.</p>
      <p>نسخهٔ «یوتیوب بدون تبلیغ» فقط دامنه‌های تبلیغاتی گوگل و یوتیوب را در سطح DNS می‌بندد (مثل doubleclick.net و googlesyndication.com). بخشی از تبلیغ‌های یوتیوب از خود سرورهای یوتیوب و در سمت سرور تزریق می‌شوند و با DNS حذف نمی‌شوند.</p>
      <p class="en">WARP is anycast: the exit is Cloudflare's data center nearest to the machine running the workflow. GitHub's hosted runner is in <b>{_e(runner_loc)}</b>, so today's exits are colos in that country and each flag is derived from the colo the probe really reached. Fork the repo and run the workflow from a runner elsewhere to publish that country. Cloudflare has no edge in Iran, so the Iran variant keeps Filimo, Namava and Gap Film direct instead of routing them through an Iranian exit. The YouTube variant blocks third-party ad hosts at DNS level; server-side ads are not removed.</p>
    </div>
  </section>

  <footer>
    ساخته‌شده با <span class="heart">❤️</span> — The Lobby | لابی<br>
    <a href="{_e(REPO)}" dir="ltr">github.com/miravyndev/lobby-warp</a> ·
    <a href="{_e(PAGES_URL)}" dir="ltr">Pages</a> ·
    <a href="{_e(RAW_BASE)}/sub/status.json" dir="ltr">status.json</a>
  </footer>
</main>
<script>
document.querySelectorAll('.copy-btn').forEach(function(btn){{
  btn.addEventListener('click', function(){{
    var text = btn.getAttribute('data-copy');
    var done = function(){{ btn.textContent = 'کپی شد ✓'; setTimeout(function(){{ btn.textContent = 'کپی'; }}, 1600); }};
    if (navigator.clipboard && navigator.clipboard.writeText) {{
      navigator.clipboard.writeText(text).then(done).catch(function(){{ fallback(); }});
    }} else {{ fallback(); }}
    function fallback(){{
      var t = document.createElement('textarea'); t.value = text; document.body.appendChild(t);
      t.select(); try {{ document.execCommand('copy'); done(); }} catch(e) {{}} document.body.removeChild(t);
    }}
  }});
}});
</script>
</body>
</html>
"""

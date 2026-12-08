#!/usr/bin/env python3
"""Writes about/, privacy/, contact/, 404.html and favicon.svg from site.config.json.
Run once after editing the "about" texts in site.config.json:  python tools/make_pages.py && python tools/sitekit.py build
og.png is generated on the owner's machine (needs Pillow) and committed; it is not regenerated in CI."""
import json, os, html, sys
ROOT = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
cfg = json.load(open(os.path.join(ROOT, "site.config.json"), encoding="utf-8"))
E = lambda s: html.escape(str(s), quote=True)
accent = cfg.get("theme_color", "#1f4e8c")

def shell(title, h1, body):
    return f"""<!doctype html>
<html lang="en"><head><meta charset="utf-8"><meta name="viewport" content="width=device-width,initial-scale=1">
<meta name="color-scheme" content="light dark">
<title>{E(title)}</title>
<style>
:root{{--bg:#f6f7f9;--card:#fff;--ink:#16202c;--mut:#5a6676;--line:#dde2ea;--acc:{accent}}}
@media(prefers-color-scheme:dark){{:root{{--bg:#10151c;--card:#18202a;--ink:#e9eef4;--mut:#9eabba;--line:#2b3644;--acc:#8fb6ff}}}}
*{{box-sizing:border-box}}body{{margin:0;background:var(--bg);color:var(--ink);font:16px/1.65 system-ui,-apple-system,"Segoe UI",Roboto,sans-serif}}
header.top{{max-width:820px;margin:0 auto;padding:20px 18px 0}}header.top a.brand{{color:var(--ink);font-weight:800;text-decoration:none;font-size:18px}}
main{{max-width:820px;margin:0 auto;padding:8px 18px 20px}}h1{{font-size:clamp(28px,5vw,40px);line-height:1.15;margin:18px 0 10px}}h2{{font-size:21px;margin:28px 0 6px}}
a{{color:var(--acc)}}.card{{background:var(--card);border:1px solid var(--line);border-radius:14px;padding:16px 18px;margin:14px 0}}p,li{{color:var(--ink)}}.mut{{color:var(--mut)}}
.btn{{display:inline-block;background:var(--acc);color:#fff;text-decoration:none;font-weight:700;border-radius:10px;padding:11px 18px;min-height:44px}}
@media(prefers-color-scheme:dark){{.btn{{color:#0b1220}}}}
</style>
</head><body>
<header class="top"><a class="brand" href="/">{E(cfg["name"])}</a></header>
<main>
<h1>{E(h1)}</h1>
{body}
</main>
</body></html>
"""

name, pub, mail = cfg["name"], cfg.get("publisher", ""), cfg.get("contact_email", "")
src_items = "".join(f'<li><a href="{E(s["url"])}" rel="noopener">{E(s["name"])}</a>{(" — " + E(s["note"])) if s.get("note") else ""}</li>' for s in cfg.get("sources", []))
about_paras = "".join(f"<p>{p}</p>" for p in cfg.get("about_paras", []))
about = shell(f"About | {name}", f"About {name}", f"""
{about_paras}
<h2>Where the data comes from</h2>
<ul>{src_items}</ul>
<p class="mut">{E(cfg.get("update_note",""))}</p>
<h2>Accuracy and corrections</h2>
<p>We show figures as the official sources publish them and never add made-up numbers. Sources can revise their data, so always confirm anything important with the original source linked above. {E(cfg.get("disclaimer",""))}</p>
<p>Spotted a mistake? <a href="/contact/">Tell us</a> and we will fix it.</p>
<h2>Who runs this site</h2>
<p>{E(name)} is published by {E(pub)}. It is free to use, needs no account, and is supported by advertising.</p>
""")

privacy = shell(f"Privacy Policy | {name}", "Privacy Policy", f"""
<p class="mut">Last updated {E(cfg.get("legal_date","2026-12-08"))}</p>
<p>This policy explains what information {E(name)} ("we") collects when you use this website, published by {E(pub)}.</p>
<h2>No accounts, no forms that store your data</h2>
<p>You can use every part of this site without signing up. We do not ask for your name, address or payment details, and we do not sell personal information.</p>
{cfg.get("privacy_extra","")}
<h2>Analytics</h2>
<p>We use Google Analytics 4 to count visits and see which pages are useful. Google Analytics sets cookies and collects information such as pages viewed, approximate location (city level), device and browser type, and how you arrived. We use these reports only in aggregate. Learn more at <a href="https://policies.google.com/technologies/partner-sites" rel="noopener">How Google uses information from sites that use its services</a>. You can opt out with the <a href="https://tools.google.com/dlpage/gaoptout" rel="noopener">Google Analytics opt-out browser add-on</a>.</p>
<h2>Advertising</h2>
<p>This site may show ads served by Google AdSense. Third-party vendors, including Google, use cookies to serve ads based on your prior visits to this and other websites. Google's use of advertising cookies enables it and its partners to serve ads to you based on your visits to this site and/or other sites on the internet. You can opt out of personalized advertising at <a href="https://adssettings.google.com" rel="noopener">Google Ads Settings</a> or at <a href="https://www.aboutads.info/choices/" rel="noopener">aboutads.info</a>. Where the law requires it (for example in the EEA, the UK and Switzerland), ads are shown only after you make a consent choice through a Google-certified consent message.</p>
<h2>Data from other services</h2>
<p>{E(cfg.get("privacy_thirdparty","Some figures on this site are loaded from public data services listed on our About page. Those requests do not include personal information beyond what any web request carries, such as your IP address."))}</p>
<h2>Your choices and rights</h2>
<p>You can block or delete cookies in your browser settings. Depending on where you live (for example California, under the CCPA/CPRA), you may have the right to know, delete or opt out of the sale or sharing of personal information. We do not sell personal information. To make a request, email us at the address below.</p>
<h2>Children</h2>
<p>This site is intended for a general audience and is not directed to children under 13.</p>
<h2>Changes</h2>
<p>If this policy changes, we will update the date at the top of this page.</p>
<h2>Contact</h2>
<p>Questions about privacy: <a href="mailto:{E(mail)}?subject={E(name)}%20privacy">{E(mail)}</a></p>
""")

contact = shell(f"Contact | {name}", f"Contact {name}", f"""
<p>Questions, corrections, data suggestions or advertising inquiries are welcome. Email is the fastest way to reach us.</p>
<div class="card"><p><b>Email:</b> <a href="mailto:{E(mail)}?subject={E(name)}">{E(mail)}</a></p>
<p><a class="btn" href="mailto:{E(mail)}?subject={E(name)}">Send us an email</a></p></div>
<p class="mut">Please include the page and the item you are writing about. We usually reply within two business days. {E(cfg.get("contact_note",""))}</p>
<p class="mut">Published by {E(pub)}.</p>
""")

notfound = shell(f"Page not found | {name}", "Page not found", '<p>That page does not exist. <a href="/">Go to the home page</a>.</p>')

for rel, txt in [("about/index.html", about), ("privacy/index.html", privacy), ("contact/index.html", contact), ("404.html", notfound)]:
    p = os.path.join(ROOT, rel); os.makedirs(os.path.dirname(p) or ROOT, exist_ok=True)
    open(p, "w", encoding="utf-8").write(txt)

ini = E(cfg.get("favicon_text", cfg["name"][:1]))
open(os.path.join(ROOT, "favicon.svg"), "w").write(
    f'<svg xmlns="http://www.w3.org/2000/svg" viewBox="0 0 64 64"><rect width="64" height="64" rx="14" fill="{E(accent)}"/>'
    f'<text x="32" y="43" font-family="Arial,Helvetica,sans-serif" font-size="{30 if len(ini)<=2 else 22}" font-weight="700" fill="#fff" text-anchor="middle">{ini}</text></svg>')

if "--og" in sys.argv:
    from PIL import Image, ImageDraw, ImageFont
    W, H = 1200, 630
    im = Image.new("RGB", (W, H), accent)
    d = ImageDraw.Draw(im)
    fb = "/usr/share/fonts/truetype/dejavu/DejaVuSans-Bold.ttf"; fr = "/usr/share/fonts/truetype/dejavu/DejaVuSans.ttf"
    def wrap(text, font, width):
        words, lines, cur = text.split(), [], ""
        for w in words:
            t = (cur + " " + w).strip()
            if d.textlength(t, font=font) <= width: cur = t
            else: lines.append(cur); cur = w
        lines.append(cur); return lines
    f1 = ImageFont.truetype(fb, 68); f2 = ImageFont.truetype(fr, 34)
    y = 150
    for ln in wrap(cfg["name"], f1, 1040): d.text((80, y), ln, font=f1, fill="#ffffff"); y += 84
    y += 20
    for ln in wrap(cfg.get("og_tagline", ""), f2, 1040)[:3]: d.text((80, y), ln, font=f2, fill="#e6edf7"); y += 46
    d.text((80, H - 90), cfg["site_url"].replace("https://", ""), font=f2, fill="#ffffff")
    im.save(os.path.join(ROOT, "og.png"), optimize=True)
print("pages written")

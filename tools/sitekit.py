#!/usr/bin/env python3
"""sitekit: applies site.config.json to the site files (in place, idempotent) and builds ./dist for Cloudflare Pages.

Usage:  python tools/sitekit.py build      # apply config + write dist/
        python tools/sitekit.py check      # print what is configured (no secrets exist in this repo)

Everything Daniel may need to change lives in site.config.json:
  adsense_client   "ca-pub-XXXXXXXXXXXXXXXX" placeholder = ads OFF. Paste the real ID (ca-pub- + 16 digits) = ads ON.
  adsense_slots    optional display-unit slot IDs per marked slot; empty = slot stays hidden (Auto ads still work).
  site_url         change when a custom domain is connected; canonicals, sitemap, robots, OG and JSON-LD follow.
  ga4_id           Google Analytics 4 measurement ID ("" = no analytics tag).
"""
import json, os, re, shutil, sys, datetime, html

ROOT = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
CFG_PATH = os.path.join(ROOT, "site.config.json")
PAGES = ["index.html", "about/index.html", "privacy/index.html", "contact/index.html", "404.html"]
DIST_SKIP = {".git", ".github", "tools", "dist", "node_modules", "README.md", "site.config.json", "data", ".gitignore", "OWNER_NOTES.md", ".wrangler"}
EXTRA_DESC = {}  # rel -> meta description for generated entity pages (tools/entity_pages.py)
PUB_RE = re.compile(r"^ca-pub-\d{16}$")


def load_cfg():
    with open(CFG_PATH, encoding="utf-8") as f:
        return json.load(f)


def ads_on(cfg):
    return bool(PUB_RE.match(cfg.get("adsense_client", "").strip()))


def esc(s):
    return html.escape(str(s), quote=True)


def replace_region(text, name, content):
    """Replace <!--SITEKIT:NAME:START-->...<!--SITEKIT:NAME:END--> (inserted on first run)."""
    start, end = f"<!--SITEKIT:{name}:START-->", f"<!--SITEKIT:{name}:END-->"
    block = start + content + end
    if start in text and end in text:
        a = text.index(start); b = text.index(end) + len(end)
        return text[:a] + block + text[b:]
    return None


def head_block(cfg, page, title, desc):
    url = cfg["site_url"].rstrip("/") + "/" + ("" if page == "index.html" else page.replace("index.html", ""))
    if page == "404.html":
        url = None
    out = ["\n"]
    _host = cfg["site_url"].split("//", 1)[-1].split("/", 1)[0]
    if not _host.endswith(".pages.dev"):
        # Old *.pages.dev address: send visitors to the custom domain (Pages has no free host-level 301 without Functions).
        out.append('<script>/*domain-move*/if(/\\.pages\\.dev$/.test(location.hostname))location.replace("https://%s"+location.pathname+location.search+location.hash)</script>\n' % _host)
    out.append(f'<meta name="description" content="{esc(desc)}">\n')
    if url:
        out.append(f'<link rel="canonical" href="{esc(url)}">\n')
    out.append('<meta name="robots" content="%s">\n' % ("noindex" if page == "404.html" else "index,follow,max-image-preview:large"))
    out.append(f'<meta property="og:type" content="website">\n<meta property="og:site_name" content="{esc(cfg["name"])}">\n')
    out.append(f'<meta property="og:title" content="{esc(title)}">\n<meta property="og:description" content="{esc(desc)}">\n')
    if url:
        out.append(f'<meta property="og:url" content="{esc(url)}">\n')
    out.append(f'<meta property="og:image" content="{esc(cfg["site_url"].rstrip("/"))}/og.png">\n')
    out.append('<meta name="twitter:card" content="summary_large_image">\n')
    out.append(f'<meta name="twitter:title" content="{esc(title)}">\n<meta name="twitter:description" content="{esc(desc)}">\n')
    if cfg.get("theme_color"):
        out.append(f'<meta name="theme-color" content="{esc(cfg["theme_color"])}">\n')
    out.append('<link rel="icon" href="/favicon.svg" type="image/svg+xml">\n')
    if page == "index.html":
        ld = [
            {"@context": "https://schema.org", "@type": "WebSite", "name": cfg["name"], "url": cfg["site_url"].rstrip("/") + "/",
             "description": desc, "inLanguage": "en-US",
             "publisher": {"@type": "Organization", "name": cfg.get("publisher", ""), "email": cfg.get("contact_email", "")}},
        ]
        main = {"@context": "https://schema.org", "@type": cfg.get("jsonld_type", "WebApplication"), "name": cfg["name"],
                "url": cfg["site_url"].rstrip("/") + "/", "description": desc}
        if main["@type"] == "WebApplication":
            main.update({"applicationCategory": cfg.get("app_category", "ReferenceApplication"), "operatingSystem": "Any",
                         "offers": {"@type": "Offer", "price": "0", "priceCurrency": "USD"}})
        if main["@type"] == "Dataset":
            main.update({"isAccessibleForFree": True, "creator": {"@type": "Organization", "name": cfg.get("publisher", "")}})
            if cfg.get("dataset_license"):
                main["license"] = cfg["dataset_license"]
        if cfg.get("data_date"):
            main["dateModified"] = cfg["data_date"]
        if cfg.get("sources"):
            main["isBasedOn"] = [s["url"] for s in cfg["sources"] if s.get("url")]
        ld.append(main)
        if cfg.get("faq"):
            ld.append({"@context": "https://schema.org", "@type": "FAQPage", "mainEntity": [
                {"@type": "Question", "name": q, "acceptedAnswer": {"@type": "Answer", "text": a}} for q, a in cfg["faq"]]})
        for obj in ld:
            out.append('<script type="application/ld+json">' + json.dumps(obj, ensure_ascii=False).replace("</", "<\\/") + "</script>\n")
    ga = cfg.get("ga4_id", "").strip()
    if ga:
        out.append(f'<script async src="https://www.googletagmanager.com/gtag/js?id={esc(ga)}"></script>\n'
                   f"<script>window.dataLayer=window.dataLayer||[];function gtag(){{dataLayer.push(arguments);}}gtag('js',new Date());gtag('config','{esc(ga)}');</script>\n")
    if ads_on(cfg):
        pub = cfg["adsense_client"].strip()
        out.append(f'<meta name="google-adsense-account" content="{esc(pub)}">\n'
                   f'<script async src="https://pagead2.googlesyndication.com/pagead/js/adsbygoogle.js?client={esc(pub)}" crossorigin="anonymous"></script>\n')
    else:
        out.append('<!-- AdSense is OFF: paste your publisher ID (ca-pub-...) into "adsense_client" in site.config.json and the build adds the AdSense script here. -->\n')
    out.append(SK_CSS)
    return "".join(out)


SK_CSS = """<style>
.sk-foot{max-width:1120px;margin:28px auto 0;padding:18px 16px 40px;border-top:1px solid rgba(127,127,127,.35);font:14px/1.6 system-ui,-apple-system,"Segoe UI",sans-serif;color:inherit;opacity:.92}
.sk-foot nav{display:flex;flex-wrap:wrap;gap:6px 18px;margin-bottom:6px}.sk-foot a{color:inherit;font-weight:600;text-decoration:underline;text-underline-offset:3px;padding:6px 0;display:inline-block}
.sk-foot p{margin:4px 0;font-size:13px;opacity:.85}
.sk-ad{max-width:1120px;margin:18px auto;padding:0 16px;min-height:0}.sk-ad[hidden]{display:none!important}.sk-ad-label{font:11px/1.4 system-ui,sans-serif;letter-spacing:.08em;text-transform:uppercase;opacity:.6;margin-bottom:4px}
.sk-note{max-width:1120px;margin:14px auto;padding:12px 16px;border-radius:12px;border:1px solid rgba(127,127,127,.35);font:14px/1.55 system-ui,-apple-system,"Segoe UI",sans-serif}
</style>
"""


def ad_slot(cfg, name):
    slot_id = (cfg.get("adsense_slots") or {}).get(name, "").strip()
    note = f'<!-- AdSense slot "{name}": hidden until adsense_client in site.config.json is a real ca-pub ID AND adsense_slots.{name} has a display-unit slot ID. -->'
    if ads_on(cfg) and slot_id:
        pub = cfg["adsense_client"].strip()
        return (note + f'<div class="sk-ad" data-ad-slot-name="{esc(name)}"><div class="sk-ad-label">Advertisement</div>'
                f'<ins class="adsbygoogle" style="display:block" data-ad-client="{esc(pub)}" data-ad-slot="{esc(slot_id)}" data-ad-format="auto" data-full-width-responsive="true"></ins>'
                '<script>(adsbygoogle=window.adsbygoogle||[]).push({});</script></div>')
    return note + f'<div class="sk-ad" data-ad-slot-name="{esc(name)}" hidden aria-hidden="true"></div>'


def foot_block(cfg):
    year = datetime.date.today().year
    links = [("/", "Home"), ("/about/", "About"), ("/privacy/", "Privacy"), ("/contact/", "Contact")]
    nav = "".join(f'<a href="{h}">{t}</a>' for h, t in links)
    return (f'<footer class="sk-foot" aria-label="Site links"><nav>{nav}</nav>'
            f'<p>&copy; {year} {esc(cfg.get("publisher",""))}. {esc(cfg.get("footer_note",""))}</p></footer>' + RECALC_SHIM)


# Makes every calculator/filter recalculate for autofilled and browser-restored values too:
# a "change" without a preceding "input" (some autofill paths) is replayed as "input", and values the browser
# restores on reload/back (no events at all) are replayed once after load.
RECALC_SHIM = ("""<script>(function(){var F='__skv';function sync(t){try{t[F]=t.value}catch(e){}}
document.addEventListener('input',function(e){sync(e.target)},true);
document.addEventListener('change',function(e){var t=e.target;if(!t||t.tagName==='SELECT'||!('value' in t))return;if(t[F]!==t.value){sync(t);t.dispatchEvent(new Event('input',{bubbles:true}))}},true);
function replay(){var els=document.querySelectorAll('input,select,textarea');for(var i=0;i<els.length;i++){var t=els[i],d=false;
if(t.type==='checkbox'||t.type==='radio'){d=t.checked!==t.defaultChecked}else if(t.tagName==='SELECT'){for(var j=0;j<t.options.length;j++){if(t.options[j].selected!==t.options[j].defaultSelected){d=true;break}}}else if(t.type!=='hidden'&&t.type!=='file'){d=t.value!==t.defaultValue}
if(d){sync(t);t.dispatchEvent(new Event('input',{bubbles:true}));t.dispatchEvent(new Event('change',{bubbles:true}))}}}
window.addEventListener('pageshow',function(){setTimeout(replay,0)});})();</script>""")


def page_title(text):
    m = re.search(r"<title>(.*?)</title>", text, re.S)
    return html.unescape(m.group(1).strip()) if m else ""


def apply_page(cfg, rel):
    path = os.path.join(ROOT, rel)
    if not os.path.exists(path):
        return False
    with open(path, encoding="utf-8") as f:
        text = f.read()
    orig = text
    title = page_title(text)
    desc = cfg["description"] if rel == "index.html" else cfg.get("page_desc", {}).get(rel, cfg["description"])
    desc = EXTRA_DESC.get(rel, desc)
    # drop a stray original description meta outside our region (we write our own)
    if "<!--SITEKIT:HEAD:START-->" not in text:
        text = re.sub(r'<meta\s+name="description"[^>]*>\s*', "", text, count=1)
        text = re.sub(r'<link\s+rel="icon"\s+href="data:,">', "", text)
        text = text.replace("</head>", "<!--SITEKIT:HEAD:START--><!--SITEKIT:HEAD:END-->\n</head>", 1)
    text = replace_region(text, "HEAD", head_block(cfg, rel, title, desc))
    if "<!--SITEKIT:FOOT:START-->" not in text:
        i = text.rfind("</body>")
        text = text[:i] + "<!--SITEKIT:FOOT:START--><!--SITEKIT:FOOT:END-->\n" + text[i:]
    text = replace_region(text, "FOOT", foot_block(cfg))
    # ad slots
    for m in list(re.finditer(r"<!--SITEKIT:AD-(\w+):START-->", text)):
        pass
    names = re.findall(r"<!--SITEKIT:AD-(\w+):START-->", text)
    for n in names:
        text = replace_region(text, "AD-" + n, ad_slot(cfg, n))
    if text != orig:
        with open(path, "w", encoding="utf-8") as f:
            f.write(text)
    return True


def write(rel, content):
    path = os.path.join(ROOT, rel)
    os.makedirs(os.path.dirname(path) or ROOT, exist_ok=True)
    old = open(path, encoding="utf-8").read() if os.path.exists(path) else None
    if old != content:
        with open(path, "w", encoding="utf-8") as f:
            f.write(content)


def static_files(cfg, extra=()):
    base = cfg["site_url"].rstrip("/")
    write("robots.txt", f"User-agent: *\nAllow: /\n\nSitemap: {base}/sitemap.xml\n")
    data_date = cfg.get("data_date") or datetime.date.today().isoformat()
    legal_date = cfg.get("legal_date", "2026-12-08")
    urls = [("/", data_date, "daily" if cfg.get("changefreq") == "daily" else cfg.get("changefreq", "weekly"), "1.0"),
            ("/about/", legal_date, "monthly", "0.5"), ("/privacy/", legal_date, "yearly", "0.3"), ("/contact/", legal_date, "yearly", "0.3")]
    for rel, _d in extra:  # programmatic pages from tools/entity_pages.py
        urls.append(("/" + rel[:-len("index.html")], data_date, "monthly", "0.6"))
    sm = ['<?xml version="1.0" encoding="UTF-8"?>', '<urlset xmlns="http://www.sitemaps.org/schemas/sitemap/0.9">']
    for u, d, cf, p in urls:
        sm.append(f"  <url><loc>{base}{u}</loc><lastmod>{d}</lastmod><changefreq>{cf}</changefreq><priority>{p}</priority></url>")
    sm.append("</urlset>\n")
    write("sitemap.xml", "\n".join(sm))
    if ads_on(cfg):
        pub = cfg["adsense_client"].strip().replace("ca-", "", 1)
        write("ads.txt", f"google.com, {pub}, DIRECT, f08c47fec0942fa0\n")
    else:
        write("ads.txt", "# ads.txt placeholder. AdSense is not set up yet.\n# When adsense_client is set in site.config.json the build writes:\n# google.com, pub-XXXXXXXXXXXXXXXX, DIRECT, f08c47fec0942fa0\n")
    if cfg.get("indexnow_key"):
        write(cfg["indexnow_key"] + ".txt", cfg["indexnow_key"])
    # Search Console HTML-file verification (same token for every property of this Google account)
    write("googlea5fec50d95725a24.html", "google-site-verification: googlea5fec50d95725a24.html\n")
    write("_headers", "/*\n  X-Content-Type-Options: nosniff\n  Referrer-Policy: strict-origin-when-cross-origin\n  Permissions-Policy: interest-cohort=()\n\n/index.html\n  Cache-Control: public, max-age=300\n")


def build():
    cfg = load_cfg()
    extra = []
    try:  # pre-rendered entity pages + home-page default answer; regenerated from the current DATA on every build
        sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
        import entity_pages
        extra = entity_pages.generate(ROOT, cfg)
        EXTRA_DESC.update(dict(extra))
    except ImportError:
        pass
    static_files(cfg, extra)
    for rel in PAGES + [r for r, _d in extra]:
        apply_page(cfg, rel)
    dist = os.path.join(ROOT, "dist")
    if os.path.isdir(dist):
        shutil.rmtree(dist)
    os.makedirs(dist)
    for name in os.listdir(ROOT):
        if name in DIST_SKIP or name.startswith("."):
            continue
        src = os.path.join(ROOT, name)
        if os.path.isdir(src):
            shutil.copytree(src, os.path.join(dist, name))
        else:
            shutil.copy2(src, os.path.join(dist, name))
    open(os.path.join(dist, "_routes.json"), "w").write('{"version":1,"include":["/"],"exclude":[]}')  # Functions (old-address 301) run only for "/"
    print(f"built dist/ for {cfg['site_url']}  ads={'ON' if ads_on(cfg) else 'OFF (placeholder)'}  ga4={cfg.get('ga4_id') or 'none'}")


if __name__ == "__main__":
    cmd = sys.argv[1] if len(sys.argv) > 1 else "build"
    if cmd == "build":
        build()
    elif cmd == "check":
        c = load_cfg()
        print(json.dumps({"site_url": c["site_url"], "ads_on": ads_on(c), "ga4_id": c.get("ga4_id"), "slots": c.get("adsense_slots")}, indent=1))
    else:
        print(__doc__)

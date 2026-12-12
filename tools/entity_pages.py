#!/usr/bin/env python3
"""Programmatic, pre-rendered pages for Gas Prices by State (Dec 12, 2026), run by tools/sitekit.py build on every scheduled refresh.
Reads the EIA and STDATA blocks that tools/update_data.py bakes into index.html (EIA only, public domain), writes gas-prices/ (hub, 51 states,
EIA regions, EIA cities, grade rankings) and pre-renders the home page's stat cards, state list and tables into static HTML."""
import json, os, re, shutil, html, datetime
E = lambda s: html.escape(str(s), quote=True)
SC = "<" + "/script>"

def slug(s):
    s = str(s).lower().replace("&", " and ").replace("'", "").replace("\u2019", "").replace(".", "")
    return re.sub(r"[^a-z0-9]+", "-", s).strip("-")

CSS = """<style>:root{--bg:#f6f7f9;--card:#fff;--ink:#16202c;--mut:#5a6676;--line:#dde2ea;--acc:#1f4e8c}@media(prefers-color-scheme:dark){:root{--bg:#10151c;--card:#18202a;--ink:#e9eef4;--mut:#9eabba;--line:#2b3644;--acc:#8fb6ff}}
*{box-sizing:border-box}body{margin:0;background:var(--bg);color:var(--ink);font:16px/1.6 system-ui,-apple-system,"Segoe UI",Roboto,sans-serif}header.top,main{max-width:900px;margin:0 auto;padding:16px 18px 0}header.top a{color:var(--ink);font-weight:800;text-decoration:none;font-size:18px}
h1{font-size:clamp(26px,4.5vw,38px);line-height:1.15;margin:14px 0 8px}h2{font-size:20px;margin:26px 0 8px}h3{font-size:16px;margin:16px 0 4px}a{color:var(--acc)}.card{background:var(--card);border:1px solid var(--line);border-radius:14px;padding:16px 18px;margin:14px 0}
.big{font-size:clamp(30px,6vw,44px);font-weight:800;margin:4px 0}.mut{color:var(--mut)}.crumb{font-size:14px;color:var(--mut)}table{width:100%;border-collapse:collapse}th,td{text-align:left;padding:7px 8px;border-bottom:1px solid var(--line);font-size:14px}.tw{overflow-x:auto}
.grid{display:grid;grid-template-columns:repeat(auto-fit,minmax(190px,1fr));gap:10px}.st{background:var(--bg);border-radius:12px;padding:10px 12px}.st b{display:block;font-size:20px}.links a{display:inline-block;margin:0 12px 6px 0}.btn{display:inline-block;background:var(--acc);color:#fff;text-decoration:none;font-weight:700;border-radius:10px;padding:10px 16px}@media(prefers-color-scheme:dark){.btn{color:#0b1220}}</style>"""

def page(site, title, body, ld, head_extra=""):
    lds = "".join('<script type="application/ld+json">' + json.dumps(x, ensure_ascii=False).replace("</", "<\\/") + SC for x in ld)
    return ('<!doctype html>\n<html lang="en"><head><meta charset="utf-8"><meta name="viewport" content="width=device-width,initial-scale=1">\n<meta name="color-scheme" content="light dark">\n'
            "<title>" + E(title) + "</title>\n" + CSS + lds + head_extra + '\n</head><body>\n<header class="top"><a href="/">' + E(site) + "</a></header>\n<main>\n" + body + "\n</main>\n</body></html>\n")

def crumbs(base, items):
    return {"@context": "https://schema.org", "@type": "BreadcrumbList", "itemListElement": [{"@type": "ListItem", "position": i + 1, "name": n, "item": base + u} for i, (n, u) in enumerate(items)]}
def faqld(faq):
    return {"@context": "https://schema.org", "@type": "FAQPage", "mainEntity": [{"@type": "Question", "name": q, "acceptedAnswer": {"@type": "Answer", "text": a}} for q, a in faq]}
def faqhtml(faq): return "<h2>Questions</h2>" + "".join("<h3>" + E(q) + "</h3><p>" + E(a) + "</p>" for q, a in faq)
def table(hdr, rows): return '<div class="tw"><table><tr>' + "".join("<th>" + h + "</th>" for h in hdr) + "</tr>" + "".join("<tr>" + "".join("<td>" + c + "</td>" for c in r) + "</tr>" for r in rows) + "</table></div>"

class Out:
    def __init__(self, root): self.root, self.items = root, []
    def write(self, rel, content, desc):
        path = os.path.join(self.root, rel); os.makedirs(os.path.dirname(path), exist_ok=True)
        open(path, "w", encoding="utf-8").write(content); self.items.append((rel, desc))

def fill(h, id_, inner):
    pat = re.compile(r'(id="%s"[^>]*>)(?:<!--PR-->.*?<!--/PR-->)?' % id_, re.S)
    if not pat.search(h): raise SystemExit("prerender target missing: " + id_)
    return pat.sub(lambda m0: m0.group(1) + "<!--PR-->" + inner + "<!--/PR-->", h, count=1)

def block(h, anchor, inner):
    """Insert or refresh a static HTML block (<!--SEO:LINKS:START-->...END) just before anchor."""
    a, b = "<!--SEO:LINKS:START-->", "<!--SEO:LINKS:END-->"
    if a in h: i = h.index(a); j = h.index(b) + len(b); return h[:i] + a + inner + b + h[j:]
    if anchor not in h: raise SystemExit("links anchor missing: " + anchor)
    return h.replace(anchor, a + inner + b + "\n" + anchor, 1)


# ---------------- Gas Prices by State (EIA only) ----------------
def money3(x): return "\u2014" if x is None else "$%.3f" % x
def money2(x): return "$%.2f" % x
def chg(x, unit="\u00a2"):
    if x is None: return "\u2014"
    c = x * 100
    return ("\u25b2 +" if c > 0 else "\u25bc \u2212" if c < 0 else "") + "%.1f%s" % (abs(c), unit) if c else "unchanged"
def fd(s): return datetime.date.fromisoformat(s).strftime("%b %-d, %Y")

REG_CODE_NAME = [("New England", "New England"), ("Central Atlantic", "Central Atlantic"), ("Lower Atlantic", "Lower Atlantic"), ("Midwest", "Midwest (PADD 2)"),
                 ("Gulf Coast", "Gulf Coast (PADD 3)"), ("Rocky Mountain", "Rocky Mountain (PADD 4)"), ("West Coast", "West Coast (PADD 5)")]
ABBR = {"CA": "California", "WA": "Washington", "IL": "Illinois", "NY": "New York", "MA": "Massachusetts", "FL": "Florida", "TX": "Texas", "CO": "Colorado", "OH": "Ohio"}
GRADES = [("regular", 1, "Regular"), ("mid-grade", 2, "Mid-grade"), ("premium", 3, "Premium"), ("diesel", 4, "Diesel")]

def load(root):
    h = open(os.path.join(root, "index.html"), encoding="utf-8").read()
    eia = json.loads(re.search(r"var EIA = (\{.*?\});", h, re.S).group(1))
    st = json.loads(re.search(r"var STDATA = (\{.*?\});", h, re.S).group(1))
    return h, eia, st

def region_of(s):
    for lab in (s[5], s[6]):
        if "regional average" in lab:
            for k, name in REG_CODE_NAME:
                if lab.startswith(k): return name
    return "West Coast (PADD 5)" if s[0] == "California" else None

def generate(root, cfg):
    h, EIA, STD = load(root)
    base = cfg["site_url"].rstrip("/"); site = cfg["name"]; wk = fd(STD["week"]); us = EIA["us"]
    states = STD["states"]; regs = {r[0]: r for r in EIA["regions"]}; cities = EIA["cities"]
    src = "Source: U.S. Energy Information Administration (EIA), Gasoline and Diesel Fuel Update, weekly retail prices including taxes, week of %s (released %s; public domain). EIA publishes its own weekly price for 9 states; other states show their EIA regional average, as labeled." % (wk, fd(EIA["released"]))
    srcp = '<p class="mut" style="font-size:13px">' + E(src) + ' <a href="https://www.eia.gov/petroleum/gasdiesel/">EIA</a></p>'
    d = os.path.join(root, "gas-prices")
    if os.path.isdir(d): shutil.rmtree(d)
    out = Out(root); ss = {s[0]: slug(s[0]) for s in states}
    rank = {g: [x[0] for x in sorted(states, key=lambda s: s[i])] for g, i, _ in GRADES}
    by_reg = {}
    for s in states: by_reg.setdefault(region_of(s), []).append(s)
    def own(s, i): return (s[8] if i == 4 else s[7]) == 1
    def lab(s, i): return s[6] if i == 4 else s[5]
    # state pages
    for s in states:
        nm = s[0]; rg = region_of(s); R = regs.get(rg); r1 = rank["regular"].index(nm) + 1; rd = rank["diesel"].index(nm) + 1
        diff = s[1] - us[0]; ownr = own(s, 1)
        title = "%s Gas Prices: %s Regular, %s Diesel (EIA, Week of %s)" % (nm, money3(s[1]), money3(s[4]), wk)
        desc = "Average gas prices in %s for the week of %s: regular %s, mid-grade %s, premium %s, diesel %s per gallon (%s). Rank #%d of 51 for regular, %s the U.S. average." % (
            nm, wk, money3(s[1]), money3(s[2]), money3(s[3]), money3(s[4]), "EIA state series" if ownr else lab(s, 1).replace(" regional average", " EIA regional average"), r1, ("%.0f\u00a2 below" % (-diff * 100)) if diff < 0 else ("%.0f\u00a2 above" % (diff * 100)))
        faq = [("What is the average price of gas in %s?" % nm, "For the week of %s, regular gasoline averaged %s a gallon in %s%s, according to the EIA weekly retail survey. The U.S. average was %s." % (wk, money3(s[1]), nm, "" if ownr else " (EIA does not publish a separate %s price, so this is the %s)" % (nm, lab(s, 1)), money3(us[0]))),
               ("How much does diesel cost in %s?" % nm, "Diesel averaged %s a gallon in the week of %s (%s)." % (money3(s[4]), wk, lab(s, 4))),
               ("How much does it cost to fill up a tank in %s?" % nm, "At %s a gallon, a 12-gallon fill-up of regular costs about %s and a 15-gallon fill-up about %s." % (money3(s[1]), money2(s[1] * 12), money2(s[1] * 15)))]
        if R: faq.append(("Are gas prices going up or down in %s?" % nm, "In the %s region, regular gasoline changed %s on the week and %s versus a year ago (EIA, week of %s)." % (rg, chg(R[2]), chg(R[3]), wk)))
        grid = "".join('<div class="st">%s<b>%s</b><span class="mut">%s</span></div>' % (g, money3(s[i]), "EIA state price" if own(s, i) else "EIA regional average") for _, i, g in GRADES)
        peers = [x for x in by_reg.get(rg, []) if x[0] != nm]
        body = ('<p class="crumb"><a href="/gas-prices/">Gas prices by state</a> \u203a %s</p><h1>%s gas prices</h1>' % (E(nm), E(nm)) +
                '<div class="card"><p class="mut" style="margin:0">Average regular gasoline, week of %s (EIA)</p><p class="big">%s <span class="mut" style="font-size:18px">/ gal</span></p><p style="margin:0"><b>%s</b> vs the U.S. average of %s \u00b7 rank <b>#%d</b> of 51 (1 = cheapest)</p></div>' % (wk, money3(s[1]), ("%.1f\u00a2 below" % (-diff * 100)) if diff < 0 else ("%.1f\u00a2 above" % (diff * 100)), money3(us[0]), r1) +
                '<div class="grid">' + grid + "</div>" +
                "<p>%s</p>" % E(("EIA publishes a weekly gasoline price for %s itself." % nm) if ownr else ("EIA does not publish a weekly gasoline price for %s by itself, so the prices shown are the %s that includes %s." % (nm, lab(s, 1), nm))) +
                "<h2>Fill-up cost in %s</h2>" % E(nm) + table(["Tank", "Regular", "Premium", "Diesel"], [[str(g) + " gal", money2(s[1] * g), money2(s[3] * g), money2(s[4] * g)] for g in (10, 12, 15, 20)]) +
                "<p class=\"mut\">Diesel rank: #%d of 51.</p>" % rd +
                (("<h2>%s trend</h2>" % E(rg)) + table(["Region", "Regular", "Week", "Year ago"], [['<a href="/gas-prices/region/%s/">%s</a>' % (slug(rg), E(rg)), "<b>" + money3(R[1]) + "</b>", chg(R[2]), chg(R[3])]]) if R else "") +
                (("<h2>Other states in the %s region</h2>" % E(rg)) + table(["State", "Regular", "Diesel"], [['<a href="/gas-prices/%s/">%s</a>' % (ss[x[0]], E(x[0])), money3(x[1]), money3(x[4])] for x in sorted(peers, key=lambda x: x[1])]) if peers else "") +
                '<p><a class="btn" href="/">Compare all states and use the calculator</a></p>' + faqhtml(faq) + srcp)
        out.write("gas-prices/%s/index.html" % ss[nm], page(site, title, body, [faqld(faq), crumbs(base, [("Gas prices by state", "/gas-prices/"), (nm, "/gas-prices/%s/" % ss[nm])])]), desc)
    # region pages
    for rg, R in regs.items():
        if rg == "U.S. average": continue
        sts = sorted(by_reg.get(rg, []), key=lambda x: x[1])
        title = "%s Gas Prices: %s Regular (EIA, Week of %s)" % (rg, money3(R[1]), wk)
        desc = "Average regular gasoline in the EIA %s region was %s a gallon for the week of %s, %s on the week and %s vs a year ago." % (rg, money3(R[1]), wk, chg(R[2]), chg(R[3]))
        faq = [("What is the average gas price in the %s region?" % rg, "%s a gallon for regular in the week of %s (EIA weekly survey), versus %s for the U.S." % (money3(R[1]), wk, money3(us[0])))]
        if sts: faq.append(("Which states are in the %s region?" % rg, ", ".join(x[0] for x in sts) + " (as mapped on this site to EIA regions)."))
        body = ('<p class="crumb"><a href="/gas-prices/">Gas prices by state</a> \u203a %s</p><h1>%s gas prices</h1>' % (E(rg), E(rg)) +
                '<div class="card"><p class="mut" style="margin:0">Average regular gasoline, week of %s (EIA)</p><p class="big">%s</p><p style="margin:0">Week: %s \u00b7 Year ago: %s \u00b7 U.S. average %s</p></div>' % (wk, money3(R[1]), chg(R[2]), chg(R[3]), money3(us[0])) +
                (("<h2>States in this region</h2>" + table(["State", "Regular", "Mid-grade", "Premium", "Diesel"], [['<a href="/gas-prices/%s/">%s</a>' % (ss[x[0]], E(x[0])), money3(x[1]), money3(x[2]), money3(x[3]), money3(x[4])] for x in sts])) if sts else "") +
                "<h2>All EIA regions</h2>" + table(["Region", "Regular", "Week", "Year ago"], [[('<a href="/gas-prices/region/%s/">%s</a>' % (slug(x[0]), E(x[0]))) if x[0] != "U.S. average" else "U.S. average", money3(x[1]), chg(x[2]), chg(x[3])] for x in EIA["regions"]]) +
                faqhtml(faq) + srcp)
        out.write("gas-prices/region/%s/index.html" % slug(rg), page(site, title, body, [faqld(faq), crumbs(base, [("Gas prices by state", "/gas-prices/"), (rg, "/gas-prices/region/%s/" % slug(rg))])]), desc)
    # city pages
    cs = sorted(cities, key=lambda x: -x[1])
    for c in cities:
        nm = c[0]; city = nm.split(",")[0]; stn = ABBR.get(nm.split(", ")[-1]); sr = [x for x in states if x[0] == stn]
        rk = [x[0] for x in cs].index(nm) + 1
        title = "%s Gas Prices: %s Regular (EIA, Week of %s)" % (nm, money3(c[1]), wk)
        desc = "Regular gasoline in %s averaged %s a gallon for the week of %s (EIA weekly city survey), %s on the week and %s vs a year ago. #%d most expensive of the %d cities EIA tracks." % (nm, money3(c[1]), wk, chg(c[2]), chg(c[3]), rk, len(cities))
        faq = [("How much is gas in %s right now?" % city, "EIA's weekly survey put regular gasoline in %s at %s a gallon for the week of %s." % (nm, money3(c[1]), wk)),
               ("Is gas in %s more expensive than the national average?" % city, "%s is %s the U.S. average of %s." % (money3(c[1]), ("%.1f\u00a2 above" % ((c[1] - us[0]) * 100)) if c[1] >= us[0] else ("%.1f\u00a2 below" % ((us[0] - c[1]) * 100)), money3(us[0])))]
        body = ('<p class="crumb"><a href="/gas-prices/">Gas prices by state</a> \u203a %s</p><h1>%s gas prices</h1>' % (E(nm), E(nm)) +
                '<div class="card"><p class="mut" style="margin:0">Average regular gasoline, week of %s (EIA city survey)</p><p class="big">%s</p><p style="margin:0">Week: %s \u00b7 Year ago: %s \u00b7 #%d of %d EIA cities (most expensive first)</p></div>' % (wk, money3(c[1]), chg(c[2]), chg(c[3]), rk, len(cities)) +
                (('<p>Statewide: <a href="/gas-prices/%s/">%s gas prices</a> (%s regular, %s).</p>' % (ss[stn], E(stn), money3(sr[0][1]), E(sr[0][5]))) if sr else "") +
                "<h2>All EIA survey cities</h2>" + table(["City", "Regular", "Week", "Year ago"], [['<a href="/gas-prices/city/%s/">%s</a>' % (slug(x[0]), E(x[0])), money3(x[1]), chg(x[2]), chg(x[3])] for x in cs]) +
                faqhtml(faq) + srcp)
        out.write("gas-prices/city/%s/index.html" % slug(nm), page(site, title, body, [faqld(faq), crumbs(base, [("Gas prices by state", "/gas-prices/"), (nm, "/gas-prices/city/%s/" % slug(nm))])]), desc)
    # grade pages
    for gs, i, g in GRADES[1:]:
        srt = sorted(states, key=lambda s: s[i])
        title = "%s Gas Prices by State: Cheapest to Most Expensive (EIA, Week of %s)" % (g, wk) if gs != "diesel" else "Diesel Prices by State: Cheapest to Most Expensive (EIA, Week of %s)" % wk
        desc = "%s prices for all 50 states and DC, week of %s: from %s in %s to %s in %s (EIA weekly retail survey)." % (g, wk, money3(srt[0][i]), srt[0][0], money3(srt[-1][i]), srt[-1][0])
        faq = [("Which state has the cheapest %s?" % g.lower(), "%s, at %s a gallon for the week of %s (%s)." % (srt[0][0], money3(srt[0][i]), wk, lab(srt[0], i))),
               ("Which state has the most expensive %s?" % g.lower(), "%s, at %s a gallon (%s)." % (srt[-1][0], money3(srt[-1][i]), lab(srt[-1], i)))]
        body = ('<p class="crumb"><a href="/gas-prices/">Gas prices by state</a> \u203a %s</p><h1>%s prices by state</h1><p>Week of %s, cheapest first.</p>' % (E(g), E(g), wk) +
                table(["#", "State", g, "Source"], [[str(k + 1), '<a href="/gas-prices/%s/">%s</a>' % (ss[s[0]], E(s[0])), "<b>" + money3(s[i]) + "</b>", E(lab(s, i))] for k, s in enumerate(srt)]) + faqhtml(faq) + srcp)
        out.write("gas-prices/%s/index.html" % gs, page(site, title, body, [faqld(faq), crumbs(base, [("Gas prices by state", "/gas-prices/"), (g, "/gas-prices/%s/" % gs)])]), desc)
    # hub
    srt = sorted(states, key=lambda s: s[1])
    body = ("<h1>Gas prices by state</h1><p>Average regular, mid-grade, premium and diesel prices for all 50 states and DC, week of %s (EIA). U.S. average regular: <b>%s</b> (%s on the week).</p>" % (wk, money3(us[0]), chg(us[1])) +
            '<p class="links"><a href="/gas-prices/mid-grade/">Mid-grade by state</a> <a href="/gas-prices/premium/">Premium by state</a> <a href="/gas-prices/diesel/">Diesel by state</a></p>' +
            table(["#", "State", "Regular", "Mid", "Premium", "Diesel"], [[str(k + 1), '<a href="/gas-prices/%s/">%s</a>' % (ss[s[0]], E(s[0])), "<b>" + money3(s[1]) + "</b>", money3(s[2]), money3(s[3]), money3(s[4])] for k, s in enumerate(srt)]) +
            "<h2>By region</h2>" + table(["Region", "Regular", "Week", "Year ago"], [[('<a href="/gas-prices/region/%s/">%s</a>' % (slug(x[0]), E(x[0]))) if x[0] != "U.S. average" else "U.S. average", money3(x[1]), chg(x[2]), chg(x[3])] for x in EIA["regions"]]) +
            "<h2>By city</h2>" + table(["City", "Regular", "Week", "Year ago"], [['<a href="/gas-prices/city/%s/">%s</a>' % (slug(x[0]), E(x[0])), money3(x[1]), chg(x[2]), chg(x[3])] for x in cs]) +
            "<h2>12-week U.S. trend</h2>" + table(["Week of", "U.S. regular"], [[fd(t[0]), money3(t[1])] for t in reversed(EIA["trend"])]) + srcp)
    out.write("gas-prices/index.html", page(site, "Gas Prices by State Today: All 50 States + DC, Regular to Diesel (EIA, Week of %s)" % wk, body, [crumbs(base, [("Gas prices by state", "/gas-prices/")])]),
              "Average gas prices in all 50 states and DC for the week of %s: regular from %s (%s) to %s (%s), plus mid-grade, premium, diesel, EIA regions and cities." % (wk, money3(srt[0][1]), srt[0][0], money3(srt[-1][1]), srt[-1][0]))
    prerender_home(root, h, EIA, STD, ss, cs)
    return out.items

def prerender_home(root, h, EIA, STD, ss, cs):
    states = STD["states"]; us = EIA["us"]; wk = fd(EIA["week"])
    own = sum(1 for s in states if s[7] == 1); srt = sorted(states, key=lambda s: s[1])
    h = fill(h, "covBig", "%d<small> states</small>" % own)
    h = fill(h, "covSub", "have their own EIA state price. The other %d entries (states and DC) show the EIA regional (PADD) average for their region, labeled on each row." % (len(states) - own))
    h = fill(h, "eiaBig", "$%.3f<small> /gal</small>" % us[0])
    h = fill(h, "eiaSub", "Week of %s, released %s. %s on the week." % (wk, fd(EIA["released"]), chg(us[1])))
    h = fill(h, "rangeBig", "$%.2f \u2192 $%.2f" % (srt[0][1], srt[-1][1]))
    h = fill(h, "rangeSub", E("%s ($%.3f) to %s ($%.3f), regular, EIA weekly survey." % (srt[0][0], srt[0][1], srt[-1][0], srt[-1][1])))
    h = fill(h, "statesLede", E("EIA weekly retail survey, week of %s, cheapest first." % fd(STD["week"])))
    rows = "".join('<a class="row" href="/gas-prices/%s/"><span class="rank">%d</span><span><span class="name">%s</span><div class="meta">Regular \u00b7 rank %d of 51 \u00b7 %s</div></span><span><span class="price">$%.3f</span></span></a>' % (ss[s[0]], k + 1, E(s[0]), k + 1, "<b>EIA state price</b>" if s[7] == 1 else E(s[5]), s[1]) for k, s in enumerate(srt))
    h = fill(h, "stateRows", rows)
    tr = lambda r: "<tr><td>%s</td><td><b>$%.3f</b></td><td>%s</td><td>%s</td></tr>" % (E(r[0]), r[1], "\u2014" if r[2] is None else ("\u25bc " if r[2] < 0 else "\u25b2 ") + ("%.3f" % abs(r[2]))[1:], "\u2014" if r[3] is None else ("+" if r[3] >= 0 else "\u2212") + "%.3f" % abs(r[3]))
    h = fill(h, "regionRows", "".join(tr(r) for r in EIA["regions"]))
    h = fill(h, "cityRows", "".join(tr(r) for r in EIA["cities"]))
    h = fill(h, "footPill", "Updated " + fd(EIA["updated"]))
    links = ('<section><h2>Gas prices by state, region and city</h2><p class="lede">Each page has this week\'s EIA regular, mid-grade, premium and diesel prices, fill-up costs and the regional trend. <a href="/gas-prices/">All states</a> \u00b7 <a href="/gas-prices/diesel/">Diesel by state</a> \u00b7 <a href="/gas-prices/premium/">Premium by state</a> \u00b7 <a href="/gas-prices/mid-grade/">Mid-grade by state</a></p>'
             '<div class="card"><p style="line-height:2;margin:0">' + " \u00b7 ".join('<a href="/gas-prices/%s/">%s</a>' % (ss[s[0]], E(s[0])) for s in sorted(states)) + "</p>"
             '<p style="line-height:2;margin:10px 0 0"><b>Regions:</b> ' + " \u00b7 ".join('<a href="/gas-prices/region/%s/">%s</a>' % (slug(r[0]), E(r[0])) for r in EIA["regions"] if r[0] != "U.S. average") + "</p>"
             '<p style="line-height:2;margin:10px 0 0"><b>Cities:</b> ' + " \u00b7 ".join('<a href="/gas-prices/city/%s/">%s</a>' % (slug(c[0]), E(c[0])) for c in cs) + "</p></div></section>\n")
    h = block(h, "<footer>", links)
    open(os.path.join(root, "index.html"), "w", encoding="utf-8").write(h)

#!/usr/bin/env python3
"""Refresh the EIA weekly retail gasoline data (regions, cities, 12-week U.S. trend) baked into index.html.
Source: EIA Gasoline and Diesel Fuel Update spreadsheet pswrgvwall.xls (keyless, public domain), sheet
"Data 3: Regular All Areas All Formulations". Needs `pip install xlrd`. AAA state averages are a manual snapshot."""
import datetime, sys
from datautil import fetch, read, write, region, js_var, set_data_date, status, warn
try:
    import xlrd
except ImportError:
    warn("xlrd not installed; keeping current data"); status(result="skipped", reason="xlrd missing"); sys.exit(0)

URL = "https://www.eia.gov/petroleum/gasdiesel/xls/pswrgvwall.xls"
REG = [("NUS", "U.S. average"), ("R10", "East Coast (PADD 1)"), ("R1X", "New England"), ("R1Y", "Central Atlantic"), ("R1Z", "Lower Atlantic"),
       ("R20", "Midwest (PADD 2)"), ("R30", "Gulf Coast (PADD 3)"), ("R40", "Rocky Mountain (PADD 4)"), ("R50", "West Coast (PADD 5)")]
CIT = [("Y05SF", "San Francisco, CA"), ("Y05LA", "Los Angeles, CA"), ("Y48SE", "Seattle, WA"), ("YORD", "Chicago, IL"), ("Y35NY", "New York City, NY"),
       ("YBOS", "Boston, MA"), ("YMIA", "Miami, FL"), ("Y44HO", "Houston, TX"), ("YDEN", "Denver, CO"), ("YCLE", "Cleveland, OH")]

def main():
    try:
        wb = xlrd.open_workbook(file_contents=fetch(URL, raw=True, timeout=90))
        sh = wb.sheet_by_name("Data 3")
    except Exception as e:
        warn(f"EIA spreadsheet unavailable, keeping current data: {e}"); status(result="skipped", reason=str(e)[:200]); return
    keys = [str(sh.cell_value(1, c)) for c in range(sh.ncols)]
    col = {k.replace("EMM_EPMR_PTE_", "").replace("_DPG", ""): i for i, k in enumerate(keys)}
    rows = []
    for r in range(3, sh.nrows):
        v = sh.cell_value(r, 0)
        if isinstance(v, float): rows.append((xlrd.xldate_as_datetime(v, wb.datemode).date(), r))
    rows.sort()
    def val(r, k):
        x = sh.cell_value(r, col[k]) if k in col else ""
        return float(x) if isinstance(x, float) else None
    d0, r0 = rows[-1]; _, r1 = rows[-2]
    ya = [x for x in rows if x[0] <= d0 - datetime.timedelta(days=362)]
    ry = ya[-1][1] if ya else None
    def line(k, name):
        p, w = val(r0, k), val(r1, k)
        if p is None: return None
        y = val(ry, k) if ry is not None else None
        return [name, p, None if w is None else round(p - w, 3), None if y is None else round(p - y, 3)]
    regions = [x for x in (line(k, n) for k, n in REG) if x]
    cities = sorted([x for x in (line(k, n) for k, n in CIT) if x], key=lambda x: -x[1])
    if len(regions) < 5:
        warn("EIA sheet layout changed; keeping current data"); status(result="skipped", reason="layout"); return
    trend = [[d.isoformat(), val(r, "NUS")] for d, r in rows[-12:]]
    released = nxt = None
    try:
        c = wb.sheet_by_name("Contents")
        for r in range(c.nrows):
            lab = str(c.cell_value(r, 1)).strip()
            if lab in ("Release Date:", "Next Release Date:"):
                d = datetime.datetime.strptime(str(c.cell_value(r, 2)).strip(), "%m/%d/%Y").date().isoformat()
                if lab.startswith("Next"): nxt = d
                else: released = d
    except Exception: pass
    now = datetime.datetime.now(datetime.timezone.utc).date().isoformat()
    us = regions[0]
    eia = {"week": d0.isoformat(), "released": released or now, "next": nxt, "updated": now, "us": [us[1], us[2], us[3]],
           "regions": regions, "cities": cities, "trend": trend}
    write(region(read(), "EIA", js_var("EIA", eia)))
    set_data_date(now)
    status(result="updated", week=eia["week"], regions=len(regions), cities=len(cities))

if __name__ == "__main__":
    main()

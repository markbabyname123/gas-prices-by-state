#!/usr/bin/env python3
"""Refresh the EIA weekly retail gasoline data (regions, cities, 12-week U.S. trend) baked into index.html.
Source: EIA Gasoline and Diesel Fuel Update spreadsheet pswrgvwall.xls (keyless, public domain), sheet
"Data 3: Regular All Areas All Formulations". Needs `pip install xlrd`. The state list is built only from EIA series: the 9 states EIA publishes, with every other state mapped to its EIA region and labeled as a regional average."""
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

# ---- State view built only from EIA series (public domain) ----
# EIA publishes weekly retail prices for 9 states. Every other state (and DC) is mapped to the EIA PADD region
# (or PADD 1 sub-region) it belongs to and labeled as a regional average on the page.
DIESEL_URL = "https://www.eia.gov/petroleum/gasdiesel/xls/psw18vwall.xls"
AREA_NAME = {
    "SCA": "California (EIA state series)", "SCO": "Colorado (EIA state series)", "SFL": "Florida (EIA state series)",
    "SMA": "Massachusetts (EIA state series)", "SMN": "Minnesota (EIA state series)", "SNY": "New York (EIA state series)",
    "SOH": "Ohio (EIA state series)", "STX": "Texas (EIA state series)", "SWA": "Washington (EIA state series)",
    "R1X": "New England (PADD 1A) regional average", "R1Y": "Central Atlantic (PADD 1B) regional average",
    "R1Z": "Lower Atlantic (PADD 1C) regional average", "R20": "Midwest (PADD 2) regional average",
    "R30": "Gulf Coast (PADD 3) regional average", "R40": "Rocky Mountain (PADD 4) regional average",
    "R50": "West Coast (PADD 5) regional average", "R5XCA": "West Coast excluding California (PADD 5) regional average",
}
STATE_AREA = {  # state -> (gasoline area, diesel area)
    "Alabama": ("R30", "R30"), "Alaska": ("R50", "R5XCA"), "Arizona": ("R50", "R5XCA"), "Arkansas": ("R30", "R30"),
    "California": ("SCA", "SCA"), "Colorado": ("SCO", "R40"), "Connecticut": ("R1X", "R1X"), "Delaware": ("R1Y", "R1Y"),
    "District of Columbia": ("R1Y", "R1Y"), "Florida": ("SFL", "R1Z"), "Georgia": ("R1Z", "R1Z"), "Hawaii": ("R50", "R5XCA"),
    "Idaho": ("R40", "R40"), "Illinois": ("R20", "R20"), "Indiana": ("R20", "R20"), "Iowa": ("R20", "R20"),
    "Kansas": ("R20", "R20"), "Kentucky": ("R20", "R20"), "Louisiana": ("R30", "R30"), "Maine": ("R1X", "R1X"),
    "Maryland": ("R1Y", "R1Y"), "Massachusetts": ("SMA", "R1X"), "Michigan": ("R20", "R20"), "Minnesota": ("SMN", "R20"),
    "Mississippi": ("R30", "R30"), "Missouri": ("R20", "R20"), "Montana": ("R40", "R40"), "Nebraska": ("R20", "R20"),
    "Nevada": ("R50", "R5XCA"), "New Hampshire": ("R1X", "R1X"), "New Jersey": ("R1Y", "R1Y"), "New Mexico": ("R30", "R30"),
    "New York": ("SNY", "R1Y"), "North Carolina": ("R1Z", "R1Z"), "North Dakota": ("R20", "R20"), "Ohio": ("SOH", "R20"),
    "Oklahoma": ("R20", "R20"), "Oregon": ("R50", "R5XCA"), "Pennsylvania": ("R1Y", "R1Y"), "Rhode Island": ("R1X", "R1X"),
    "South Carolina": ("R1Z", "R1Z"), "South Dakota": ("R20", "R20"), "Tennessee": ("R20", "R20"), "Texas": ("STX", "R30"),
    "Utah": ("R40", "R40"), "Vermont": ("R1X", "R1X"), "Virginia": ("R1Z", "R1Z"), "Washington": ("SWA", "R5XCA"),
    "West Virginia": ("R1Z", "R1Z"), "Wisconsin": ("R20", "R20"), "Wyoming": ("R40", "R40"),
}

def sheet_latest(wb, sheet, prefix):
    """Return {area: value} for the latest dated row of a sheet, keyed by area code."""
    sh = wb.sheet_by_name(sheet)
    keys = [str(sh.cell_value(1, c)) for c in range(sh.ncols)]
    col = {k.replace(prefix, "").replace("_DPG", ""): i for i, k in enumerate(keys)}
    rows = [(xlrd.xldate_as_datetime(sh.cell_value(r, 0), wb.datemode).date(), r) for r in range(3, sh.nrows) if isinstance(sh.cell_value(r, 0), float)]
    rows.sort()
    d, r = rows[-1]
    out = {}
    for k, i in col.items():
        x = sh.cell_value(r, i)
        if isinstance(x, float):
            out[k] = round(x, 3)
    return d, out

def build_states(gas_wb):
    grades = {}
    weeks = set()
    for g, sheet in (("regular", "Data 3"), ("mid", "Data 6"), ("premium", "Data 9")):
        d, vals = sheet_latest(gas_wb, sheet, "EMM_EP" + {"regular": "MR", "mid": "MM", "premium": "MP"}[g] + "_PTE_")
        grades[g] = vals; weeks.add(d)
    try:
        dwb = xlrd.open_workbook(file_contents=fetch(DIESEL_URL, raw=True, timeout=90))
        dd, grades["diesel"] = sheet_latest(dwb, "Data 1", "EMD_EPD2D_PTE_")
        weeks.add(dd)
    except Exception as e:
        warn(f"EIA diesel spreadsheet unavailable: {e}"); return None
    if len(weeks) != 1:
        warn(f"EIA grade sheets have different weeks {sorted(weeks)}; keeping current state data"); return None
    out = []
    for st, (ga, da) in STATE_AREA.items():
        vals = [grades[g].get(ga) for g in ("regular", "mid", "premium")] + [grades["diesel"].get(da)]
        if any(v is None for v in vals):
            warn(f"missing EIA value for {st}"); return None
        out.append([st] + vals + [AREA_NAME[ga], AREA_NAME[da], 1 if ga.startswith("S") else 0, 1 if da.startswith("S") else 0])
    return {"week": weeks.pop().isoformat(), "states": out}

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
    html = region(read(), "EIA", js_var("EIA", eia))
    st = build_states(wb)
    if st and st["week"] == eia["week"]:
        html = region(html, "STATES", js_var("STDATA", st))
    elif st:
        warn(f"state sheets week {st['week']} differs from regular week {eia['week']}; keeping current state data")
    write(html)
    set_data_date(now)
    status(result="updated", week=eia["week"], regions=len(regions), cities=len(cities))

if __name__ == "__main__":
    main()

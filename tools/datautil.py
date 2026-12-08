"""Small helpers shared by tools/update_data.py. Standard library only."""
import json, os, re, sys, time, urllib.request, urllib.error, datetime

ROOT = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
UA = "Mozilla/5.0 (compatible; public-data-refresh/1.0; +mailto:daniel@drvstaffing.com)"


def fetch(url, data=None, headers=None, tries=3, timeout=40, raw=False):
    h = {"User-Agent": UA, "Accept": "*/*"}
    h.update(headers or {})
    last = None
    for i in range(tries):
        try:
            req = urllib.request.Request(url, data=data, headers=h)
            with urllib.request.urlopen(req, timeout=timeout) as r:
                body = r.read()
                return body if raw else body.decode("utf-8", "replace")
        except Exception as e:  # noqa
            last = e
            code = getattr(e, "code", None)
            wait = 20 if code == 429 else 4 * (i + 1)
            print(f"  fetch failed ({e}); retry in {wait}s", file=sys.stderr)
            time.sleep(wait)
    raise RuntimeError(f"fetch failed after {tries} tries: {url.split('?')[0]} ({last})")


def fetch_json(url, **kw):
    return json.loads(fetch(url, **kw))


def read(rel="index.html"):
    with open(os.path.join(ROOT, rel), encoding="utf-8") as f:
        return f.read()


def write(text, rel="index.html"):
    with open(os.path.join(ROOT, rel), "w", encoding="utf-8") as f:
        f.write(text)


def region(text, name, new=None):
    """Get (new=None) or replace the content between /*DATA:name:START*/ and /*DATA:name:END*/ (JS)
    or <!--DATA:name:START--> ... <!--DATA:name:END--> (HTML)."""
    for a, b in ((f"/*DATA:{name}:START*/", f"/*DATA:{name}:END*/"), (f"<!--DATA:{name}:START-->", f"<!--DATA:{name}:END-->")):
        if a in text and b in text:
            i = text.index(a) + len(a); j = text.index(b)
            if new is None:
                return text[i:j]
            return text[:i] + new + text[j:]
    raise KeyError(f"region {name} not found")


def js_var(name, value):
    return f"var {name} = " + json.dumps(value, ensure_ascii=False, separators=(",", ":")) + ";"


def set_data_date(iso_date):
    p = os.path.join(ROOT, "site.config.json")
    cfg = json.load(open(p, encoding="utf-8"))
    if cfg.get("data_date") != iso_date:
        cfg["data_date"] = iso_date
        with open(p, "w", encoding="utf-8") as f:
            json.dump(cfg, f, indent=2, ensure_ascii=False); f.write("\n")


def status(**kw):
    os.makedirs(os.path.join(ROOT, "data"), exist_ok=True)
    kw["checked_utc"] = datetime.datetime.now(datetime.timezone.utc).strftime("%Y-%m-%dT%H:%M:%SZ")
    with open(os.path.join(ROOT, "data", "status.json"), "w") as f:
        json.dump(kw, f, indent=1)
    print("STATUS", json.dumps(kw))


def notice(msg):
    print(f"::notice::{msg}")


def warn(msg):
    print(f"::warning::{msg}")


def today_et():
    # Eastern time without external libs (EST/EDT rule)
    now = datetime.datetime.now(datetime.timezone.utc)
    y = now.year
    def nth_sunday(month, n):
        d = datetime.datetime(y, month, 1, tzinfo=datetime.timezone.utc)
        d += datetime.timedelta(days=(6 - d.weekday()) % 7)
        return d + datetime.timedelta(weeks=n - 1)
    dst_start = nth_sunday(3, 2) + datetime.timedelta(hours=7)
    dst_end = nth_sunday(11, 1) + datetime.timedelta(hours=6)
    off = -4 if dst_start <= now < dst_end else -5
    return (now + datetime.timedelta(hours=off))

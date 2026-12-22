#!/usr/bin/env python3
"""Refresh fed.json with upcoming FOMC decision dates from the Federal Reserve calendar.
On any doubt it exits with an error and leaves fed.json untouched."""
import datetime as dt, html, json, pathlib, re, sys, urllib.request

URL = "https://www.federalreserve.gov/monetarypolicy/fomccalendars.htm"
OUT = pathlib.Path(__file__).resolve().parent.parent / "fed.json"
NO_DECISION = {"2027-10-27"}  # strategy-only meeting announced on 12 November 2026
MONTHS = ["january", "february", "march", "april", "may", "june", "july",
          "august", "september", "october", "november", "december"]
NAME = r"(?:Jan|Feb|Mar|Apr|May|Jun|Jul|Aug|Sep|Oct|Nov|Dec)[a-z]*"
MEETING = re.compile(rf"\b({NAME}(?:\s*/\s*{NAME})?)\s+(\d{{1,2}})\s*[-–]\s*(\d{{1,2}})(?!\d)")

def month_number(name):
    return next(i for i, m in enumerate(MONTHS, 1) if m.startswith(name.strip().lower()[:3]))

def parse(page):
    text = re.sub(r"(?is)<(script|style).*?</\1>", " ", page)
    text = re.sub(r"\s+", " ", html.unescape(re.sub(r"<[^>]+>", " ", text)))
    footnote = re.compile(rf"scheduled for ({NAME}) (\d{{1,2}})\s*[-–]\s*(\d{{1,2}}), (20\d\d)")
    later = footnote.findall(text)
    text = footnote.sub(" ", text)  # so it is not read as a meeting of the section it sits in
    parts = re.split(r"\b(20\d\d) FOMC Meetings\b", text)
    found, counts = set(), {}
    for year, body in zip(map(int, parts[1::2]), parts[2::2]):
        meetings = list(MEETING.finditer(body))
        for i, m in enumerate(meetings):
            end = meetings[i + 1].start() if i + 1 < len(meetings) else len(body)
            label = body[m.end():min(end, m.end() + 60)].lower()
            month = month_number(m[1].split("/")[-1])
            date = dt.date(year, month, int(m[3])).isoformat()
            counts[year] = counts.get(year, 0) + 1
            if not any(w in label for w in ("strategy", "unscheduled", "cancel", "notation")):
                found.add(date)
    # the following January is only announced as a footnote
    for name, _, day, year in later:
        found.add(dt.date(int(year), month_number(name), int(day)).isoformat())
    return sorted(found - NO_DECISION), counts

def check(dates, counts, old, today):
    future = [d for d in dates if d >= today]
    year = int(today[:4])
    if not 6 <= counts.get(year, 0) <= 10:
        raise ValueError(f"unexpected number of meetings for {year}: {counts.get(year, 0)}")
    if not future:
        raise ValueError("no upcoming dates found")
    before = [d for d in old if d >= today]
    if len(future) < len(before) - 2:
        raise ValueError(f"only {len(future)} upcoming dates, there were {len(before)}")
    return future

def main():
    req = urllib.request.Request(URL, headers={"User-Agent": "Mozilla/5.0 (fed.json updater)"})
    page = urllib.request.urlopen(req, timeout=60).read().decode("utf-8", "replace")
    old = json.loads(OUT.read_text())["dates"] if OUT.exists() else []
    today = dt.date.today().isoformat()
    future = check(*parse(page), old, today)
    if future == [d for d in old if d >= today]:
        print("No changes.")
        return
    OUT.write_text(json.dumps({"updated": today, "source": URL, "dates": future}, indent=2) + "\n")
    print("Updated:", ", ".join(future))

if __name__ == "__main__":
    try:
        main()
    except Exception as e:
        sys.exit(f"fed.json left unchanged: {e}")

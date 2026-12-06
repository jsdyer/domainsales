"""Capture the two NameBio aggregate downloads as static, attributed lookup files."""
import argparse
import csv
from datetime import date
import io
import json
from pathlib import Path
import re
from urllib.request import Request, urlopen

ROOT = Path(__file__).resolve().parents[1]
SOURCE = "https://api.namebio.com"
PERIODS = ("all", "all_retail", "all_wholesale", "5y", "3y", "2y", "1y", "3m", "1m", "1w")
PLACEMENTS = ("exact", "start", "end", "middle")


def read_rows(path, endpoint):
    if path:
        text = path.read_text(encoding="utf-8-sig")
    else:
        request = Request(f"{SOURCE}/{endpoint}", headers={"User-Agent": "CoolCode Domain Sales"})
        with urlopen(request, timeout=45) as response:
            text = response.read(20_000_000).decode("utf-8-sig")
    return csv.DictReader(io.StringIO(text))


def series(row, groups):
    records = {}
    for group in groups:
        count = int(row[f"{group}_sale_count"])
        if count < 0:
            raise ValueError("Negative sale count")
        if count:
            average = float(row[f"{group}_price_avg"])
            high = int(row[f"{group}_price_max"])
            records[group] = [count, average, high]
            if groups == PLACEMENTS:
                total = int(row[f"{group}_price_sum"])
                spread = float(row[f"{group}_price_stddev"])
                if high > total or total > count * high or spread < 0 or abs(total/count-average) > .00501:
                    raise ValueError("Inconsistent retail keyword figures")
                records[group].extend([total, spread])
    return records


def write_json(path, contents):
    path.write_text(json.dumps(contents, ensure_ascii=False, separators=(",", ":"), allow_nan=False) + "\n", encoding="utf-8")


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--extensions", type=Path)
    parser.add_argument("--keywords", type=Path)
    args = parser.parse_args()
    extensions = {}
    keywords = {}
    for row in read_rows(args.extensions, "tldstats-download"):
        extensions[row["extension"].lower()] = series(row, PERIODS)
    for row in read_rows(args.keywords, "retailstats-download"):
        name = row["keyword"].strip().lower()
        if name:
            shard = name[0] if re.fullmatch("[a-z0-9]", name[0]) else "_"
            keywords.setdefault(shard, {})[name] = series(row, PLACEMENTS)
    keyword_count = sum(map(len, keywords.values()))
    if len(extensions) < 100 or keyword_count < 1000 or not {".ca", ".com"} <= extensions.keys():
        raise ValueError("Source capture does not contain expected coverage")
    data = ROOT / "web/data"
    (data / "keywords").mkdir(parents=True, exist_ok=True)
    for shard, contents in keywords.items():
        write_json(data / "keywords" / f"{shard}.json", contents)
    write_json(data / "extensions.json", extensions)
    write_json(data / "index.json", {"retrieved": date.today().isoformat(), "extensions": len(extensions),
                                    "keywords": keyword_count, "shards": sorted(keywords)})
    print(f"Imported {len(extensions)} extensions and {keyword_count} keywords")


if __name__ == "__main__":
    main()

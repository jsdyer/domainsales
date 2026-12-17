"""Capture the two NameBio aggregate downloads as static, attributed lookup files."""
import argparse
import csv
from datetime import date, datetime, timezone
from hashlib import sha256
import io
import json
from pathlib import Path
import tempfile
from urllib.request import Request, urlopen

from sales_checks import (PERIODS, PLACEMENTS, check_extension, check_values, normalize,
                          shard_for, validate_capture)

ROOT = Path(__file__).resolve().parents[1]
SOURCE = "https://api.namebio.com"
LIMIT = 20_000_000
FIELDS = ("sale_count", "price_avg", "price_max", "price_sum", "price_stddev")


def read_rows(path, endpoint, *, digest=None):
    if path:
        payload = path.read_bytes()
    else:
        request = Request(f"{SOURCE}/{endpoint}", headers={"User-Agent": "CoolCode Domain Sales"})
        with urlopen(request, timeout=45) as response:
            payload = response.read(LIMIT + 1)
    if len(payload) > LIMIT:
        raise ValueError(f"{endpoint} exceeds the capture limit")
    if digest is not None:
        digest.update(payload)
    reader = csv.DictReader(io.StringIO(payload.decode('utf-8-sig'), newline=''), strict=True)
    headers = reader.fieldnames or []
    if not headers or len(set(headers)) != len(headers):
        raise ValueError(f"Missing or duplicate CSV headers in {endpoint}")
    for row in reader:
        if None in row or None in row.values():
            raise ValueError(f"Wrong field count in {endpoint} at line {reader.line_num}")
        yield row


def series(row, groups):
    records = {}
    for group in groups:
        try:
            fields = [row[f"{group}_{key}"] for key in FIELDS]
            values = [cast(value) for cast, value in zip((int, float, int, int, float), fields)]
        except (KeyError, ValueError) as exc:
            raise ValueError(f"Missing or invalid {group} sales field") from exc
        if any(values):
            check_values(values, retail=groups == PLACEMENTS, full=True)
            records[group] = values
    if not records:
        raise ValueError("No sales metrics in source row")
    return records


def extension_rows(rows):
    merged = {}
    for row in rows:
        name = normalize(row['extension'], extension=True)
        incoming = series(row, PERIODS)
        # NameBio can put retail and wholesale on complementary rows under
        # differently padded names. Overlap is ambiguous, even for equal counts.
        existing = merged.setdefault(name, {})
        overlap = existing.keys() & incoming.keys()
        if overlap:
            raise ValueError(f"Overlapping periods for {name}: {sorted(overlap)}")
        existing.update(incoming)
    for name, records in merged.items():
        check_extension(name, records, full=True)
    return {name: {key: records[key][:3] for key in PERIODS if key in records}
            for name, records in merged.items()}


def keyword_rows(rows):
    keywords = {}
    for row in rows:
        name = normalize(row['keyword'])
        shard = keywords.setdefault(shard_for(name), {})
        if name in shard:
            raise ValueError(f"Duplicate keyword {name!r}")
        shard[name] = series(row, PLACEMENTS)
    return keywords


def write_json(path, contents):
    path.write_text(json.dumps(contents, ensure_ascii=False, separators=(",", ":"), allow_nan=False) + "\n", encoding="utf-8")


def publish(data, extensions, keywords, retrieved, *, extension_sha256=None):
    keyword_count = sum(map(len, keywords.values()))
    if (data / 'index.json').is_file():
        previous = json.loads((data / 'index.json').read_text(encoding='utf-8'))
        if retrieved < previous['retrieved']:
            raise ValueError('A newer capture already exists')
    if data.exists():
        # Only this tool's generated lookup files may be retired on refresh.
        for path in data.rglob("*"):
            relative = path.relative_to(data).as_posix()
            if path.is_symlink() or not (
                    (relative == "keywords" and path.is_dir()) or
                    (relative in {"extensions.json", "index.json"} and path.is_file()) or
                    (path.parent == data / "keywords" and path.is_file()
                     and len(path.stem) == 1 and path.stem == shard_for(path.stem)
                     and path.suffix == ".json")):
                raise ValueError(f"Unexpected file in capture directory: {relative}")
    # Validate a complete replacement, including shard membership, before
    # moving any saved data. Retired shards cannot leak into a new edition.
    with tempfile.TemporaryDirectory(dir=data.parent) as temporary:
        stage = Path(temporary) / 'new'
        backup = Path(temporary) / 'prior'
        (stage / 'keywords').mkdir(parents=True)
        for shard, contents in keywords.items():
            if not contents or shard != shard_for(next(iter(contents))):
                raise ValueError('Invalid keyword shard')
            write_json(stage / 'keywords' / f'{shard}.json', contents)
        write_json(stage / 'extensions.json', extensions)
        metadata = {"retrieved": retrieved, "extensions": len(extensions),
                    "keywords": keyword_count, "shards": sorted(keywords)}
        if extension_sha256 is not None:
            metadata["extension_sha256"] = extension_sha256
        write_json(stage / 'index.json', metadata)
        validate_capture(stage)
        if data.exists():
            data.rename(backup)
        try:
            stage.rename(data)
        except OSError:
            if backup.exists():
                backup.rename(data)
            raise
    print(f"Imported {len(extensions)} extensions and {keyword_count} keywords")


def main(argv=None):
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--extensions", type=Path)
    parser.add_argument("--keywords", type=Path)
    parser.add_argument("--as-of", type=date.fromisoformat, help="UTC retrieval date of both saved CSV files")
    args = parser.parse_args(argv)
    today = datetime.now(timezone.utc).date()
    replay = [args.extensions, args.keywords, args.as_of]
    if any(replay) and not all(replay):
        parser.error("A replay needs both CSV files and their original --as-of date")
    if args.as_of and args.as_of > today:
        parser.error("A capture cannot have a future date")
    digest = sha256()
    extensions = extension_rows(read_rows(args.extensions, "tldstats-download", digest=digest))
    keywords = keyword_rows(read_rows(args.keywords, "retailstats-download"))
    if not args.as_of and datetime.now(timezone.utc).date() != today:
        raise ValueError("Downloads crossed UTC midnight. Retry for a single dated edition.")
    publish(ROOT / "web/data", extensions, keywords, (args.as_of or today).isoformat(),
            extension_sha256=digest.hexdigest())


if __name__ == "__main__":
    main()

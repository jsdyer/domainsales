"""Verify NameBio aggregate rows, extension periods and the static lookup files."""
from datetime import date
import json
from math import isfinite, sqrt
import re

PERIODS = ("all", "all_retail", "all_wholesale", "5y", "3y", "2y", "1y", "3m", "1m", "1w")
PLACEMENTS = ("exact", "start", "end", "middle")
ROUNDING = 0.00501  # Means and standard deviations are published to cents.


def normalize(name, *, extension=False):
    key = name.strip().lower()
    if not key or (extension and not re.fullmatch(r"(?:[.][^.,\s/]+)+", key)):
        raise ValueError(f"Invalid sales lookup key {name!r}")
    return key


def shard_for(name):
    return name[0] if re.fullmatch("[a-z0-9]", name[0]) else "_"


def check_values(values, *, retail=False, full=False):
    if not isinstance(values, list) or len(values) != (5 if full else 3):
        raise ValueError("Unexpected sales fields")
    if not all(type(x) in (float, int) and 0 <= x < 2**53 and isfinite(x) for x in values):
        raise ValueError("Invalid numeric sales field")
    count, average, high = values[:3]
    floor = 100 if retail else 0
    if (type(count) is not int or not count or type(high) is not int or not high
            or not floor <= average <= high or high > count * (average + ROUNDING)
            or (count == 1 and average != high)):
        raise ValueError("Inconsistent sale count, mean or high")
    if full:
        total, spread = values[3:]
        if (type(total) is not int or not high + floor * (count - 1) <= total <= count * high
                or abs(total/count - average) > ROUNDING):
            raise ValueError("Inconsistent sales total")
        # At least one sale reached the high. The remaining sales have
        # minimum variance when they all have the same price.
        mean = total / count
        minimum = (high - mean) / sqrt(count - 1) if count > 1 else 0
        maximum = sqrt(max(0, (high - mean) * (mean - floor)))
        if not minimum - ROUNDING <= spread <= maximum + ROUNDING:
            raise ValueError("Inconsistent sales standard deviation")


def check_extension(key, records, *, full=False):
    if (normalize(key, extension=True) != key or not isinstance(records, dict)
            or 'all' not in records or records.keys() - set(PERIODS)):
        raise ValueError(f"Invalid extension or missing all-time figures for {key!r}")
    for values in records.values():
        check_values(values, full=full)
    empty = [0] * (5 if full else 3)
    overall = records['all']
    retail = records.get('all_retail', empty)
    wholesale = records.get('all_wholesale', empty)
    mean = (retail[0] * retail[1] + wholesale[0] * wholesale[1]) / overall[0]
    if (overall[0] != retail[0] + wholesale[0] or overall[2] != max(retail[2], wholesale[2])
            or abs(overall[1] - mean) > 2 * ROUNDING
            or (full and overall[3] != retail[3] + wholesale[3])):
        raise ValueError(f"Retail and wholesale do not reconcile for {key}")
    previous = overall
    for period in PERIODS[3:]:
        current = records.get(period, empty)
        if (current[0] > previous[0] or current[2] > previous[2]
                or (full and current[3] > previous[3])
                or (current[0] == previous[0] and current != previous)):
            raise ValueError(f"Inconsistent reporting windows for {key} at {period}")
        previous = current


def unique_object(pairs):
    obj = dict(pairs)
    if len(obj) != len(pairs):
        raise ValueError("Duplicate JSON field or lookup key")
    return obj


def read_object(path):
    data = json.loads(path.read_text(encoding="utf-8"), object_pairs_hook=unique_object)
    if not isinstance(data, dict):
        raise ValueError(f"Expected an object in {path.name}")
    return data


def validate_capture(directory):
    edition = read_object(directory / 'index.json')
    if date.fromisoformat(edition['retrieved']).isoformat() != edition['retrieved']:
        raise ValueError('Invalid retrieval date')
    if 'extension_sha256' in edition and not re.fullmatch(r'[a-f0-9]{64}', edition['extension_sha256']):
        raise ValueError('Invalid extension source fingerprint')
    extensions = read_object(directory / 'extensions.json')
    if (len(extensions) < 100 or len(extensions) != edition['extensions']
            or not {'.ca', '.com'} <= extensions.keys()):
        raise ValueError('Extension coverage disagrees with the saved edition')
    for key, records in extensions.items():
        check_extension(key, records)
    files = sorted((directory / 'keywords').glob('*.json'))
    if [f.stem for f in files] != edition['shards']:
        raise ValueError('Keyword files disagree with the saved edition')
    count = 0
    for path in files:
        keywords = read_object(path)
        if not keywords:
            raise ValueError(f"Empty keyword file {path.name}")
        for name, records in keywords.items():
            if normalize(name) != name or shard_for(name) != path.stem:
                raise ValueError(f"Misplaced or noncanonical keyword in {path.name}")
            if not isinstance(records, dict) or not records or records.keys() - set(PLACEMENTS):
                raise ValueError(f"Invalid placements in {path.name}")
            for values in records.values():
                check_values(values, retail=True, full=True)
        count += len(keywords)
    if count < 1000 or count != edition['keywords']:
        raise ValueError('Keyword count disagrees with the saved edition')

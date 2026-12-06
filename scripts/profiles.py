"""Publish selected keyword evidence without duplicating Domain Market Almanac extension pages."""
from html import escape
import json
from urllib.parse import urlencode

from result_pages import link, publish, table

# Terms have distinct research uses and enough recorded evidence to interpret counts.
KEYWORDS = ("linux", "unix", "server", "software", "canada", "canadian", "vancouver", "maple", "cloud", "domains", "hosting", "open", "code", "games")
PLACEMENTS = (("exact", "Whole name"), ("start", "Start"), ("end", "End"), ("middle", "Middle"))


def publish_profiles(stage, tool):
    directory = stage / "data"
    edition = json.loads((directory / "index.json").read_text())
    shards = {letter: json.loads((directory / "keywords" / f"{letter}.json").read_text())
              for letter in sorted({key[0] for key in KEYWORDS})}
    records = []
    for key in KEYWORDS:
        metrics = shards[key[0]].get(key, {})
        placements = [(label, metrics.get(id_, [0, None, None])) for id_, label in PLACEMENTS]
        total = sum(values[0] for _, values in placements)
        if total < 10:
            continue
        leading, values = max(placements, key=lambda pair: pair[1][0])
        title = f'Reported retail domain sales with the keyword “{key}”'
        intro = (f'NameBio’s retail keyword capture reports placement counts for “{key}” that sum to {total:,}. '
                 f'The most common placement is {leading.lower()}, with {values[0]:,} recorded sales.')
        rows = ((label, f"{count:,}", f"USD {average:,.2f}" if count else "—", f"USD {maximum:,.2f}" if count else "—")
                for label, (count, average, maximum, *_) in placements)
        body = table(f'Retail sales by position of “{key}”', ("Placement", "Sales", "Average reported price", "Highest reported price"), rows)
        exact = metrics.get("exact")
        if exact and len(exact) >= 5 and exact[0] > 1:
            n, avg, high, volume, _ = exact
            rest = volume-high
            body += (f'<h2>What happens without the biggest whole-name sale?</h2>'
                     f'<p>The {n:,} sales totalled USD {volume:,}. One sale of USD {high:,} accounted for '
                     f'{high/volume:.1%} of that total. Removing it leaves USD {rest:,} across {n-1:,} '
                     f'other transaction{"s" if n>2 else ""}, averaging USD {rest/(n-1):,.2f} '
                     f'compared with USD {avg:,.2f} originally.</p>')
        body += (f"<p>Retrieved {escape(edition['retrieved'])}. NameBio’s published keyword source covers reported retail sales of at least USD 100. "
                 "Averages can be influenced by individual sales. These rows do not provide valuations or reveal the sold names.</p>")
        body += '<p>' + link(tool["url"] + "?" + urlencode({"keyword": key})+"#retail", f'Open the “{key}” lookup and try another keyword') + ' · ' + link("https://api.namebio.com/docs/#FreeEndpoints", "NameBio keyword source and attribution") + '</p>'
        body += '<p>' + link("https://api.namebio.com/retailstats-download", "Current NameBio keyword CSV") + ' · Find the keyword row and compare the count, total and high for each position. Newer editions can differ.</p>'
        related = {"canada": "canadian", "canadian": "canada", "games": "code", "code": "games"}.get(key)
        if related and sum(item[0] for item in shards[related[0]].get(related, {}).values()) >= 10:
            body += '<p>' + link("https://coolcode.ca" + tool["url"] + "records/" + related + "/", f'Compare keyword “{related}”') + '</p>'
        body += '<p>' + link("/domainalmanac/records/", "Compare domain extension histories in Domain Market Almanac") + '</p>'
        records.append((key, f"“{key}” domain sales by position", title, intro, body))
    publish(stage, tool, "records", "Domain keyword sales by position",
            "Explore selected keywords with reported retail sales and compare their position, sales counts and USD prices.", records)

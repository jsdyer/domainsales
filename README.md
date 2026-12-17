# Domain Sales

Compare reported domain-name sales across extensions and look up aggregate retail sales by keyword placement.

<!-- coolcode:guide -->
Compare .ca, .com, .games and .lol for the past year, then switch to all-time retail. Use “cloud” to see how recorded retail sales differ when the keyword is the whole name, at the start, at the end or in the middle.
Try **linux**. Switch between the whole name and longer names. See the share of the money from one highest sale and how much the average changes when you remove it.
<!-- /coolcode:guide -->

The [NameBio free aggregate downloads](https://api.namebio.com/docs/#FreeEndpoints) provide extension-wide and retail keyword statistics. Prices are in USD. The keyword source includes retail sales of US$100 or more. Coverage reflects NameBio’s recorded sales. The project makes no requests to the provider when a visitor searches and uses the standard CoolCode aggregate visit counter.

Open a comparison directly with `?extensions=.org,.ca&period=3m` for three months or omit the period for a year, as used by RegistrarWatch. Reporting windows are relative to the saved edition. The Almanac link carries up to three recognized extensions and the selected period into its separately refreshed comparison. Check the date on each side before comparing counts. Editing a retail keyword clears the previous result.

The keyword arrays contain count, mean, high, total and standard deviation in that order. Use the source total to avoid rounding error. For three observations the optional estimate checks whether exactly one pair of whole-dollar prices of at least USD 100 fits the remaining sum, high and rounded population spread. This is conditional arithmetic. The download contains no identified transactions. A keyword and position enter the URL only through an explicit link such as `?keyword=linux&position=exact#retail`.

## Checking a capture

The 2026-12-06 edition has 746 distinct extensions. Two source labels for `.bot` differed by a trailing space and held complementary periods. Its 78 reported sales include 47 retail and 31 wholesale. A trailing space on `.in.com` also prevented lookup. Both corrections preserve the original observation date, values and keyword files.

The importer trims and lowercases lookup keys. It combines extension rows only when their populated periods are disjoint. Overlapping periods, repeated keyword keys, incomplete CSV rows and inconsistent totals stop the import before it replaces the saved edition. A new capture replaces the full set of keyword files. The offline build rechecks file membership, counts, keyword placement figures, reporting windows, and retail and wholesale figures against the combined totals. For a local test, run `python3 -m unittest discover -s tests -p test_collect.py -v`.

## Expand or customize

Run `python3 scripts/collect.py` for an updated capture or pass `--extensions FILE --keywords FILE` for downloaded copies. Review the reported counts and any data diffs. The collector accepts all source extensions and keywords. The visitor can search any published value. Run `node --test tests/*.test.mjs`, `python3 -m unittest discover -s tests -v` and `python3 scripts/build.py`. GitHub Actions publishes the checked-in capture with the static site.

The offline build also publishes `/records/` and a project sitemap from the same saved data used by the browser. The index links to each reported result, the source and a preselected explorer.

# Domain Sales

Compare reported domain-name sales across extensions and look up aggregate retail sales by keyword placement.

<!-- coolcode:guide -->
Compare .ca, .com, .games and .lol for the past year, then switch to all-time retail. Use “cloud” to see how recorded retail sales differ when the keyword is the whole name, at the start, at the end or in the middle.
<!-- /coolcode:guide -->

The [NameBio free aggregate downloads](https://api.namebio.com/docs/#FreeEndpoints) provide extension-wide and retail keyword statistics. Prices are in USD. The keyword source includes retail sales of US$100 or more. Coverage reflects NameBio’s recorded sales. The project makes no requests to the provider when a visitor searches and uses the standard CoolCode aggregate visit counter.

## Expand or customize

Run `python3 scripts/collect.py` for an updated capture or pass `--extensions FILE --keywords FILE` for downloaded copies. Review the reported counts and any data diffs. The collector accepts all source extensions and keywords. The visitor can search any published value. Run `node --test tests/*.test.mjs`, `python3 -m unittest discover -s tests -v` and `python3 scripts/build.py`. GitHub Actions publishes the checked-in capture with the static site.

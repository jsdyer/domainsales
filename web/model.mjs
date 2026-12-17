export const periods = { "1y": "Past year", "3m": "Past three months", "1m": "Past month",
  "1w": "Past week", "2y": "Past two years", "3y": "Past three years", "5y": "Past five years",
  all: "All reported sales", all_retail: "All reported retail sales", all_wholesale: "All reported wholesale sales" };

export const placements = { exact: "Whole name", start: "Start", end: "End", middle: "Middle" };

export function extensionList(value) {
  return [...new Set(value.toLowerCase().split(/[,\s]+/).filter(Boolean)
    .map(term => `.${term.replace(/^\./, "")}`))];
}

export function keywordShard(keyword) {
  return /^[a-z0-9]/.test(keyword) ? keyword[0] : "_";
}

// For three whole-dollar observations the population spread decreases as
// the smaller of the two unknown prices approaches half their sum. Search
// the rounded interval and only show a pair when exactly one split fits.
export function possiblePair([n,,high,total,spread]) {
  if (n !== 3 || !Number.isSafeInteger(total) || !Number.isSafeInteger(high) || !Number.isFinite(spread)) return null;
  const rest=total-high, mean=total/3;
  let lo=Math.max(100,rest-high), hi=Math.floor(rest/2);
  const sd=x=>Math.hypot(x-mean,rest-x-mean,high-mean)/Math.sqrt(3);
  const limit=hi;
  while (lo<hi) {
    const mid=Math.floor((lo+hi)/2);
    if (sd(mid)>spread+0.00500001) lo=mid+1;
    else hi=mid;
  }
  const fits=x=>Math.abs(sd(x)-spread)<=0.00500001;
  return lo<=limit && fits(lo) && !(lo<limit && fits(lo+1)) ? [lo,rest-lo] : null;
}

export function impact(values) {
  const [n,average,high,total,spread]=values;
  if (!n || !(total>0)) return null;
  return {n,average,high,total,spread,share:high/total,rest:total-high,
    remainingMean:n>1?(total-high)/(n-1):null,pair:possiblePair(values)};
}

// The Almanac carries explicit zero windows. Domain Sales omits just those
// windows. Absence of an entire extension in either file is a different case.
export function almanacEdition(data, saved, extensions) {
  const checked = data.checked_at;
  const invalid = () => { throw Error("Cannot verify the Almanac figures."); };
  if (!/^\d{4}-\d{2}-\d{2}$/.test(checked) || !Number.isFinite(Date.parse(checked)) ||
      new Date(checked).toISOString().slice(0,10) !== checked ||
      data.download_url !== "https://api.namebio.com/tldstats-download" ||
      !data.attribution?.includes("Prices in US dollars.") ||
      !/^[a-f0-9]{64}$/.test(data.source_sha256) ||
      !Array.isArray(data.records) || !data.records.length ||
      !Number.isSafeInteger(data.source_rows) || data.source_rows < data.records.length) invalid();

  const byName = new Map();
  const sameFile = data.source_sha256 === saved.extension_sha256;
  for (const row of data.records) {
    const key = row.extension.trim().toLowerCase();
    if (!/^(?:[.][^.,\s/]+)+$/u.test(key) || byName.has(key)) invalid();
    const stats = {};
    for (const period of Object.keys(periods)) {
      const {sale_count:n, price_sum:sum, price_avg:avg, price_max:high} = row.periods[period] ?? {};
      if (![n, sum, high].every(v => Number.isSafeInteger(v) && v >= 0) ||
          !Number.isFinite(avg) || avg < 0 || avg > high || sum < high || sum > high * n ||
          (n ? !high || Math.abs(sum / n - avg) > 0.00501 : avg !== 0)) invalid();
      if (sameFile) {
        const capture = extensions[key]?.[period] ?? [0, 0, 0];
        if (capture[0] !== n || capture[1] !== avg || capture[2] !== high) invalid();
      }
      if (n) stats[period] = [n, avg, high];
    }
    const {all, all_retail:retail, all_wholesale:wholesale} = row.periods;
    if (!all.sale_count || all.sale_count !== retail.sale_count + wholesale.sale_count ||
        all.price_sum !== retail.price_sum + wholesale.price_sum ||
        all.price_max !== Math.max(retail.price_max, wholesale.price_max)) invalid();
    // Windows are nested within one file. Never enforce this across dates.
    let wider = all;
    for (const period of ["5y", "3y", "2y", "1y", "3m", "1m", "1w"]) {
      const current = row.periods[period];
      if (current.sale_count > wider.sale_count || current.price_sum > wider.price_sum ||
          current.price_max > wider.price_max || (current.sale_count === wider.sale_count &&
          (current.price_sum !== wider.price_sum || current.price_max !== wider.price_max))) invalid();
      wider = current;
    }
    byName.set(key, stats);
  }
  if (sameFile && byName.size !== Object.keys(extensions).length) invalid();
  return {checked, byName, sameFile};
}

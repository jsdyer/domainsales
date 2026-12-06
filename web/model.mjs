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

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

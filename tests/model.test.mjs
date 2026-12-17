import assert from "node:assert/strict";
import test from "node:test";
import { extensionList, keywordShard } from "../web/model.mjs";

test("accepts additional extensions and de-duplicates inputs", () => {
  assert.deepEqual(extensionList("CA, .ca, .app .co.uk"), [".ca", ".app", ".co.uk"]);
});

test("selects only a fixed safe data shard", () => {
  assert.equal(keywordShard("cloud"), "c");
  assert.equal(keywordShard("8bit"), "8");
  assert.equal(keywordShard("../site"), "_");
});

import {impact,possiblePair} from "../web/model.mjs";

test("uses the published total even when the mean was rounded",()=>{
  const x=impact([3,68416.33,200000,205249,93066.53]);
  assert.equal(x.rest,5249);
  assert.equal(x.remainingMean,2624.5);
  assert.deepEqual(x.pair,[100,5149]);
  assert.equal(impact([1,100,100,100,0]).remainingMean,null);
  assert.equal(impact([2,150,150,300,0]).remainingMean,150);
  assert.equal(impact([0,null,null,0,0]),null);
});
test("ambiguous, impossible or larger samples never yield individual estimates",()=>{
  assert.equal(possiblePair([3,0,200000,210000,91923.88]),null);
  assert.equal(possiblePair([3,0,100,299,0]),null);
  assert.equal(possiblePair([20,1986.50,8200,39730,2045.30]),null);
  assert.deepEqual(possiblePair([3,100,100,300,0]),[100,100]);
});

import {almanacEdition, periods} from "../web/model.mjs";

function edition() {
  const metrics = {sale_count:2, price_sum:301, price_avg:150.50, price_max:200};
  const windows = Object.fromEntries(Object.keys(periods).map(p => [p,
    p === "1w" || p === "all_wholesale" ? {sale_count:0,price_sum:0,price_avg:0,price_max:0} : {...metrics}]));
  return {checked_at:"2026-12-06", download_url:"https://api.namebio.com/tldstats-download",
    attribution:"Prices in US dollars.", source_sha256:"a".repeat(64), source_rows:2,
    records:[{extension:" .CA ",periods:windows}]};
}

test("compare by normalized extension and period and distinguish zero from missing", () => {
  const a = almanacEdition(edition(), {}, {});
  assert.deepEqual(a.byName.get(".ca")["1y"], [2,150.5,200]);
  assert.equal(a.byName.get(".ca")["1w"], undefined);
  assert.equal(a.byName.has(".absent"), false);
  assert.equal(a.sameFile, false);
});

test("a matching extension CSV fingerprint requires identical results in all windows", () => {
  const saved = {extension_sha256:"a".repeat(64)};
  const d = edition();
  const ext = Object.fromEntries(Object.keys(periods).filter(p => d.records[0].periods[p].sale_count)
    .map(p => [p, [2,150.5,200]]));
  assert.equal(almanacEdition(d, saved, {".ca":ext}).sameFile, true);
  assert.throws(() => almanacEdition(d, saved, {".ca":ext, ".unexpected":{}}));
  delete ext["5y"];
  assert.throws(() => almanacEdition(d, saved, {".ca":ext}));
});

test("reject duplicate keys, incomplete periods, mixed sources and broken totals", () => {
  for (const alter of [
    x => x.records.push({...x.records[0],extension:".ca"}),
    x => delete x.records[0].periods["3m"],
    x => x.checked_at = "2026-02-30",
    x => x.download_url = "another source",
    x => x.attribution = "Prices in CAD",
    x => x.records[0].periods["1y"].price_avg = 149,
    x => x.records[0].periods.all_wholesale = x.records[0].periods.all,
    x => x.records[0].periods["1w"].price_max = 5,
    x => x.records[0].periods["1y"] = x.records[0].periods["1w"],
  ]) {
    const data = edition();
    alter(data);
    assert.throws(() => almanacEdition(data, {}, {}));
  }
});

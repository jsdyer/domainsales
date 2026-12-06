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

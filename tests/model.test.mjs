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

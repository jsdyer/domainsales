import { extensionList, keywordShard, periods, placements } from "./model.mjs";

const get = id => document.getElementById(id);
const count = new Intl.NumberFormat("en-CA");
const money = new Intl.NumberFormat("en-US", { style: "currency", currency: "USD", currencyDisplay: "code" });
const shards = new Map();
let edition;
let extensions;
let keywordRequest = 0;

async function load(path) {
  const response = await fetch(new URL(path, import.meta.url));
  if (!response.ok) throw new Error("The published data file could not be loaded.");
  return response.json();
}

function table(id, column, rows) {
  const target = get(id);
  target.replaceChildren();
  const head = target.createTHead().insertRow();
  for (const text of [column, "Sales", "Average price", "Highest price"]) {
    const cell = document.createElement("th");
    cell.scope = "col";
    cell.textContent = text;
    head.append(cell);
  }
  const body = target.createTBody();
  for (const [name, values] of rows) {
    const row = body.insertRow();
    const [n, avg, max] = values ?? [0, null, null];
    const label = document.createElement("th");
    label.scope = "row";
    label.textContent = name;
    row.append(label);
    for (const value of [count.format(n), avg === null ? "—" : money.format(avg), max === null ? "—" : money.format(max)]) {
      row.insertCell().textContent = value;
    }
  }
}

function compare() {
  if (!extensions) return;
  const selected = extensionList(get("extension-list").value);
  const period = get("period").value;
  const missing = selected.filter(name => !Object.hasOwn(extensions, name));
  get("extension-status").textContent = !selected.length ? "Enter one or more extensions." :
    missing.length ? `No extension record for ${missing.join(", ")} in this capture.` : "";
  const known = selected.filter(name => Object.hasOwn(extensions, name));
  const picks = known.slice(0,3);
  const query = new URLSearchParams({tld:picks[0] || "",compare:picks[1] || "",also:picks[2] || "",period});
  const almanac = get("almanac");
  almanac.href = "https://coolcode.ca/domainalmanac/" + (picks.length ? "?" + query : "");
  almanac.textContent = picks.length
    ? "Check " + picks.join(", ") + " in the latest Domain Market Almanac edition" + (known.length > 3 ? " (first three extensions)" : "")
    : "Check the latest extension figures in Domain Market Almanac";
  table("extension-results", "Extension", known
    .map(name => [name, extensions[name][period]]));
}

async function keyword() {
  if (!edition) return;
  const request = ++keywordRequest;
  const term = get("keyword").value.trim().toLowerCase();
  const shard = keywordShard(term);
  const status = get("keyword-status");
  get("keyword-results").replaceChildren();
  status.textContent = "Looking up the published keyword…";
  try {
    if (edition.shards.includes(shard) && !shards.has(shard)) {
      shards.set(shard, load(`data/keywords/${shard}.json`).catch(error => {
        shards.delete(shard);
        throw error;
      }));
    }
    const records = await shards.get(shard);
    if (request !== keywordRequest) return;
    if (!records || !Object.hasOwn(records, term)) {
      status.textContent = `No retail keyword record for “${term}” in this capture.`;
      return;
    }
    status.textContent = `Retail keyword: ${term}`;
    table("keyword-results", "Position", Object.entries(placements).map(([id, label]) => [label, records[term][id]]));
  } catch (error) {
    if (request === keywordRequest) status.textContent = error.message;
  }
}

for (const [id, label] of Object.entries(periods)) get("period").add(new Option(label, id));
get("extensions").addEventListener("submit", event => { event.preventDefault(); compare(); });
get("period").addEventListener("change", compare);
get("extension-list").addEventListener("input", compare);
get("keyword").addEventListener("input", () => {
  // An in-flight response for the previous word must not appear below a new input.
  keywordRequest++;
  get("keyword-results").replaceChildren();
  get("keyword-status").textContent = get("keyword").value.trim() ? "Choose Find keyword to see these results." : "";
});
get("keywords").addEventListener("submit", event => { event.preventDefault(); keyword(); });
try {
  [edition, extensions] = await Promise.all([load("data/index.json"), load("data/extensions.json")]);
  get("capture").textContent = `Retrieved ${edition.retrieved} · ${count.format(edition.extensions)} extensions · ${count.format(edition.keywords)} retail keywords`;
  const params = new URL(location.href).searchParams;
  const requested = params.get("extensions")?.trim();
  if (requested && requested.length <= 300) get("extension-list").value = requested;
  compare();
  const preset = params.get("keyword");
  if (preset && preset.length <= 100) {
    get("keyword").value = preset;
    keyword();
  }
} catch (error) {
  get("capture").textContent = error.message;
}

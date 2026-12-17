import { extensionList, keywordShard, periods, placements, impact, almanacEdition } from "./model.mjs?v=3";

const get = id => document.getElementById(id);
const count = new Intl.NumberFormat("en-CA");
const money = new Intl.NumberFormat("en-US", { style: "currency", currency: "USD", currencyDisplay: "code" });
const shards = new Map();
let edition;
let extensions;
let other;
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
  for (const [name, values, labelText] of rows) {
    const row = body.insertRow();
    const [n, avg, max] = values ?? [0, null, null];
    const label = document.createElement("th");
    label.scope = "row";
    label.textContent = name;
    if (labelText) label.append(node("small", labelText));
    row.append(label);
    if (values === null) {
      const cell = row.insertCell();
      cell.colSpan = 3;
      cell.textContent = "Not listed in this edition";
      continue;
    }
    for (const value of [count.format(n), avg === null ? "—" : money.format(avg), max === null ? "—" : money.format(max)]) {
      const cell = row.insertCell();
      cell.dataset.label = head.cells[cell.cellIndex].textContent;
      cell.textContent = value;
    }
  }
}

function compare() {
  if (!extensions) return;
  const selected = extensionList(get("extension-list").value);
  const period = get("period").value;
  const known = selected.filter(name => Object.hasOwn(extensions, name) || other?.byName.has(name));
  const missing = selected.filter(name => !known.includes(name));
  get("extension-status").textContent = !selected.length ? "Enter one or more extensions." :
    missing.length ? `No extension record for ${missing.join(", ")} in ${other ? "either edition" : "the saved edition"}.` : "";
  const listed = known.filter(name => !other || other.byName.has(name));
  const picks = listed.slice(0,3);
  const query = new URLSearchParams({tld:picks[0] || "",compare:picks[1] || "",also:picks[2] || "",period});
  const almanac = get("almanac");
  almanac.href = "https://coolcode.ca/domainalmanac/" + (picks.length ? "?" + query : "");
  almanac.textContent = picks.length
    ? "Open " + picks.join(", ") + " in Domain Market Almanac" + (listed.length > 3 ? " (first three extensions)" : "")
    : "Check the latest extension figures in Domain Market Almanac";
  const rows = [];
  for (const name of known) {
    rows.push([name, extensions[name] ? extensions[name][period] : null,
      other ? "Domain Sales · " + edition.retrieved : ""]);
    if (other) rows.push([name, other.byName.has(name) ? other.byName.get(name)[period] : null,
      "Almanac · " + other.checked]);
  }
  const target = get("extension-results");
  target.classList.toggle("paired", Boolean(other));
  table("extension-results", "Extension", rows);
  if (known.length) target.createCaption().textContent = periods[period] +
    (other ? " · NameBio reports by edition" : " · Domain Sales · " + edition.retrieved);
  if (other) {
    const note = other.sameFile ? "Both editions use the same source file."
      : other.checked === edition.retrieved ? "Two downloads on the same date can differ."
      : other.checked < edition.retrieved ? "The Almanac check is older than the saved edition."
      : "The Almanac check is newer than the saved edition.";
    get("edition-status").textContent = note + (period.startsWith("all")
      ? " Each total includes all reports in its category at that date."
      : " Reports can enter or leave a rolling window. A lower count alone doesn’t mean sales slowed.");
  }
}

let result;
function node(tag,text) {
  const el=document.createElement(tag);
  if (text) el.textContent=text;
  return el;
}
function explain() {
  const position=get("position").value;
  const stats=impact(result.values[position]);
  const panel=get("impact");
  panel.replaceChildren();
  get("permalink").href="?"+new URLSearchParams({keyword:result.term,position})+"#retail";
  const examples={exact:"word.tld",start:"wordshop.tld",end:"myword.tld",middle:"mywordshop.tld"};
  panel.append(node("p","Example pattern · "+examples[position].replace("word",()=>result.term)+" (illustration only)"));
  if (!stats) {
    panel.append(node("p","This capture has no dollar total for that position."));
    return;
  }
  const {n,average,high,total,spread,share,rest,remainingMean,pair}=stats;
  const percent=new Intl.NumberFormat("en-CA",{style:"percent",maximumFractionDigits:1}).format(share);
  panel.append(node("strong",count.format(n)+(n===1?" sale":" sales")+" totalling "+money.format(total)));
  const bar=node("div");
  bar.className="share";
  bar.setAttribute("aria-hidden","true");
  const fill=node("span");
  fill.style.width=100*share+"%";
  bar.append(fill);
  panel.append(bar,node("p","The highest sale accounted for "+percent+" of the money ("+money.format(high)+")."));
  if (n===1) {
    panel.append(node("p","This single sale sets both the average and the high. Removing it leaves no comparison."));
    return;
  }
  panel.append(node("p","Set that sale aside and the remaining "+count.format(n-1)+(n===2?" sale totals ":" sales total ")+money.format(rest)+"."),
    node("strong","Average with all sales · "+money.format(average)),
    node("strong","Average without one highest sale · "+money.format(remainingMean)));
  const detail=node("details");
  detail.append(node("summary",pair?"Which two prices fit these figures?":"How this comparison works"),
    node("p","Subtract one highest price from the published total, then divide by the remaining count. If several sales tied for highest, only one is removed. This sensitivity check cannot predict the next sale."),
    node("p","NameBio reports a standard deviation of "+money.format(spread)+". This describes how spread out the prices were around the average."));
  if (pair) detail.append(node("p","One possible reconstruction is "+money.format(pair[0])+" and "+money.format(pair[1])+" alongside the highest sale. Only this pair fits if prices are whole US dollars of at least $100 and the published spread is a population standard deviation rounded to cents. These amounts are inferred. No individual transaction or extension is identified."));
  panel.append(detail);
}
get("position").addEventListener("change",explain);
function clearKeyword() {
  get("keyword-results").replaceChildren();
  get("breakdown").hidden=true;
  get("impact").replaceChildren();
  get("permalink").removeAttribute("href");
}

async function keyword(preferred="") {
  if (!edition) return;
  const request = ++keywordRequest;
  const term = get("keyword").value.trim().toLowerCase();
  const shard = keywordShard(term);
  const status = get("keyword-status");
  clearKeyword();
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
    result={term,values:records[term]};
    const options=Object.entries(placements).filter(([id])=>result.values[id]?.[0]);
    get("position").replaceChildren(...options.map(([id,label])=>new Option(label,id)));
    if (options.some(([id])=>id===preferred)) get("position").value=preferred;
    if (options.length) {
      explain();
      get("breakdown").hidden=false;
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
  clearKeyword();
  get("keyword-status").textContent = get("keyword").value.trim() ? "Choose Find keyword to see these results." : "";
});
get("keywords").addEventListener("submit", event => { event.preventDefault(); keyword(); });
const compareEditions = get("compare-editions");
const initialLabel = compareEditions.textContent;
const initialStatus = get("edition-status").textContent;
compareEditions.addEventListener("click", async () => {
  const status = get("edition-status");
  if (other) {
    other = undefined;
    compareEditions.textContent = initialLabel;
    status.textContent = initialStatus;
    compare();
    return;
  }
  compareEditions.disabled = true;
  status.textContent = "Checking the published Almanac edition…";
  try {
    const url = new URL("../domainalmanac/data/market.json", import.meta.url);
    const response = await fetch(url, {referrerPolicy:"no-referrer", credentials:"omit",
      cache:"no-cache", signal:AbortSignal.timeout(15000)});
    if (!response.ok) throw Error();
    other = almanacEdition(await response.json(), edition, extensions);
    compareEditions.textContent = "Show Domain Sales only";
    compare();
  } catch {
    status.textContent = "Couldn’t load or verify the Almanac. The saved Domain Sales figures are still available.";
  } finally {
    compareEditions.disabled = false;
  }
});

// Apply shared presets before a visitor can edit the controls during loading.
const params = new URL(location.href).searchParams;
const windowId = params.get("period");
if (Object.hasOwn(periods, windowId)) get("period").value = windowId;
const requested = params.get("extensions")?.trim();
if (requested && requested.length <= 300) get("extension-list").value = requested;
const preset = params.get("keyword");
if (preset && preset.length <= 100) get("keyword").value = preset;
try {
  [edition, extensions] = await Promise.all([load("data/index.json"), load("data/extensions.json")]);
  get("capture").textContent = `Retrieved ${edition.retrieved} · ${count.format(edition.extensions)} extensions · ${count.format(edition.keywords)} retail keywords`;
  compareEditions.disabled = false;
  compare();
  if (get("keyword").value.trim()) keyword(keywordRequest ? "" : params.get("position"));
} catch (error) {
  get("capture").textContent = error.message;
}

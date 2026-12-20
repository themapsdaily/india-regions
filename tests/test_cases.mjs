// node --test tests/  — replays cases.json and golden.json against the JS port.
import { test } from "node:test";
import assert from "node:assert/strict";
import { readFileSync } from "node:fs";
import { createRequire } from "node:module";

const require = createRequire(import.meta.url);
const ir = require("../js/index.js");
const load = (f) => JSON.parse(readFileSync(new URL(f, import.meta.url), "utf8"));
const C = load("./cases.json");
const G = load("./golden.json");

const id = (x) => (x ? x.id : null);

test("normalizeState", () => {
  for (const [name, want] of C.normalize_state) assert.equal(ir.normalizeState(name), want, name);
});
test("matchState", () => {
  for (const [name, want] of C.match_state) assert.equal(id(ir.matchState(name)), want, name);
});
test("resolveStateForYear", () => {
  for (const [sid, y, want] of C.resolve_state_for_year) assert.equal(ir.resolveStateForYear(sid, y), want, `${sid} ${y}`);
  assert.equal(ir.resolveStateForYear("bombay", 1975, { strict: false }), "bombay");
});
test("originState / eraStateId / mergeGroup / normalizeRegion", () => {
  for (const [sid, want] of C.origin_state) assert.equal(ir.originState(sid), want);
  for (const [sid, y, want] of C.era_state_id) assert.equal(ir.eraStateId(sid, y), want);
  for (const [sid, y, want] of C.merge_group) assert.equal(ir.mergeGroup(sid, y), want);
  for (const [n, y, want] of C.normalize_region) assert.equal(ir.normalizeRegion(n, y), want);
});
test("matchDistrict", () => {
  for (const [n, s, y, want] of C.match_district) assert.equal(id(ir.matchDistrict(n, s, y)), want, `${n} ${s} ${y}`);
  const m = ir.matchDistrict("Gurgaon", "Haryana", 2020);
  assert.equal(m.via, "gurgaon-district");
});
test("districtForYear / codes / guard", () => {
  for (const [d, y, want] of C.district_for_year) assert.deepEqual(ir.districtForYear(d, y), want);
  for (const [c, want] of C.district_by_lgd) assert.equal(id(ir.districtByLgd(c)), want);
  for (const [c, want] of C.district_by_census2011) assert.equal(id(ir.districtByCensus2011(c)), want);
  for (const [a, b] of C.similarity_zero) assert.equal(ir.similarity(a, b), 0);
  assert.equal(ir.statesInYear(2026).length, C.counts.states_in_2026);
});
test("golden: same answers as Python", () => {
  G.resolve_keys.forEach(([sid, y], i) => assert.equal(ir.resolveStateForYear(sid, y), G.resolve[i], `${sid} ${y}`));
  for (const row of G.match) {
    const m = ir.matchDistrict(row.name, row.state, row.year);
    assert.deepEqual(m ? [m.id, m.score, m.method, m.via] : null, row.want, JSON.stringify(row));
  }
  for (const [a, b, want] of G.similarity) assert.equal(ir.similarity(a, b), want, `${a} | ${b}`);
});

test("normalizeStateKey / normalizeDistrictKey / sameTerritory / isValidInYear", () => {
  for (const [name, want] of C.normalize_state_key) assert.equal(ir.normalizeStateKey(name), want, String(name));
  for (const [name, want] of C.normalize_district_key) assert.equal(ir.normalizeDistrictKey(name), want, String(name));
  for (const [a, b, want] of C.same_territory) assert.equal(ir.sameTerritory(a, b), want, `${a} vs ${b}`);
  for (const [sid, y, want] of C.is_valid_in_year) assert.equal(ir.isValidInYear(sid, y), want, `${sid} ${y}`);
  assert.equal(ir.isValidInYear("odisha", true), false);
});

test("matchState detail / extra / normalizeRegion options", () => {
  for (const [name, wantId, wantMethod, wantScore] of C.match_state_detail) {
    const m = ir.matchState(name);
    assert.ok(m, name);
    assert.deepEqual([m.id, m.method, m.score], [wantId, wantMethod, wantScore], name);
  }
  assert.equal(ir.matchState("Utter Pradesh", { cutoff: 0.95 }), null);
  assert.equal(ir.normalizeState("Custom Region", { "Custom Region #": "gujarat" }), "gujarat");
  assert.equal(ir.normalizeRegion("Orissa"), "odisha");
  assert.equal(ir.normalizeRegion("Orissa", 1900), null);
  assert.equal(ir.normalizeRegion("Orissa", 1900, { strict: false }), "odisha");
  assert.equal(ir.getState("gujarat").code, "GJ");
  assert.equal(ir.getState("nowhere"), null);
});

test("getDistrict / districtPeriods / districtsInYear / districtCandidates / matchDistricts", () => {
  assert.equal(ir.getDistrict("mahabubnagar-district", 2012).state, "andhra-pradesh");
  assert.equal(ir.getDistrict("mahabubnagar-district", 2020).state, "telangana");
  assert.equal(ir.getDistrict("mahabubnagar-district").state, "telangana");
  assert.equal(ir.getDistrict("nowhere-district"), null);
  assert.equal(ir.districtPeriods("mahabubnagar-district").length, 2);
  assert.deepEqual(ir.districtPeriods("nowhere-district"), []);

  assert.equal(ir.districtsInYear(2020, "gujarat").length, ir.districtsInYear(2020, "GJ").length);
  assert.ok(ir.districtsInYear(2026, null, { officialOnly: false }).length > ir.districtsInYear(2026, null, { officialOnly: true }).length);
  assert.deepEqual(ir.districtsInYear("bad"), []);

  const cands = ir.districtCandidates("Aurangabad", null, 2020);
  assert.deepEqual(cands.map((m) => m.id), ["aurangabad-br-district", "aurangabad-mh-district"]);
  assert.equal(ir.districtCandidates("Aurangabad", null, 2020, { limit: 1 }).length, 1);
  assert.deepEqual(ir.districtCandidates("Aurangabad", "Narnia"), []);

  const batch = ir.matchDistricts(["Gurgaon", "Narnia"], "Haryana", 2020);
  assert.equal(batch.Gurgaon.id, "gurugram-district");
  assert.equal(batch.Narnia, null);
});

test("prototype-key safety across JS lookups", () => {
  for (const key of ["toString", "constructor", "valueOf", "__proto__"]) {
    assert.equal(ir.eraStateId(key, 2020), key);
    assert.equal(ir.originState(key), key);
    assert.equal(ir.resolveStateForYear(key, 2020), null);
    assert.equal(ir.sameTerritory(key, "gujarat"), false);
    assert.deepEqual(ir.districtForYear(key, 2020), []);
  }
});

test("TypeScript declarations match runtime exports", () => {
  const dts = readFileSync(new URL("../js/index.d.ts", import.meta.url), "utf8");
  const declared = new Set([...dts.matchAll(/export (?:const|function) (\w+)/g)].map((m) => m[1]));
  for (const name of Object.keys(ir)) {
    assert.ok(declared.has(name), `js/index.d.ts missing export: ${name}`);
  }
});

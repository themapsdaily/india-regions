import json
import shutil
import subprocess
from pathlib import Path

import pytest

import india_regions as ir

HERE = Path(__file__).parent
ROOT = HERE.parent
CASES = json.loads((HERE / "cases.json").read_text("utf-8"))
GOLDEN = json.loads((HERE / "golden.json").read_text("utf-8"))


@pytest.mark.parametrize("name,want", CASES["normalize_state"])
def test_normalize_state(name, want):
    assert ir.normalize_state(name) == want


@pytest.mark.parametrize("name,want", CASES["match_state"])
def test_match_state(name, want):
    m = ir.match_state(name)
    assert (m.id if m else None) == want


@pytest.mark.parametrize("sid,year,want", CASES["resolve_state_for_year"])
def test_resolve(sid, year, want):
    assert ir.resolve_state_for_year(sid, year) == want


def test_resolve_non_strict_returns_input():
    assert ir.resolve_state_for_year("bombay", 1975, strict=False) == "bombay"


@pytest.mark.parametrize("sid,want", CASES["origin_state"])
def test_origin(sid, want):
    assert ir.origin_state(sid) == want


@pytest.mark.parametrize("sid,year,want", CASES["era_state_id"])
def test_era(sid, year, want):
    assert ir.era_state_id(sid, year) == want


@pytest.mark.parametrize("sid,year,want", CASES["merge_group"])
def test_merge(sid, year, want):
    assert ir.merge_group(sid, year) == want


@pytest.mark.parametrize("name,year,want", CASES["normalize_region"])
def test_normalize_region(name, year, want):
    assert ir.normalize_region(name, year) == want


@pytest.mark.parametrize("name,state,year,want", CASES["match_district"])
def test_match_district(name, state, year, want):
    m = ir.match_district(name, state, year)
    assert (m.id if m else None) == want


def test_match_district_reports_the_old_id():
    m = ir.match_district("Gurgaon", "Haryana", 2020)
    assert m.via == "gurgaon-district" and m.in_year


@pytest.mark.parametrize("did,year,want", CASES["district_for_year"])
def test_district_for_year(did, year, want):
    assert ir.district_for_year(did, year) == want


@pytest.mark.parametrize("code,want", CASES["district_by_lgd"])
def test_lgd(code, want):
    rec = ir.district_by_lgd(code)
    assert (rec["id"] if rec else None) == want


@pytest.mark.parametrize("code,want", CASES["district_by_census2011"])
def test_census(code, want):
    rec = ir.district_by_census2011(code)
    assert (rec["id"] if rec else None) == want


@pytest.mark.parametrize("a,b", CASES["similarity_zero"])
def test_direction_guard(a, b):
    assert ir.similarity(a, b) == 0.0


def test_counts():
    assert len(ir.states_in_year(2026)) == CASES["counts"]["states_in_2026"]
    assert len(ir.states_in_year(1950)) >= CASES["counts"]["states_in_1950_min"]


def test_every_present_state_resolves_back_to_1947():
    for s in ir.STATES:
        if s["last_year"] is None:
            for y in range(1947, 2031):
                got = ir.resolve_state_for_year(s["id"], y)
                assert got and ir.is_valid_in_year(got, y), (s["id"], y, got)


def test_every_district_reference_points_somewhere():
    ids = {p["id"] for p in ir.DISTRICTS}
    for p in ir.DISTRICTS:
        assert ir.get_state(p["state"]), p
        for parent in p["parents"]:
            assert parent in ids, p
    for old, new in ir.DISTRICT_ALIASES.items():
        assert new in ids


def test_golden_matches_python():
    """golden.json is generated from this package (scripts/make_golden.py) and
    replayed by the JS tests; it must still describe the Python behaviour."""
    for (sid, year), want in zip(GOLDEN["resolve_keys"], GOLDEN["resolve"]):
        assert ir.resolve_state_for_year(sid, year) == want
    for row in GOLDEN["match"]:
        m = ir.match_district(row["name"], row["state"], row["year"])
        got = [m.id, m.score, m.method, m.via] if m else None
        assert got == row["want"], row
    for row in GOLDEN["similarity"]:
        assert ir.similarity(row[0], row[1]) == row[2]


@pytest.mark.parametrize("name,want", CASES["normalize_state_key"])
def test_normalize_state_key(name, want):
    assert ir.normalize_state_key(name) == want


@pytest.mark.parametrize("name,want", CASES["normalize_district_key"])
def test_normalize_district_key(name, want):
    assert ir.normalize_district_key(name) == want


@pytest.mark.parametrize("a,b,want", CASES["same_territory"])
def test_same_territory(a, b, want):
    assert ir.same_territory(a, b) is want


@pytest.mark.parametrize("sid,year,want", CASES["is_valid_in_year"])
def test_is_valid_in_year(sid, year, want):
    assert ir.is_valid_in_year(sid, year) is want


@pytest.mark.parametrize("name,want_id,want_method,want_score", CASES["match_state_detail"])
def test_match_state_detail(name, want_id, want_method, want_score):
    m = ir.match_state(name)
    assert m is not None
    assert (m.id, m.method, m.score) == (want_id, want_method, want_score)


def test_extra_api_edge_cases():
    assert ir.get_state("gujarat")["code"] == "GJ"
    assert ir.get_state("nowhere") is None
    assert ir.is_valid_in_year("odisha", True) is False
    assert ir.normalize_state("Custom Region", extra={"Custom Region #": "gujarat"}) == "gujarat"
    assert ir.normalize_region("Orissa") == "odisha"
    assert ir.normalize_region("Orissa", 1900) is None
    assert ir.normalize_region("Orissa", 1900, strict=False) == "odisha"
    assert ir.match_state("Utter Pradesh", cutoff=0.95) is None

    # Districts: get_district, district_periods, districts_in_year, district_candidates, match_districts
    assert ir.get_district("mahabubnagar-district", 2012)["state"] == "andhra-pradesh"
    assert ir.get_district("mahabubnagar-district", 2020)["state"] == "telangana"
    assert ir.get_district("mahabubnagar-district")["state"] == "telangana"
    assert ir.get_district("nowhere-district") is None
    assert len(ir.district_periods("mahabubnagar-district")) == 2
    assert ir.district_periods("nowhere-district") == []

    assert len(ir.districts_in_year(2020, "gujarat")) == len(ir.districts_in_year(2020, "GJ"))
    assert len(ir.districts_in_year(2026, official_only=False)) > len(ir.districts_in_year(2026, official_only=True))
    assert ir.districts_in_year("bad") == []

    cands = ir.district_candidates("Aurangabad", year=2020)
    assert [m.id for m in cands] == ["aurangabad-br-district", "aurangabad-mh-district"]
    assert len(ir.district_candidates("Aurangabad", year=2020, limit=1)) == 1
    assert ir.district_candidates("Aurangabad", state="Narnia") == []

    batch = ir.match_districts(["Gurgaon", "Narnia"], state="Haryana", year=2020)
    assert batch["Gurgaon"].id == "gurugram-district"
    assert batch["Narnia"] is None


def test_live_js_python_parity():
    """When Node is installed, verify derived constants and core lookups match JS 1-to-1."""
    if not shutil.which("node"):
        pytest.skip("node not available")
    lgds = sorted({p["lgd_code"] for p in ir.DISTRICTS if p["lgd_code"]})
    cens = sorted({p["census2011_code"] for p in ir.DISTRICTS if p["census2011_code"]})
    payload = {
        "DATA_VERSION": ir.DATA_VERSION,
        "SUCCESSOR": ir.SUCCESSOR,
        "DISTRICT_SUCCESSOR": ir.DISTRICT_SUCCESSOR,
        "DIRECTION_WORDS": sorted(ir.DIRECTION_WORDS),
        "origin_state": {s["id"]: ir.origin_state(s["id"]) for s in ir.STATES},
        "era_state_id": {s["id"]: ir.era_state_id(s["id"], 2010) for s in ir.STATES},
        "merge_group": {s["id"]: ir.merge_group(s["id"], 2021) for s in ir.STATES},
        "lgd": {c: ir.district_by_lgd(c)["id"] for c in lgds},
        "census": {c: ir.district_by_census2011(c)["id"] for c in cens},
    }
    js = """
const ir = require('./js/index.js');
const fs = require('fs');
const want = JSON.parse(fs.readFileSync(0, 'utf8'));
const eq = (label, a, b) => {
  if (JSON.stringify(a) !== JSON.stringify(b)) throw new Error(label + ' mismatch');
};
eq('DATA_VERSION', ir.DATA_VERSION, want.DATA_VERSION);
eq('SUCCESSOR', ir.SUCCESSOR, want.SUCCESSOR);
eq('DISTRICT_SUCCESSOR', ir.DISTRICT_SUCCESSOR, want.DISTRICT_SUCCESSOR);
eq('DIRECTION_WORDS', [...ir.DIRECTION_WORDS].sort(), want.DIRECTION_WORDS);
for (const [k, v] of Object.entries(want.origin_state)) eq('originState:' + k, ir.originState(k), v);
for (const [k, v] of Object.entries(want.era_state_id)) eq('eraStateId:' + k, ir.eraStateId(k, 2010), v);
for (const [k, v] of Object.entries(want.merge_group)) eq('mergeGroup:' + k, ir.mergeGroup(k, 2021), v);
for (const [k, v] of Object.entries(want.lgd)) eq('lgd:' + k, ir.districtByLgd(k)?.id ?? null, v);
for (const [k, v] of Object.entries(want.census)) eq('census:' + k, ir.districtByCensus2011(k)?.id ?? null, v);
"""
    proc = subprocess.run(["node", "-e", js], cwd=ROOT, input=json.dumps(payload), text=True, capture_output=True)
    assert proc.returncode == 0, proc.stderr

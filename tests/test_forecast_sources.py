"""The offline contract should fail when an input, unit or aggregate becomes stale."""

import hashlib
import json
from pathlib import Path

import pytest

from scripts.verify_forecast_sources import REGISTRY, load, validate


def test_forecast_sources_and_reports():
    assert validate(load(REGISTRY)) == {"inputs": 15, "replays": 15, "offline": True}


def test_swapped_strength_digest():
    registry = load(REGISTRY)
    a, b = (registry["sources"][k] for k in ("mitter", "wiedenmann"))
    a["sha256"], b["sha256"] = b["sha256"], a["sha256"]
    with pytest.raises(ValueError, match="Strength source differs"):
        validate(registry)


@pytest.mark.parametrize(
    ("case", "message"),
    [
        ("missing-reader", "entry points"),
        ("unmapped-input", "Missing or unused"),
        ("digest", "source digests differ"),
        ("wrong-units", "missing design"),
        ("wrong-count", "sample count differs"),
        ("missing-terms", "missing terms"),
        ("moved-source", "URL differs"),
        ("diet-url", "Diet diary URL"),
        ("mirror", "PMData revision differs"),
        ("scale-swap", "Scale source labels"),
        ("report-drift", "aggregate file changed"),
        ("redirected-output", "unexpected output"),
    ],
)
def test_registration_drift(case, message):
    registry = load(REGISTRY)
    replay = registry["replays"]["transfer/sparse.py"]
    source = registry["sources"]["mimic"]
    if case == "missing-reader":
        del registry["replays"]["transfer/sparse.py"]
    elif case == "unmapped-input":
        replay["inputs"] = []
    elif case == "digest":
        source["sha256"] = "0" * 64
    elif case == "wrong-units":
        replay["unit"] = " "
    elif case == "wrong-count":
        replay["counts"]["all.people"] = replay["counts"]["all.targets"]
    elif case == "missing-terms":
        source["terms"] = ""
    elif case == "moved-source":
        registry["sources"]["ipf"]["url"] = "https://example.org/unpinned.csv"
    elif case == "diet-url":
        registry["sources"]["diet-2018"]["url"] = "https://example.org/unpinned.zip"
    elif case == "mirror":
        pmdata = registry["sources"]["pmdata"]
        pmdata["url"] = pmdata["url"].replace("huggingface.co", "example.org")
    elif case == "scale-swap":
        a, b = registry["sources"]["renpho"], registry["sources"]["withings"]
        a["sha256"], b["sha256"] = b["sha256"], a["sha256"]
    elif case == "report-drift":
        replay["report_sha256"] = "a" * 64
    elif case == "redirected-output":
        replay["report"] = "transfer/competition.json"
    with pytest.raises(ValueError, match=message):
        validate(registry)


def test_rehashing_report_does_not_mask_input_replacement(monkeypatch):
    # Exchange the source binding while keeping the aggregate counts unchanged.
    registry = load(REGISTRY)
    location = REGISTRY.parents[2] / "transfer/sparse.json"
    modified = load(location)
    modified["sha256"] = "b" * 64
    raw = json.dumps(modified).encode()
    registry["replays"]["transfer/sparse.py"]["report_sha256"] = hashlib.sha256(raw).hexdigest()
    original = Path.read_bytes
    monkeypatch.setattr(Path, "read_bytes", lambda p: raw if p == location else original(p))
    with pytest.raises(ValueError, match="aggregate cites different inputs"):
        validate(registry)


def test_duplicate_source_keys_rejected(tmp_path):
    bad = tmp_path / "duplicate.json"
    bad.write_text('{"source":1,"source":2}', encoding="utf-8")
    with pytest.raises(ValueError, match="Duplicate JSON key"):
        load(bad)


@pytest.mark.parametrize(
    ("filename", "field", "message"),
    [
        ("transfer/consensus/results.json", "parent_aggregate_sha256", "Seed panel references"),
        ("transfer/consensus/results.json", "digest", "Seed panel uses"),
        ("showcase/guided.json", "seeds", "Sampler explorer"),
        ("showcase/strength.json", "seed", "strength: explorer"),
    ],
)
def test_offline_evidence_chain(monkeypatch, filename, field, message):
    target = REGISTRY.parents[2] / filename
    modified = load(target)
    modified[field] = "stale"
    original = Path.read_bytes
    monkeypatch.setattr(Path, "read_bytes", lambda p: json.dumps(modified).encode() if p == target else original(p))
    with pytest.raises(ValueError, match=message):
        validate(load(REGISTRY))


def test_crlf_checkout_keeps_aggregate_digests(monkeypatch):
    original = Path.read_bytes
    monkeypatch.setattr(Path, "read_bytes", lambda path: original(path).replace(b"\r\n", b"\n").replace(b"\n", b"\r\n"))
    assert validate(load(REGISTRY))["replays"] == 15


def test_interval_labels_are_bound_even_if_aggregate_digest_is_rebuilt(monkeypatch):
    registry = load(REGISTRY)
    location = REGISTRY.parents[2] / "transfer/intervals.json"
    record = load(location)
    pins = record["sources"]
    pins["renpho"], pins["withings"] = pins["withings"], pins["renpho"]
    raw = json.dumps(record).encode()
    registry["replays"]["transfer/intervals.py"]["report_sha256"] = hashlib.sha256(raw).hexdigest()
    original = Path.read_bytes
    monkeypatch.setattr(Path, "read_bytes", lambda p: raw if p == location else original(p))
    with pytest.raises(ValueError, match="input labels"):
        validate(registry)


def test_gap_replay_cannot_silently_drop_the_chart():
    registry = load(REGISTRY)
    registry["replays"]["transfer/return_gap.py"]["inputs"].remove("daily-chart")
    with pytest.raises(ValueError, match="source digests differ"):
        validate(registry)

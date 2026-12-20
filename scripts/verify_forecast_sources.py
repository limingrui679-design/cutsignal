"""Verify the offline links from public inputs to scoring units and aggregate outputs."""

from __future__ import annotations

import ast
import hashlib
import json
import re
import sys
from pathlib import Path
from urllib.parse import urlsplit

ROOT = Path(__file__).resolve().parents[1]
REGISTRY = ROOT / "data/registry/forecast_sources.json"
SHA = re.compile("[0-9a-f]{64}")
FITABASE = {
    "scripts/weight_periods.py": "showcase/periods.json",
    "scripts/weight_sensitivity.py": "showcase/weight.json",
}


def require(ok, message):
    if not ok:
        raise ValueError(message)


def unique_fields(pairs):
    result = {}
    for key, value in pairs:
        require(key not in result, f"Duplicate JSON key: {key}")
        result[key] = value
    return result


def load(path):
    return json.loads(path.read_bytes(), object_pairs_hook=unique_fields)


def lookup(data, key):
    for field in key.split("."):
        data = data[int(field)] if isinstance(data, list) else data[field]
    return data


def pins(script):
    # Inspect source constants without importing any replay or contacting its publisher.
    tree = ast.parse(script.read_text(encoding="utf-8"))
    return {
        node.value
        for node in ast.walk(tree)
        if isinstance(node, ast.Constant) and isinstance(node.value, str) and SHA.fullmatch(node.value)
    }


def aggregate_bytes(path):
    # Git may materialise JSON with CRLF on Windows. Preserve all other bytes.
    return path.read_bytes().replace(b"\r\n", b"\n")


def validate(registry, root=ROOT):
    root = root.resolve()
    require(registry["schema_version"] == 1, "Unknown registry version")
    sources = registry["sources"]
    replays = registry["replays"]
    expected = {*FITABASE, "validation/replay.py", "transfer/plateau/study.py"}
    expected.update({"transfer/strength/study.py", "transfer/consensus/guided.py"})
    expected.update(
        p.relative_to(root).as_posix()
        for p in (root / "transfer").glob("*.py")
        if 'if __name__ == "__main__"' in p.read_text(encoding="utf-8")
    )
    require(set(replays) == expected, "Registration differs from public forecast entry points")
    require({i for r in replays.values() for i in r["inputs"]} == set(sources), "Missing or unused source")
    require(len({s["sha256"] for s in sources.values()}) == len(sources), "Duplicate input digest")
    workflow = (root / ".github/workflows/ci.yml").read_text(encoding="utf-8")
    for key, source in sources.items():
        for field in ("credit", "terms", "digest_scope"):
            require(source[field].strip(), f"{key}: missing {field}")
        url = source["url"]
        parsed = urlsplit(url)
        require(
            parsed.scheme == "https" and parsed.hostname and not parsed.username and not parsed.password,
            f"{key}: expected public HTTPS source",
        )
        require(SHA.fullmatch(source["sha256"]), f"{key}: malformed SHA-256")
        if key == "diet-2018":
            study = ast.parse((root / "transfer/plateau/study.py").read_text(encoding="utf-8"))
            urls = [
                ast.literal_eval(node.value)
                for node in study.body
                if isinstance(node, ast.Assign)
                and any(isinstance(t, ast.Name) and t.id == "KAGGLE" for t in node.targets)
            ]
            require(urls == [url], "Diet diary URL differs from reader")
            require("python -B -m transfer.plateau.study --check" in workflow, "Missing trend replay")
        elif key in {"mitter", "wiedenmann"}:
            tree = ast.parse((root / "transfer/strength/study.py").read_text(encoding="utf-8"))
            paired = [
                ast.literal_eval(node.value)
                for node in tree.body
                if isinstance(node, ast.Assign)
                and any(isinstance(t, ast.Name) and t.id == key.upper() for t in node.targets)
            ]
            require(paired == [(url, source["sha256"])], "Strength source differs from reader")
            require("python -B -m transfer.strength.study --check" in workflow, "Missing strength replay")
        elif key not in {"pmdata", "mimic", "pair-summary", "daily-chart"}:
            require(url in workflow, f"{key}: URL differs from CI download")

    for runner, replay in replays.items():
        path = root / runner
        protocol = (root / replay["protocol"]).resolve()
        require(
            protocol.is_relative_to(root) and protocol.suffix == ".md" and protocol.is_file(),
            f"{runner}: missing protocol",
        )
        require(replay["unit"].strip() and replay["comparison"].strip(), f"{runner}: missing design")
        name = FITABASE.get(runner, runner.removesuffix(".py") + ".json")
        if runner in {
            "validation/replay.py",
            "transfer/replay.py",
            "transfer/plateau/study.py",
            "transfer/strength/study.py",
        }:
            name = Path(runner).with_name("results.json").as_posix()
        require(replay["report"] == name, f"{runner}: unexpected output")
        output = root / name
        require(
            hashlib.sha256(aggregate_bytes(output)).hexdigest() == replay["report_sha256"],
            f"{runner}: aggregate file changed",
        )
        result = load(output)
        declared = {sources[key]["sha256"] for key in replay["inputs"]}
        require(len(declared) == len(replay["inputs"]), f"{runner}: duplicate input")
        actual = pins(path)
        if runner == "transfer/visit_offsets.py":
            require(
                'python -B -m transfer.visit_offsets "$RUNNER_TEMP/visits.xml" --check' in workflow,
                "Missing visit replay",
            )
            require(result["source_sha256"] == sources["fit-blue"]["sha256"], "Unexpected manuscript")
        if runner in {"transfer/intervals.py", "transfer/return_gap.py"}:
            for shared in ("validation/replay.py", "transfer/replay.py", "transfer/natural.py", "transfer/pmdata.py"):
                actual.update(pins(root / shared))
            require('python -B -m transfer.intervals "$RUNNER_TEMP" --check' in workflow, "Missing interval replay")
        if runner == "transfer/return_gap.py":
            chart = sources["daily-chart"]["sha256"]
            require(chart in pins(root / "transfer/paired_scales.py"), "Gap chart source")
            actual.add(chart)
            expected_digests = {**load(root / "transfer/intervals.json")["sources"], "chart": chart}
            require(result["digests"] == expected_digests, "Gap input labels or digests changed")
            require('python -B -m transfer.return_gap "$RUNNER_TEMP" --check' in workflow, "Missing gap replay")
        if runner == "transfer/consensus/guided.py":
            actual.update(pins(root / "transfer/plateau/study.py"))
            require("python -B -m transfer.consensus.guided --check" in workflow, "Missing guided replay")
        if runner in {"transfer/plateau/study.py", "transfer/consensus/guided.py"}:
            actual.update(pins(root / "transfer/pmdata.py"))
        if runner in {"transfer/replay.py", "transfer/plateau/study.py", "transfer/consensus/guided.py"}:
            # All three analyses reuse the original S1 file.
            actual.update(pins(root / "validation/replay.py"))
        require(actual == declared, f"{runner}: source digests differ from reader")
        if runner not in FITABASE:
            observed = set(re.findall(r'"([0-9a-f]{64})"', json.dumps(result)))
            require(declared == observed, f"{runner}: aggregate cites different inputs")
        require(replay["counts"], f"{runner}: no sample sizes")
        for field, n in replay["counts"].items():
            require(
                type(n) is int and n > 0 and lookup(result, field) == n, f"{runner}: sample count differs for {field}"
            )

    paired = load(root / "transfer/paired_scales.json")
    require(
        paired["sources"] == {sources[k]["url"]: sources[k]["sha256"] for k in ("pair-summary", "daily-chart")},
        "Chart URLs and metric digests disagree",
    )
    require(sources["mimic"]["url"] == load(root / "transfer/sparse.json")["source"], "MIMIC input differs")
    mirror = load(root / "transfer/pmdata.json")["mirror_revision"]
    expected_mirror = f"https://huggingface.co/datasets/aai530-group6/pmdata/tree/{mirror}"
    require(sources["pmdata"]["url"] == expected_mirror, "PMData revision differs")
    natural = load(root / "transfer/natural.json")["sha256"]
    require(
        natural == {label: sources[label.lower()]["sha256"] for label in ("RENPHO", "Withings")},
        "Scale source labels disagree",
    )
    require(
        load(root / "transfer/intervals.json")["sources"]
        == {
            field: sources[key]["sha256"]
            for field, key in (
                ("s1", "krone"),
                ("lucent", "diary"),
                ("pmdata", "pmdata"),
                ("renpho", "renpho"),
                ("withings", "withings"),
            )
        },
        "Intervals: input labels or digests changed",
    )
    parent = replays["transfer/plateau/study.py"]["report_sha256"]
    consensus = load(root / "transfer/consensus/results.json")
    require(consensus["parent_aggregate_sha256"] == parent, "Seed panel references a different trend report")
    require(consensus["digest"] == sources["diet-2018"]["sha256"], "Seed panel uses a different diary")
    guided = root / "transfer/consensus/guided.json"
    require(aggregate_bytes(guided) == aggregate_bytes(root / "showcase/guided.json"), "Sampler explorer copy changed")
    for stem, copy in (("validation", "stress"), ("transfer", "transfer"), ("transfer/strength", "strength")):
        require(
            aggregate_bytes(root / stem / "results.json") == aggregate_bytes(root / f"showcase/{copy}.json"),
            f"{stem}: explorer copy changed",
        )
    return {"inputs": len(sources), "replays": len(replays), "offline": True}


if __name__ == "__main__":
    try:
        print(json.dumps(validate(load(REGISTRY))))
    except (ValueError, KeyError, TypeError, IndexError, OSError) as exc:
        sys.exit(f"Forecast evidence mismatch: {exc}")

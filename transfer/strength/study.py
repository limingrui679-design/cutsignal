"""Test frozen CutSignal strength estimates against later, directly measured maxima."""

import argparse
import hashlib
import io
import json
import zipfile
from collections import defaultdict
from datetime import date, timedelta
from pathlib import Path
from statistics import median
from string import digits

import numpy as np
from defusedxml import ElementTree

from cutsignal.analysis.strength import StrengthAnalysisConfig, analyze_strength, estimate_e1rm
from cutsignal.models import SourceRef, StrengthSet
from transfer.pmdata import download

WIEDENMANN = (
    "https://zenodo.org/api/records/18506148/files/data_RIR-older-adults.xlsx/content",
    "ad993aba885b86aea671746b748a43d0e4586de8f03c53d3494b6e39868391d9",
)
MITTER = (
    "https://journals.plos.org/plosone/article/file?type=supplementary&id=10.1371/journal.pone.0268074.s002",
    "53bcc3e2a0401db8d5f4363ac96031dcf4f558397408ed0a0f8fc5dd0b169596",
)
OUT = Path(__file__).with_name("results.json")
EXERCISES = ("bench press", "leg press")
REFERENCE_ORDER = (1, 3, 4, 5, 6, 7)
CFG = StrengthAnalysisConfig()
SEED = 20261219
REPEATS = 10_000
PREFIX = (1, 2, 3, 4)
ANCHOR = date(2000, 1, 3)  # A relative visit index, never a calendar observation.


def require(ok, message):
    if not ok:
        raise ValueError(message)


def rows(payload, expected, sheet, columns, headers):
    require(hashlib.sha256(payload).hexdigest() == expected, "source checksum mismatch")
    with zipfile.ZipFile(io.BytesIO(payload)) as book:
        words = ["".join(t.itertext()) for t in ElementTree.fromstring(book.read("xl/sharedStrings.xml"))]
        xml = ElementTree.fromstring(book.read(f"xl/worksheets/sheet{sheet}.xml"))
    output = []
    for row in xml.findall(".//{*}row"):
        vals = {}
        for c in row:
            col = c.attrib["r"].rstrip(digits)
            if col not in columns:
                continue
            require(c.find("{*}f") is None and col not in vals, "unexpected source cell")
            v = c.findtext("{*}v")
            vals[col] = words[int(v)] if v is not None and c.attrib.get("t") == "s" else v
        output.append(tuple(vals.get(k) for k in columns))
    require(output[0] == tuple(headers), "field mismatch")
    return output[1:]


def record(visit, exercise, kg, reps, rpe=None):
    return StrengthSet(
        date=ANCHOR + timedelta(weeks=visit - 1),
        exercise=exercise,
        weight_kg=kg,
        reps=reps,
        set_type="failure" if rpe is None else "working",
        rpe=rpe,
        source=SourceRef(provider="lab", record_type="exercise_set"),
    )


def comparison(records, main):
    """One row per person, one error per method. Reuse person draws across methods."""
    require(bool(records), "no paired records")
    names = tuple(records[0])
    require(all(tuple(r) == names for r in records), "mismatched paired support")
    errors = np.array([[r[k] for k in names] for r in records], dtype=float)
    require(np.isfinite(errors).all(), "invalid errors")
    index = np.random.default_rng(SEED).integers(len(records), size=(REPEATS, len(records)))
    results = {}
    for k, error in zip(names, errors.T, strict=True):
        absolute = abs(error)
        result = {"bias": float(error.mean()), "mae": float(absolute.mean())}
        if k != main:
            delta = absolute - abs(errors[:, names.index(main)])
            result.update(
                mae_minus_primary=float(delta.mean()),
                paired_95=np.quantile(delta[index].mean(axis=1), [0.025, 0.975]).tolist(),
                primary_better_tied_worse=[
                    int((delta > 1e-9).sum()),
                    int((abs(delta) <= 1e-9).sum()),
                    int((delta < -1e-9).sum()),
                ],
            )
        results[k] = result
    return {"people": len(records), "primary": main, "methods": results}


def signed_errors(predictions, target):
    return {k: v - target for k, v in predictions.items()}


def load_trajectories(payload):
    observed = rows(
        payload,
        WIEDENMANN[1],
        1,
        "ABCDEFGH",
        ("ID", "Session", "Exercise", "Set", "Load [kg]", "Reps_4RIR", "Reps_2RIR", "Reps_tf"),
    )
    tests = rows(payload, WIEDENMANN[1], 2, "ABCD", ("ID", "Session", "Bench_Press_1RM", "Leg_Press_1RM"))
    sessions = defaultdict(dict)
    maxima = defaultdict(dict)
    for person, visit, bench, leg in dict.fromkeys(tests):
        visit = int(visit)
        require(visit not in maxima[person] and visit in REFERENCE_ORDER, "invalid 1RM key")
        maxima[person][visit] = (float(bench), float(leg))
    for person, visit, ex, pos, kg, four, two, end in observed:
        key = int(visit), ex, int(pos)
        require(ex in EXERCISES and 1 <= key[0] <= 6 and 1 <= key[2] <= 3, "set key mismatch")
        require(person in maxima and float(kg) > 0, "load or participant mismatch")
        if end is None:
            require(two is None and four is None and int(visit) > 4, "missing prefix reps")
            continue
        data = float(kg), int(four), int(two), int(end)
        require(1 <= data[1] <= data[2] <= data[3], "out-of-order repetition cues")
        require(key not in sessions[person] or sessions[person][key] == data, "conflicting duplicate")
        sessions[person][key] = data
    people = [p for p in maxima if tuple(sorted(maxima[p])) == REFERENCE_ORDER]
    n = sum(len(s) for s in sessions.values())
    require((len(maxima), len(people), len(observed), n) == (30, 26, 966, 959), "source flow changed")
    population = []
    for person in people:
        # This selection uses only prespecified input visits. No requirement on later working sets.
        work = {(v, e, j): sessions[person][v, e, j] for v in PREFIX for e in EXERCISES for j in (1, 2, 3)}
        refs = [[maxima[person][v][j] for v in REFERENCE_ORDER] for j in range(2)]
        population.append((work, refs))
    return population, {
        "reference_participants": len(maxima),
        "exact_duplicate_test_rows": len(tests) - len(set(tests)),
        "completed": len(people),
        "source_set_rows": len(observed),
        "missing_end": sum(r[-1] is None for r in observed),
        "exact_duplicates": sum(r[-1] is not None for r in observed) - n,
        "training_rows": sum(len(t) for t, _ in population),
    }


def prefix_model(work, cue=0, adjust=True):
    """The model never receives the direct maxima or any late-session rows."""
    batch = []
    for (visit, exercise, _), (kg, four, two, end) in work.items():
        if visit not in PREFIX:
            continue
        count = {4: four, 2: two, 0: end}[cue]
        batch.append(record(visit, exercise, kg, count, 10 - cue if cue and adjust else None))
    return analyze_strength(batch)


def slopes(model, exercise):
    line = next((v for v in model.exercises if v.exercise == exercise), None)
    if line is None or "insufficient_sessions_for_trend" in line.quality_flags:
        return None
    require(line.sessions == CFG.min_sessions_per_exercise == len(PREFIX), "unexpected model gate")
    return line.hierarchical_slope_pct_per_week, line.raw_slope_pct_per_week


def future_change(ref):
    """Last two direct tests only. Report change in percentage points of the first test."""
    return (ref[-1] - ref[-2]) * 100 / ref[0]


def trend_errors(pred, ref):
    shrunk, raw = pred
    # Last two visits are invisible to all comparators. One index step is one lab session.
    prior = ref[:4]
    direct_ols = sum((j - 1.5) * value for j, value in enumerate(prior)) / 5
    return signed_errors(
        {"hierarchical": shrunk, "raw": raw, "unchanged": 0, "past_direct_ols": direct_ols * 100 / prior[0]},
        future_change(ref),
    )


def trajectories(payload):
    people, counts = load_trajectories(payload)
    forecast = {ex: [] for ex in EXERCISES}
    all_targets = {ex: [] for ex in EXERCISES}
    excluded = defaultdict(int)
    cues = {ex: {2: [], 4: []} for ex in EXERCISES}
    for work, refs in people:
        default = prefix_model(work)
        adjusted = {r: prefix_model(work, r) for r in (2, 4)}
        naive = {r: prefix_model(work, r, False) for r in (2, 4)}
        for ex, ref in zip(EXERCISES, refs, strict=True):
            excluded[ex] += sum(e == ex and data[-1] > CFG.max_reps_for_e1rm for (_, e, _), data in work.items())
            all_targets[ex].append(future_change(ref))
            pred = slopes(default, ex)
            if pred is not None:
                forecast[ex].append(trend_errors(pred, ref))
            for r in (2, 4):
                first = slopes(adjusted[r], ex)
                plain = slopes(naive[r], ex)
                require((first is None) == (plain is None), "inconsistent early cue gate")
                if first is not None:
                    tail = signed_errors(
                        {"rir_adjusted": first[0], "same_calls_no_rpe": plain[0], "unchanged": 0}, future_change(ref)
                    )
                    cues[ex][r].append((tail, pred))
    out = {}
    for ex in EXERCISES:
        target = all_targets[ex]
        out[ex] = {
            "dropped_sets_above_15": excluded[ex],
            "insufficient_sessions": len(people) - len(forecast[ex]),
            "observed_final_decrease_equal_increase": [
                sum(x < 0 for x in target),
                sum(x == 0 for x in target),
                sum(x > 0 for x in target),
            ],
            "unchanged_mae_all": sum(map(abs, target)) / len(target),
            "failure": comparison(forecast[ex], "hierarchical"),
            "cue_sensitivity": {},
        }
        for r, bucket in cues[ex].items():
            common = [{**v, "failure": p[0] + v["unchanged"]} for v, p in bucket if p is not None]
            out[ex]["cue_sensitivity"][str(r)] = {
                "all_call_eligible": comparison([v for v, _ in bucket], "rir_adjusted"),
                "matched_to_failure": comparison(common, "rir_adjusted"),
            }
    return {"flow": counts, "change_pp_of_initial_per_visit": out}


def first_visit_forecasts(batch):
    """Visit 2 sets alone, with the same observed-reps gate for every formula."""
    base = analyze_strength(batch)
    require(len(base.session_metrics) == 1, "expected one exposure")
    pairs = [(r.weight_kg, r.reps) for r in batch if r.reps <= CFG.max_reps_for_e1rm]
    return {
        "cutsignal": base.session_metrics[0].e1rm_kg,
        "epley": max(kg * (1 + rep / 30) for kg, rep in pairs),
        "brzycki": max(kg * 36 / (37 - rep) for kg, rep in pairs),
        "lombardi": max(kg * rep**0.10 for kg, rep in pairs),
        "median_instead_of_best": median(estimate_e1rm(kg, rep)[0] for kg, rep in pairs),
    }


def bench_retest(payload):
    hdr = ["subject_ID"]
    for t in (1, 3):
        hdr += [f"t{t}_1RM_true"] + [f"t{t + 1}_{field}_{r}" for field in ("load", "reps") for r in (90, 80, 70)]
    raw = rows(payload, MITTER[1], 1, "AHIJKLMNPQRSTUV", hdr)
    require(len(raw) == len({r[0] for r in raw}) == 24, "participant mismatch")
    estimates = []
    changes = []
    refused = dropped = 0
    for row in raw:
        initial = float(row[1])
        early = [record(1, "bench press", float(row[j]), int(row[j + 3])) for j in (2, 3, 4)]
        predicted = first_visit_forecasts(early)
        predicted["previous_direct"] = initial
        target = float(row[8])
        estimates.append(signed_errors(predicted, target))
        # Retrospective agreement only. Visit 4 loads depend directly on the visit 3 outcome.
        late = [record(2, "bench press", float(row[j]), int(row[j + 3])) for j in (9, 10, 11)]
        summary = analyze_strength(early + late)
        require(len(summary.session_metrics) == 2, "expected two exposure sessions")
        dropped += summary.excluded_sets
        refused += int(summary.decision.action == "collect_more_data" and slopes(summary, "bench press") is None)
        change = (target / initial - 1) * 100
        changes.append(signed_errors({"cutsignal": summary.exercises[0].e1rm_change_pct, "unchanged": 0}, change))
    return {
        "visit_3_maximum_kg": comparison(estimates, "cutsignal"),
        "same_protocol_change_pp_descriptive_only": comparison(changes, "cutsignal"),
        "declined_to_infer_trend": refused,
        "dropped_sets_above_15": dropped,
    }


def rounding(value):
    if isinstance(value, dict):
        return {k: rounding(v) for k, v in value.items()}
    if isinstance(value, list):
        return [rounding(v) for v in value]
    return round(value, 5) if isinstance(value, float) else value


def obtain(pinned, path):
    if path is not None:
        require(path.stat().st_size < 2000000, "unexpected workbook size")
        return path.read_bytes()
    try:
        return download(pinned[0])
    except RuntimeError as exc:
        raise RuntimeError("Cannot load workbook. Use the corresponding local file option.") from exc


def compute(which="both", zenodo=None, plos=None):
    result = {"seed": SEED, "paired_draws": REPEATS}
    if which in ("both", "wiedenmann"):
        result["wiedenmann"] = trajectories(obtain(WIEDENMANN, zenodo))
        result["wiedenmann"]["sha256"] = WIEDENMANN[1]
    if which in ("both", "mitter"):
        result["mitter"] = bench_retest(obtain(MITTER, plos))
        result["mitter"]["sha256"] = MITTER[1]
    return rounding(result)


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    mode = parser.add_mutually_exclusive_group(required=True)
    mode.add_argument("--write", action="store_true")
    mode.add_argument("--check", action="store_true")
    parser.add_argument("--only", choices=("wiedenmann", "mitter", "both"), default="both")
    parser.add_argument("--zenodo", type=Path, help="local, unmodified Zenodo workbook")
    parser.add_argument("--plos", type=Path, help="local, unmodified PLOS workbook")
    args = parser.parse_args()
    if args.write and args.only != "both":
        parser.error("write requires a full replay")
    result = compute(args.only, args.zenodo, args.plos)
    if args.write:
        OUT.write_text(json.dumps(result, sort_keys=True, indent=2, allow_nan=False) + "\n", encoding="utf-8")
    else:
        frozen = json.loads(OUT.read_text(encoding="utf-8"))
        if args.only != "both":
            frozen = {k: frozen[k] for k in ("seed", "paired_draws", args.only)}
        if frozen != result:
            raise SystemExit("strength results differ")
    print("Verified controlled strength replay:", args.only)


if __name__ == "__main__":
    main()

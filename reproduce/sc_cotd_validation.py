import argparse
import csv
import json
import math
from dataclasses import dataclass
from itertools import permutations
from pathlib import Path
from typing import Dict, List, Sequence, Tuple


Point = Tuple[float, float]


@dataclass
class KMeansResult:
    assignments: List[int]
    centroids: List[Point]


@dataclass
class ValidationResult:
    is_valid: bool
    sg_indices: List[int]
    st_indices: List[int]
    rg: float
    rt: float


def read_sout_csv(csv_path: Path) -> Tuple[List[str], List[Point], List[Point]]:
    names: List[str] = []
    cc_co: List[Point] = []
    sc_so: List[Point] = []

    with csv_path.open("r", newline="", encoding="utf-8") as f:
        reader = csv.DictReader(f)
        required = {"CC", "CO", "SC", "SO"}
        missing = required - set(reader.fieldnames or [])
        if missing:
            raise ValueError(f"Missing columns in {csv_path.name}: {sorted(missing)}")

        for row in reader:
            name = (row.get("") or "").strip()
            if not name:
                continue
            names.append(name)
            cc = float(row["CC"])
            co = float(row["CO"])
            sc = float(row["SC"])
            so = float(row["SO"])
            cc_co.append((cc, co))
            sc_so.append((sc, so))

    return names, cc_co, sc_so


def euclidean(a: Point, b: Point) -> float:
    return math.sqrt((a[0] - b[0]) ** 2 + (a[1] - b[1]) ** 2)


def run_kmeans(data: Sequence[Point], init_centroids: Sequence[Point], max_iter: int = 200) -> KMeansResult:
    k = len(init_centroids)
    centroids = [tuple(c) for c in init_centroids]
    assignments = [-1] * len(data)

    for _ in range(max_iter):
        changed = False

        for i, p in enumerate(data):
            best_idx = min(range(k), key=lambda c: euclidean(p, centroids[c]))
            if assignments[i] != best_idx:
                assignments[i] = best_idx
                changed = True

        new_centroids: List[Point] = []
        for c in range(k):
            members = [data[i] for i, a in enumerate(assignments) if a == c]
            if not members:
                new_centroids.append(centroids[c])
                continue
            x = sum(m[0] for m in members) / len(members)
            y = sum(m[1] for m in members) / len(members)
            new_centroids.append((x, y))

        shift = sum(euclidean(centroids[i], new_centroids[i]) for i in range(k))
        centroids = new_centroids

        if not changed or shift < 1e-9:
            break

    return KMeansResult(assignments=assignments, centroids=centroids)


def assign_symbolic_labels(centroids: Sequence[Point], prototypes: Dict[str, Point]) -> Dict[str, int]:
    labels = list(prototypes.keys())
    centroid_ids = list(range(len(centroids)))

    best_perm = None
    best_cost = float("inf")

    for perm in permutations(centroid_ids, len(labels)):
        cost = 0.0
        for lbl, cid in zip(labels, perm):
            cost += euclidean(centroids[cid], prototypes[lbl])
        if cost < best_cost:
            best_cost = cost
            best_perm = perm

    assert best_perm is not None
    return {lbl: cid for lbl, cid in zip(labels, best_perm)}


def filter_clustering(
    points: Sequence[Point],
    assignments: Sequence[int],
    centroids: Sequence[Point],
    label_to_cluster: Dict[str, int],
    alpha: float,
) -> ValidationResult:
    n = len(assignments)
    if n == 0:
        return ValidationResult(False, [], [], float("nan"), float("nan"))

    alpha_n = alpha * n

    cluster_to_indices: Dict[int, List[int]] = {}
    for i, cid in enumerate(assignments):
        cluster_to_indices.setdefault(cid, []).append(i)

    sg = set(cluster_to_indices.get(label_to_cluster["(0,0)"], []))
    st = set()

    if "(I,I)" in label_to_cluster:
        st.update(cluster_to_indices.get(label_to_cluster["(I,I)"], []))
    else:
        for lbl in ("(0,I)", "(I,0)"):
            indices = set(cluster_to_indices.get(label_to_cluster[lbl], []))
            if len(indices) >= alpha_n:
                sg.update(indices)
            else:
                st.update(indices)

    is_valid = len(st) > 0 and len(st) <= alpha_n
    if not is_valid:
        return ValidationResult(False, sorted(sg), sorted(st), float("nan"), float("nan"))

    sg_set = set(sg)
    st_set = set(st)
    dist_g = 0.0
    dist_t = 0.0

    for i, p in enumerate(points):
        cid = assignments[i]
        d = euclidean(p, centroids[cid])
        if i in sg_set:
            dist_g += d
        elif i in st_set:
            dist_t += d

    rg = dist_g / len(sg_set)
    rt = dist_t / len(st_set)
    return ValidationResult(True, sorted(sg), sorted(st), rg, rt)


def build_cluster_signal_names(names: Sequence[str], indices: Sequence[int]) -> List[str]:
    return [names[i] for i in indices]


def run_sc_cotd_validation(names: List[str], cc_co: List[Point], sc_so: List[Point], alpha: float) -> Dict[str, object]:
    max_cc = max(p[0] for p in cc_co)
    max_co = max(p[1] for p in cc_co)
    max_sc = max(p[0] for p in sc_so)
    max_so = max(p[1] for p in sc_so)

    models = {
        "Gamma_C2": {
            "points": cc_co,
            "init": [(0.0, 0.0), (max_cc, max_co)],
            "prototypes": {"(0,0)": (0.0, 0.0), "(I,I)": (max_cc, max_co)},
        },
        "Gamma_C3": {
            "points": cc_co,
            "init": [(0.0, 0.0), (0.0, max_co), (max_cc, 0.0)],
            "prototypes": {"(0,0)": (0.0, 0.0), "(0,I)": (0.0, max_co), "(I,0)": (max_cc, 0.0)},
        },
        "Gamma_S2": {
            "points": sc_so,
            "init": [(0.0, 0.0), (max_sc, max_so)],
            "prototypes": {"(0,0)": (0.0, 0.0), "(I,I)": (max_sc, max_so)},
        },
        "Gamma_S3": {
            "points": sc_so,
            "init": [(0.0, 0.0), (0.0, max_so), (max_sc, 0.0)],
            "prototypes": {"(0,0)": (0.0, 0.0), "(0,I)": (0.0, max_so), "(I,0)": (max_sc, 0.0)},
        },
    }

    output: Dict[str, object] = {
        "alpha": alpha,
        "n_signals": len(names),
        "max_values": {"CC": max_cc, "CO": max_co, "SC": max_sc, "SO": max_so},
        "models": {},
    }

    for model_name, spec in models.items():
        points = spec["points"]
        kmeans = run_kmeans(points, spec["init"])
        symbolic = assign_symbolic_labels(kmeans.centroids, spec["prototypes"])
        validation = filter_clustering(points, kmeans.assignments, kmeans.centroids, symbolic, alpha)

        clusters_by_symbol = {}
        for symbol, cid in symbolic.items():
            idxs = [i for i, a in enumerate(kmeans.assignments) if a == cid]
            clusters_by_symbol[symbol] = {
                "cluster_id": cid,
                "size": len(idxs),
                "signals": build_cluster_signal_names(names, idxs),
            }

        output["models"][model_name] = {
            "centroids": [list(c) for c in kmeans.centroids],
            "symbol_to_cluster": symbolic,
            "clusters": clusters_by_symbol,
            "validation": {
                "is_valid": validation.is_valid,
                "SG_size": len(validation.sg_indices),
                "ST_size": len(validation.st_indices),
                "RG": validation.rg,
                "RT": validation.rt,
                "SG_signals": build_cluster_signal_names(names, validation.sg_indices),
                "ST_signals": build_cluster_signal_names(names, validation.st_indices),
            },
        }

    return output


def write_model_summary_csv(result: Dict[str, object], out_csv: Path) -> None:
    models = result["models"]
    with out_csv.open("w", newline="", encoding="utf-8") as f:
        writer = csv.writer(f)
        writer.writerow(["model", "is_valid", "SG_size", "ST_size", "RG", "RT"])
        for model_name, model_data in models.items():
            v = model_data["validation"]
            writer.writerow([model_name, v["is_valid"], v["SG_size"], v["ST_size"], v["RG"], v["RT"]])


def parse_args() -> argparse.Namespace:
    parser = argparse.ArgumentParser(
        description="SC-COTD implementation up to validation/filtering (Algorithm 1)."
    )
    parser.add_argument("--input", default="sout.csv", help="Input CSV with columns: '', CC, CO, SC, SO")
    parser.add_argument("--alpha", type=float, default=0.075, help="Validity threshold alpha (default: 0.075)")
    parser.add_argument("--json", default="sc_cotd_validation.json", help="Output JSON report path")
    parser.add_argument("--summary", default="sc_cotd_validation_summary.csv", help="Output summary CSV path")
    return parser.parse_args()


def main() -> None:
    args = parse_args()
    in_path = Path(args.input)
    names, cc_co, sc_so = read_sout_csv(in_path)

    result = run_sc_cotd_validation(names, cc_co, sc_so, args.alpha)

    out_json = Path(args.json)
    out_json.write_text(json.dumps(result, indent=2), encoding="utf-8")

    out_summary = Path(args.summary)
    write_model_summary_csv(result, out_summary)

    print(f"Signals: {result['n_signals']}")
    print(f"alpha: {result['alpha']}")
    print(f"Wrote: {out_json}")
    print(f"Wrote: {out_summary}")

    for model_name, model_data in result["models"].items():
        v = model_data["validation"]
        print(
            f"{model_name}: valid={v['is_valid']} SG={v['SG_size']} ST={v['ST_size']} "
            f"RG={v['RG']:.6f} RT={v['RT']:.6f}" if v["is_valid"]
            else f"{model_name}: valid={v['is_valid']} SG={v['SG_size']} ST={v['ST_size']}"
        )


if __name__ == "__main__":
    main()

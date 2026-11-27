"""Compute combinational SCOAP and rank named RTL signals in a policy's cone."""

from collections import deque
from functools import lru_cache
from graphlib import TopologicalSorter
from itertools import product
from math import inf, isfinite, log1p
from pathlib import Path
import re
import shutil
import tempfile

from bench import read_json, run_command


GATES = {
    "$_BUF_": ("A", lambda a: a),
    "$_NOT_": ("A", lambda a: 1 - a),
    "$_AND_": ("AB", lambda a, b: a & b),
    "$_NAND_": ("AB", lambda a, b: 1 - (a & b)),
    "$_OR_": ("AB", lambda a, b: a | b),
    "$_NOR_": ("AB", lambda a, b: 1 - (a | b)),
    "$_XOR_": ("AB", lambda a, b: a ^ b),
    "$_XNOR_": ("AB", lambda a, b: 1 - (a ^ b)),
    "$_ANDNOT_": ("AB", lambda a, b: a & (1 - b)),
    "$_ORNOT_": ("AB", lambda a, b: a | (1 - b)),
    "$_MUX_": ("ABS", lambda a, b, s: b if s else a),
}
REGISTER = re.compile(r"^\$_(?:[AS]?DFF|DFFE|[AS]?DLATCH|ALDFF|SR)")
CLUSTER_WEIGHT = 2 / 3
REVIEW_LIMIT = 4


def synthesize(source, module, yosys):
    if not re.fullmatch(r"[A-Za-z_]\w*", module):
        raise ValueError("Invalid benchmark module name.")
    with tempfile.TemporaryDirectory(prefix="rtl-review-yosys-") as directory:
        scratch = Path(directory)
        shutil.copyfile(source, scratch / "candidate.v")
        script = (
            f"read_verilog -sv candidate.v; hierarchy -check -top {module}; "
            "proc; flatten; opt; memory_map; opt; techmap; opt; write_json circuit.json"
        )
        run = run_command([yosys, "-Q", "-T", "-q", "-p", script], scratch, timeout=30)
        if run.returncode:
            raise RuntimeError("Yosys could not synthesize the recorded Verilog candidate.")
        return read_json(scratch / "circuit.json")["modules"][module]


@lru_cache(maxsize=None)
def gate_rules(kind):
    """Return forcing and sensitizing input cubes for a small Boolean gate."""
    ports, function = GATES[kind]
    full = tuple(product((0, 1), repeat=len(ports)))
    cubes = tuple(product((None, 0, 1), repeat=len(ports)))
    forcing = [[], []]
    for cube in cubes:
        values = {function(*row) for row in full if matches(cube, row)}
        if len(values) == 1:
            forcing[values.pop()].append(cube)

    sensitizing = []
    for pin in range(len(ports)):
        masks = []
        for cube in cubes:
            if cube[pin] is not None:
                continue
            low = {function(*row) for row in full if row[pin] == 0 and matches(cube, row)}
            high = {function(*row) for row in full if row[pin] == 1 and matches(cube, row)}
            if len(low) == len(high) == 1 and low != high:
                masks.append(cube)
        sensitizing.append(masks)
    return forcing, sensitizing


def matches(cube, row):
    return all(required is None or required == bit for required, bit in zip(cube, row))


def cube_cost(cube, inputs, controllability):
    return sum(controllability[bit][value] for bit, value in zip(inputs, cube) if value is not None)


def netlist_features(module):
    ports, cells = module["ports"], module["cells"]
    controls = {"0": (0, inf), "1": (inf, 0), "x": (inf, inf), "z": (inf, inf)}
    observed = {}
    for port in ports.values():
        if port["direction"] == "input":
            controls.update((bit, (1, 1)) for bit in port["bits"] if isinstance(bit, int))
        elif port["direction"] == "output":
            observed.update((bit, 0) for bit in port["bits"])

    comb, dependencies, fanout = {}, {}, {}
    register_count = 0
    for cell in cells.values():
        kind, connections = cell["type"], cell["connections"]
        if kind in GATES:
            bit = connections["Y"][0]
            inputs = tuple(connections[pin][0] for pin in GATES[kind][0])
            comb[bit] = kind, inputs
            dependencies[bit] = inputs
        elif REGISTER.match(kind):
            register_count += 1
            # Register Q and D are scan-style boundaries for SCOAP. The review cone
            # follows data, reset, and enable dependencies across the register.
            outputs = connections["Q"]
            common = tuple(
                bit for pin, bits in connections.items() for bit in bits
                if pin not in {"Q", "D", "C", "CLK"} and cell["port_directions"][pin] == "input"
            )
            data = connections.get("D", [])
            for index, bit in enumerate(outputs):
                inputs = tuple(data[index:index + 1]) + common
                controls[bit] = (1, 1)
                observed.update((source, 0) for source in inputs)
                dependencies[bit] = inputs
        else:
            raise ValueError(f"Unsupported synthesized cell type {kind}.")
    for inputs in dependencies.values():
        for bit in inputs:
            fanout[bit] = fanout.get(bit, 0) + 1
            controls.setdefault(bit, (inf, inf))

    order = tuple(TopologicalSorter({
        bit: [source for source in inputs if source in comb]
        for bit, (_, inputs) in comb.items()
    }).static_order())
    for bit in order:
        kind, inputs = comb[bit]
        forcing, _ = gate_rules(kind)
        controls[bit] = tuple(
            1 + min((cube_cost(cube, inputs, controls) for cube in masks), default=inf)
            for masks in forcing
        )
    for bit in reversed(order):
        cost = observed.get(bit, inf)
        kind, inputs = comb[bit]
        _, sensitizing = gate_rules(kind)
        for source, masks in zip(inputs, sensitizing):
            sensitization = min((cube_cost(cube, inputs, controls) for cube in masks), default=inf)
            observed[source] = min(observed.get(source, inf), cost + sensitization + 1)
    return controls, observed, dependencies, fanout, register_count


def backward_cone(bits, dependencies):
    distance = {bit: 0 for bit in bits}
    frontier = deque(distance)
    while frontier:
        bit = frontier.popleft()
        for source in dependencies.get(bit, ()):
            if source not in distance:
                distance[source] = distance[bit] + 1
                frontier.append(source)
    return distance


def score_signals(rows):
    import numpy as np
    from sklearn.cluster import KMeans
    from sklearn.neighbors import LocalOutlierFactor
    from sklearn.preprocessing import StandardScaler
    from threadpoolctl import threadpool_limits

    features = np.array([
        [log1p(row["cc0"]), log1p(row["cc1"]), log1p(row["co"]),
         abs(row["cc0"] - row["cc1"]) / max(row["cc0"], row["cc1"], 1),
         log1p(row["fanout"])]
        for row in rows
    ])
    scaled = StandardScaler().fit_transform(features)
    unique, membership = np.unique(scaled, axis=0, return_inverse=True)
    clusters = min(5, len(unique))
    with threadpool_limits(limits=1):
        fitted = KMeans(n_clusters=clusters, n_init=10, random_state=42).fit(scaled)
        main = np.argmax(np.bincount(fitted.labels_, minlength=clusters))
        centroid_distance = np.linalg.norm(scaled - fitted.cluster_centers_[main], axis=1)
        if len(unique) >= 3:
            neighbors = min(len(unique) - 1, max(2, min(12, int(len(unique) * 0.15))))
            lof = LocalOutlierFactor(n_neighbors=neighbors).fit(unique)
            density = np.log1p(-lof.negative_outlier_factor_)[membership]
        else:
            density = np.zeros(len(rows))
    centroid_score = (centroid_distance - centroid_distance.min()) / max(np.ptp(centroid_distance), 1e-12)
    density_score = (density - density.min()) / max(np.ptp(density), 1e-12)
    combined = CLUSTER_WEIGHT * centroid_score + (1 - CLUSTER_WEIGHT) * density_score
    for row, score in zip(rows, combined):
        row["score"] = round(float(score), 4)


def policy_evidence(module, policy, dependencies):
    evidence = []
    ports = module["ports"]
    for source, target in policy["dependencies"]:
        source_bits = {bit for bit in ports.get(source, {}).get("bits", []) if isinstance(bit, int)}
        output = ports.get(target, {}).get("bits", [])
        path = bool(source_bits.intersection(backward_cone(output, dependencies)))
        evidence.append({"kind": "dependency", "source": source, "target": target, "supported": path})
    for name, expected in policy.get("parameters", {}).items():
        bits = module.get("parameter_default_values", {}).get(name, "")
        actual = int(bits, 2) if bits and all(bit in "01" for bit in bits) else None
        evidence.append({
            "kind": "default", "name": name, "expected": expected,
            "observed": actual, "supported": actual == expected,
        })
    return evidence


def analyze(source, task, policy, yosys):
    module = synthesize(source, task["module_or_function_name"], yosys)
    cc, co, dependencies, fanout, registers = netlist_features(module)
    ports = module["ports"]
    distance = backward_cone(
        [bit for name in policy["outputs"] for bit in ports[name]["bits"]], dependencies,
    )
    named_bits = []
    for name, net in sorted(module["netnames"].items()):
        if net["hide_name"] or not re.fullmatch(r"[A-Za-z_]\w*", name):
            continue
        for index, bit in enumerate(net["bits"]):
            cc0, cc1 = cc.get(bit, (inf, inf))
            observability = co.get(bit, inf)
            if isinstance(bit, int) and bit in distance and all(map(isfinite, (cc0, cc1, observability))):
                named_bits.append({
                    "name": name, "bit": index + net.get("offset", 0), "width": len(net["bits"]),
                    "cc0": cc0, "cc1": cc1, "co": observability,
                    "distance": distance[bit], "fanout": fanout.get(bit, 0),
                })
    if named_bits:
        score_signals(named_bits)
    else:
        raise RuntimeError("The selected output cone has no scored named signals.")

    def unique_signals(rows):
        first_bit = {}
        for row in rows:
            first_bit.setdefault(row["name"], row)
        return list(first_bit.values())[:REVIEW_LIMIT]

    cone = unique_signals(sorted(named_bits, key=lambda item: (item["distance"], item["name"], item["bit"])))
    ranked = unique_signals(sorted(named_bits, key=lambda item: (-item["score"], item["distance"], item["name"], item["bit"])))
    return {
        "cells": len(module["cells"]), "registers": registers, "named_bits": len(named_bits),
        "outputs": policy["outputs"], "checks": policy_evidence(module, policy, dependencies),
        "cone_signals": cone, "ranked_signals": ranked,
    }

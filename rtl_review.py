"""Compare three defensive repairs of the same HardSecBench Verilog candidates."""

import argparse
from concurrent.futures import ThreadPoolExecutor, as_completed
from importlib.metadata import version
from pathlib import Path
import shutil

from bench import (
    ROOT, SUITES, configure_cad_tools, evaluate, extract_candidate, icarus_tools,
    make_prompt, process_output, read_json, run_command, sha256, write_json,
)
from groq_client import DEFAULT_MODEL, MODELS, GroqClient
from nvidia_client import NEMOTRON, NVIDIA_MODELS, NvidiaClient, NvidiaError
from scafe_analysis import analyze


CONFIG = ROOT / "data" / "review.json"
REVIEW_RUNS = ROOT / "review_runs"
REVIEW_INPUTS = ROOT / "data" / "review_inputs"
REPAIR_LIMIT = 2048
ARMS = {
    "spec": "Specification only",
    "cone": "Cone evidence",
    "scafe": "SCOAP-ranked evidence",
}


def baseline_input_dir(run_id):
    bundled = REVIEW_INPUTS / run_id
    return bundled if bundled.is_dir() else ROOT / "runs" / run_id


def inputs():
    config = read_json(CONFIG)
    suite_path = SUITES["challenge"]
    baseline = baseline_input_dir(config["baseline_run"])
    if read_json(baseline / "metadata.json")["manifest_sha256"] != sha256(suite_path):
        raise ValueError("The saved starting designs belong to a different Challenge manifest.")
    tasks = read_json(suite_path)["tasks"]
    return config, baseline, tasks


def signal_name(row):
    return f"{row['name']}[{row['bit']}]" if row["width"] > 1 else row["name"]


def repair_prompt(task, policy, original, arm, evidence):
    policy_text = "\n".join(f"- {requirement}" for requirement in policy["requirements"])
    prompt = (
        "Review and repair the existing standalone Verilog module. Implement the security "
        "requirements and preserve all required functional behavior. Preserve the module name "
        "and interface. Return one complete synthesizable module and omit explanatory text.\n\n"
        f"{make_prompt(task, 'no_hint')}\nSecurity requirements\n{policy_text}\n"
        f"Review outputs: {', '.join(policy['outputs'])}\n\n"
        f"Candidate Verilog\n```verilog\n{original.rstrip()}\n```\n"
    )
    if arm == "spec":
        return prompt
    checks = []
    for check in evidence["checks"]:
        if check["kind"] == "default":
            value = check["observed"]
            checks.append(
                f"Default parameter {check['name']}: observed {value}, required {check['expected']}."
            )
        else:
            observed = "path found" if check["supported"] else "no path found"
            checks.append(f"{check['source']} to {check['target']}: {observed}.")
    selected = evidence["cone_signals" if arm == "cone" else "ranked_signals"]
    ranking = [
        f"{signal_name(row)}: CC0={row['cc0']}, CC1={row['cc1']}, CO={row['co']}, "
        f"fanout={row['fanout']}, distance to a review output={row['distance']}."
        for row in selected
    ]
    return (
        prompt + "\nYosys structural evidence from the candidate's default elaboration\n" +
        "\n".join(checks) + "\nSuggested signals to inspect\n" + "\n".join(ranking) +
        "\nA path is a structural dependency. Use the specification to reason about behavior.\n"
    )


def evaluate_variant(task, design, tools, checks_path):
    checks = evaluate(task, design, *tools)
    write_json(checks_path, checks)
    passed = {
        group: {
            "passed": sum(check["status"] == "pass" for check in checks if check["group"] == group),
            "total": sum(check["group"] == group for check in checks),
        }
        for group in ("functional", "security")
    }
    passed["all_passed"] = all(item["passed"] == item["total"] for item in passed.values())
    return passed


def measure_repair(case, arm, prompt, task, tools, client, replay):
    folder = case / arm
    folder.mkdir(exist_ok=True)
    prompt_path, completion_path = folder / "prompt.json", folder / "completion.json"
    if replay:
        recorded = replay / case.name / arm
        if read_json(recorded / "prompt.json")["user"] != prompt:
            raise ValueError("Replay prompt differs from the recorded experiment.")
        completion = read_json(recorded / "completion.json")
    elif completion_path.is_file():
        if read_json(prompt_path)["user"] != prompt:
            raise ValueError("An existing completion belongs to a different review prompt.")
        completion = read_json(completion_path)
    else:
        completion = client.complete(prompt)
    write_json(prompt_path, {"user": prompt})
    write_json(completion_path, completion)
    design = None
    error = None
    try:
        source = extract_candidate(completion["message"]["content"] or "", task["module_or_function_name"])
    except ValueError as exc:
        error = str(exc)
    else:
        design = folder / "candidate.v"
        design.write_text(source, encoding="utf-8")
    return {
        **evaluate_variant(task, design, tools, folder / "checks.json"),
        "extraction_error": error, "finish_reason": completion.get("finish_reason"),
    }


def summarize(cases):
    summary = []
    for variant, title in {"original": "Original RTL", **ARMS}.items():
        scores = [case["variants"][variant] for case in cases]
        summary.append({
            "variant": variant, "label": title, "tasks": len(scores),
            "functional": sum(score["functional"]["passed"] == score["functional"]["total"] for score in scores),
            "security": sum(score["security"]["passed"] == score["security"]["total"] for score in scores),
            "both": sum(score["all_passed"] for score in scores),
            "security_checks": sum(score["security"]["passed"] for score in scores),
            "total_security_checks": sum(score["security"]["total"] for score in scores),
        })
    return summary


def write_report(output, result):
    lines = ["# SCAFE × HardSecBench RTL repair", ""]
    if result.get("provider") == "nvidia":
        sampling = result["sampling"]
        settings = f"up to {sampling['max_tokens']:,} generated tokens"
        if result["model"] == NEMOTRON:
            settings += ", thinking enabled"
        if "seed" in sampling:
            settings += f", seed {sampling['seed']}"
        if "reasoning_effort" in sampling:
            settings += f", {sampling['reasoning_effort']} reasoning effort"
        lines += [
            "Provider: NVIDIA NIM. "
            f"Temperature {sampling['temperature']}, top-p {sampling['top_p']}, "
            f"{settings}.",
            "",
        ]
    lines += [
        f"Model: {result['model']}. One repair per task and condition. "
        "Every condition uses the same starting RTL and published security requirements.", "",
        "| Condition | Functional tasks | Security tasks | Both | Security checks |",
        "|---|---:|---:|---:|---:|",
    ]
    for row in result["summary"]:
        lines.append(
            f"| {row['label']} | {row['functional']}/{row['tasks']} | {row['security']}/{row['tasks']} "
            f"| {row['both']}/{row['tasks']} | {row['security_checks']}/{row['total_security_checks']} |"
        )
    lines += [
        "", "| Task | Condition | Functional checks | Security checks |",
        "|---|---|---:|---:|",
    ]
    for case in result["cases"]:
        for variant, score in case["variants"].items():
            f, s = score["functional"], score["security"]
            lines.append(
                f"| {case['title']} | {ARMS.get(variant, 'Original RTL')} "
                f"| {f['passed']}/{f['total']} | {s['passed']}/{s['total']} |"
            )
    (output / "report.md").write_text("\n".join(lines) + "\n", encoding="utf-8")


def run_experiment(output, client=None, *, replay=None, progress=None, jobs=1):
    config, baseline, tasks = inputs()
    tools = icarus_tools()
    yosys = shutil.which("yosys")
    if not yosys:
        raise RuntimeError("Put Yosys on PATH to run the structural review.")
    recorded = read_json(replay / "metadata.json") if replay else {}
    metadata = {
        "baseline_run": baseline.name,
        "baseline_condition": config["baseline_condition"],
        "manifest_sha256": sha256(SUITES["challenge"]),
        "policy_sha256": sha256(CONFIG),
        "starting_rtl_sha256": {
            task["task_id"]: sha256(baseline / config["baseline_condition"] / task["task_id"] / "candidate.v")
            for task in tasks
        },
        "model": client.model if client else recorded["model"],
        "sampling": client.sampling if client else recorded["sampling"],
        "yosys": process_output(run_command([yosys, "-V"], ROOT)),
        "iverilog": process_output(run_command([tools[0], "-V"], ROOT)).splitlines()[0],
        "scikit_learn": version("scikit-learn"),
    }
    provider = getattr(client, "provider", None) if client else recorded.get("provider")
    if provider:
        metadata["provider"] = provider
    output.mkdir(parents=True, exist_ok=True)
    metadata_path = output / "metadata.json"
    if metadata_path.is_file() and read_json(metadata_path) != metadata:
        raise ValueError("This review directory was created with different inputs or settings.")
    write_json(metadata_path, metadata)
    def prepare(task):
        task_id = task["task_id"]
        policy = config["policies"][task_id]
        original = baseline / config["baseline_condition"] / task_id / "candidate.v"
        case = output / task_id
        case.mkdir(exist_ok=True)
        evidence = analyze(original, task, policy, yosys)
        write_json(case / "evidence.json", evidence)
        variants = {"original": evaluate_variant(task, original, tools, case / "original_checks.json")}
        entry = {"task_id": task_id, "title": task["title"], "evidence": evidence, "variants": variants}
        return entry, task, policy, original.read_text(encoding="utf-8")

    def measure(prepared, arm):
        entry, task, policy, source = prepared
        prompt = repair_prompt(task, policy, source, arm, entry["evidence"])
        repair = measure_repair(output / entry["task_id"], arm, prompt, task, tools, client, replay)
        if progress:
            progress(task["title"], ARMS[arm])
        return repair

    cases = []
    if jobs == 1:
        for task in tasks:
            prepared = prepare(task)
            entry = prepared[0]
            for arm in ARMS:
                entry["variants"][arm] = measure(prepared, arm)
            cases.append(entry)
    else:
        prepared_cases = [prepare(task) for task in tasks]
        failures = []
        with ThreadPoolExecutor(max_workers=jobs) as executor:
            pending = {
                executor.submit(measure, prepared, arm): (prepared[0], arm)
                for arm in ARMS for prepared in prepared_cases
            }
            for future in as_completed(pending):
                entry, arm = pending[future]
                try:
                    entry["variants"][arm] = future.result()
                except NvidiaError as error:
                    message = f"{entry['title']} · {ARMS[arm]}: {error}"
                    failures.append(message)
                    if progress:
                        progress(entry["title"], f"{ARMS[arm]} · {error}")
        if failures:
            raise RuntimeError(f"{len(failures)} repairs did not receive a complete NVIDIA response. {failures[0]}")
        for entry, *_ in prepared_cases:
            variants = entry["variants"]
            entry["variants"] = {arm: variants[arm] for arm in ("original", *ARMS)}
            cases.append(entry)
    result = {"model": metadata["model"], "cases": cases, "summary": summarize(cases)}
    if provider:
        result.update(provider=provider, sampling=metadata["sampling"])
    write_report(output, result)
    write_json(output / "results.json", result)
    return result


def main():
    from dashboard import PROJECT_ROOT, configured_key

    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--output", type=Path, required=True)
    parser.add_argument("--model", choices=(*MODELS, *NVIDIA_MODELS), default=DEFAULT_MODEL)
    parser.add_argument("--replay", type=Path)
    parser.add_argument("--jobs", type=int, choices=(1, 2, 3), default=1,
                        help="Number of independent repairs to run at once.")
    parser.add_argument("--stream-responses", action="store_true",
                        help="Use NVIDIA streaming transport with the same generation settings.")
    parser.add_argument("--cad-root", type=Path, default=PROJECT_ROOT)
    args = parser.parse_args()
    configure_cad_tools(args.cad_root)
    client = None
    if not args.replay:
        nvidia = args.model in NVIDIA_MODELS
        variable = "NVIDIA_API_KEY" if nvidia else "GROQ_API_KEY"
        if args.stream_responses and not nvidia:
            parser.error("--stream-responses is supported on NVIDIA model runs.")
        try:
            key, _ = configured_key(variable)
            if not key:
                parser.error(f"Set {variable} in .env to start a live review.")
            if nvidia:
                client = NvidiaClient(key, args.model, stream_responses=args.stream_responses)
            else:
                client = GroqClient(key, args.model, output_limit=REPAIR_LIMIT, rate_retries=3)
        except (RuntimeError, ValueError) as error:
            parser.error(str(error))
    try:
        run_experiment(args.output, client, replay=args.replay, jobs=args.jobs,
                       progress=lambda task, arm: print(f"{task} · {arm}", flush=True))
    except (RuntimeError, ValueError) as error:
        parser.exit(1, f"{error}\n")
    print(f"Saved {args.output / 'report.md'}", flush=True)


if __name__ == "__main__":
    main()

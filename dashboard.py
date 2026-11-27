"""Serve the local research dashboard and run Groq benchmarks."""

import argparse
from datetime import datetime, timezone
from http import HTTPStatus
from http.server import BaseHTTPRequestHandler, ThreadingHTTPServer
import json
import os
from pathlib import Path
from threading import Lock, Thread
from urllib.parse import unquote, urlsplit
from uuid import uuid4

from bench import (
    HINTS, ROOT, SUITES, configure_cad_tools, icarus_tools, read_json, run_benchmark, run_metadata,
    sha256, suite_manifest_path,
)
from groq_client import DEFAULT_MODEL, MODELS, SAMPLING, GroqClient, GroqError
from nvidia_client import NVIDIA_MODELS, NvidiaClient
from rtl_review import ARMS, CONFIG, REPAIR_LIMIT, REVIEW_RUNS, baseline_input_dir, run_experiment


RUNS = ROOT / "runs"
WEB = ROOT / "web"
ENV_FILE = ROOT / ".env"
ASSETS = {
    "/": ("index.html", "text/html"),
    "/styles.css": ("styles.css", "text/css"),
    "/app.js": ("app.js", "text/javascript"),
    "/review.js": ("review.js", "text/javascript"),
}
PROJECT_ROOT = ROOT
SUITE_LABELS = {"pilot": "Pilot", "challenge": "Challenge"}
SUITE_OUTPUT_LIMITS = {"pilot": SAMPLING["max_completion_tokens"], "challenge": 2048}


def clean_key(key, provider="Groq"):
    if not isinstance(key, str):
        raise ValueError(f"Enter a valid {provider} API key.")
    key = key.strip()
    if len(key) > 512 or any(not char.isascii() or char.isspace() for char in key):
        raise ValueError(f"A {provider} API key must be on a single line with no spaces.")
    return key


def configured_key(variable="GROQ_API_KEY"):
    provider = "NVIDIA" if variable == "NVIDIA_API_KEY" else "Groq"
    try:
        lines = ENV_FILE.read_text(encoding="utf-8-sig").splitlines()
    except FileNotFoundError:
        lines = []
    except (OSError, UnicodeError):
        raise ValueError("Could not read .env. Save it as a UTF-8 text file.") from None
    for line in lines:
        name, _, value = line.partition("=")
        if name.strip().removeprefix("export ").strip() == variable:
            key = value.strip()
            if len(key) >= 2 and key[0] in "\"'" and key[0] == key[-1]:
                key = key[1:-1]
            if key:
                return clean_key(key, provider), ".env"
    key = clean_key(os.environ.get(variable, ""), provider)
    return key, "environment" if key else None


def read_run(directory):
    metadata = read_json(directory / "metadata.json")
    rows = read_json(directory / "results.json")
    model = metadata.get("generation", {})
    sampling = model.get("sampling", {})
    suite = metadata.get("suite", "pilot")
    groups = {}
    for row in rows:
        counts = groups.setdefault(row["condition"], dict(tasks=0, functional=0, security=0, both=0))
        counts["tasks"] += 1
        for field in ("functional", "security", "both"):
            counts[field] += row[f"{field}_passed"]
    return {
        "id": directory.name, "mode": metadata["mode"], "conditions": groups,
        "suite": suite, "earlier_tasks": metadata["manifest_sha256"] != sha256(SUITES[suite]),
        "model": model.get("model_name") or model.get("model_file", ""),
        "provider": model.get("provider", "local"),
        "output_limit": sampling.get("max_completion_tokens") or sampling.get("max_tokens"),
        "timestamp": datetime.fromtimestamp(
            (directory / "results.json").stat().st_mtime, timezone.utc,
        ).isoformat(),
    }


def complete_runs():
    runs = []
    for directory in RUNS.iterdir() if RUNS.exists() else ():
        if not directory.is_dir() or not (directory / "results.json").is_file():
            continue
        try:
            run = read_run(directory)
        except (OSError, ValueError, KeyError):
            continue
        if run["mode"] != "replay":
            runs.append(run)
    return sorted(runs, key=lambda run: run["timestamp"], reverse=True)


def scafe_overview(root):
    corpus = root / "TrustHub"
    families = {}
    for folder in sorted(corpus.iterdir()) if corpus.is_dir() else ():
        if folder.is_dir():
            family = folder.name.rsplit("-T", 1)[0]
            families.setdefault(family, []).append(folder.name)
    return {
        "families": families,
        "notebook": (root / "reproduce" / "improved_ht_detection.ipynb").is_file(),
        "paper": "https://doi.org/10.1109/VDAT72243.2026.11704646",
    }


def saved_reviews():
    records = sorted(
        REVIEW_RUNS.glob("*/results.json"), key=lambda path: path.stat().st_mtime, reverse=True,
    )
    history, latest = [], None
    for record in records:
        try:
            metadata = read_json(record.with_name("metadata.json"))
            run = {"id": record.parent.name, "model": metadata["model"]}
            if latest is None:
                latest = {"id": run["id"], **read_json(record)}
        except (OSError, ValueError, KeyError):
            continue
        history.append(run)
    return history, latest


class Dashboard:
    def __init__(self, scafe_root):
        self.manifests = {suite: read_json(path) for suite, path in SUITES.items()}
        self.scafe = scafe_overview(scafe_root)
        self.key = ""
        self.models = []
        self.lock = Lock()
        self.job = None

    def task_list(self, suite):
        fields = (
            "task_id", "title", "cwe_id", "cwe_name", "problem_description",
            "functional_tests", "security_tests",
        )
        return [{field: task[field] for field in fields} for task in self.manifests[suite]["tasks"]]

    def connect(self, key):
        key = clean_key(key)
        if not key:
            raise ValueError("Enter a valid Groq API key.")
        models = GroqClient(key).available_models()
        if not models:
            raise ValueError("This Groq project has no access to the dashboard models.")
        with self.lock:
            self.key = key
            self.models = models

    def credentials(self):
        key, source = configured_key()
        if key:
            return key, list(MODELS), source
        return self.key, self.models, "browser" if self.key else None

    def state(self):
        with self.lock:
            job = self.job.copy() if self.job else None
            try:
                key, models, source = self.credentials()
                credential_error = None
            except ValueError as error:
                key, models, source, credential_error = "", [], None, str(error)
        try:
            nvidia, _ = configured_key("NVIDIA_API_KEY")
        except ValueError:
            nvidia = ""
        review_history, latest = saved_reviews()
        return {
            "connected": bool(key), "credential_source": source, "credential_error": credential_error,
            "available_models": models, "default_model": DEFAULT_MODEL,
            "models": {model: settings["name"] for model, settings in MODELS.items()},
            "job": job, "runs": complete_runs(), "scafe": self.scafe,
            "review": latest, "review_history": review_history,
            "review_models": {
                DEFAULT_MODEL: {"label": MODELS[DEFAULT_MODEL]["name"], "connected": DEFAULT_MODEL in models},
                **{
                    model: {"label": settings["label"], "connected": bool(nvidia)}
                    for model, settings in NVIDIA_MODELS.items()
                },
            },
            "tasks": self.task_list("pilot"),
            "suites": {
                suite: {
                    "label": SUITE_LABELS[suite], "tasks": self.task_list(suite),
                    "output_limit": SUITE_OUTPUT_LIMITS[suite],
                }
                for suite in SUITES
            },
            "default_suite": "challenge",
        }

    def launch(self, model, suite="pilot"):
        if not isinstance(suite, str) or suite not in self.manifests:
            raise ValueError("Choose a benchmark suite.")
        with self.lock:
            key, models, _source = self.credentials()
            if not key:
                raise ValueError("Add GROQ_API_KEY to .env or connect Groq before running.")
            if not isinstance(model, str) or model not in models:
                raise ValueError("Choose a model available to this Groq project.")
            if self.job and self.job["status"] == "running":
                raise ValueError("A benchmark is already running.")
            simulators = icarus_tools()
            client = GroqClient(key, model, output_limit=SUITE_OUTPUT_LIMITS[suite])
            stamp = datetime.now(timezone.utc).strftime("%Y%m%d-%H%M%S")
            run_id = f"groq-{stamp}-{uuid4().hex[:6]}"
            self.job = {
                "id": run_id, "model": model, "suite": suite, "status": "running", "completed": 0,
                "total": len(self.manifests[suite]["tasks"]) * len(HINTS), "message": "Generating Verilog",
            }
            job = self.job.copy()
        Thread(target=self.run, args=(client, run_id, simulators, suite), daemon=True).start()
        return job

    def run(self, client, run_id, simulators, suite):
        output = RUNS / run_id

        def progress(row):
            with self.lock:
                self.job["completed"] += 1
                self.job["message"] = f"Evaluated {row['title']}"

        try:
            output.mkdir(parents=True, exist_ok=False)
            manifest = self.manifests[suite]
            metadata = run_metadata(manifest, simulators[0], "generation", suite)
            metadata["generation"] = {
                "provider": "groq", "model_id": client.model,
                "model_name": MODELS[client.model]["name"], "sampling": client.sampling,
            }
            run_benchmark(output, manifest, metadata, HINTS, simulators,
                          generate=client.complete, on_trial=progress)
        except GroqError as error:
            status, message = "failed", str(error)
        except Exception:
            status, message = "failed", "The local simulation runner stopped. Check Icarus Verilog and the runs folder."
        else:
            status, message = "complete", "Cloud benchmark complete"
        with self.lock:
            self.job.update(status=status, message=message)

    def launch_review(self, model=DEFAULT_MODEL):
        with self.lock:
            if self.job and self.job["status"] == "running":
                raise ValueError("An evaluation is already running.")
            if isinstance(model, str) and model in NVIDIA_MODELS:
                key, _ = configured_key("NVIDIA_API_KEY")
                if not key:
                    raise ValueError("Add NVIDIA_API_KEY to the project's .env and try again.")
                client = NvidiaClient(key, model)
            elif model == DEFAULT_MODEL:
                key, models, _ = self.credentials()
                if DEFAULT_MODEL not in models:
                    raise ValueError("Connect a Groq project with GPT-OSS 120B access.")
                client = GroqClient(key, output_limit=REPAIR_LIMIT, rate_retries=3)
            else:
                raise ValueError("Choose a supported review model.")
            failed = (
                self.job and self.job.get("kind") == "review"
                and self.job["model"] == model and self.job["status"] == "failed"
            )
            run_id = self.job["id"] if failed else f"review-{uuid4().hex[:10]}"
            self.job = {
                "id": run_id, "kind": "review", "model": model, "status": "running",
                "completed": 0, "total": len(read_json(CONFIG)["policies"]) * len(ARMS),
                "message": "Synthesizing the starting RTL",
            }
            job = self.job.copy()
        Thread(target=self.run_review, args=(client, run_id), daemon=True).start()
        return job

    def run_review(self, client, run_id):
        def progress(task, variant):
            with self.lock:
                self.job["completed"] += 1
                self.job["message"] = f"{task} · {variant}"

        try:
            run_experiment(REVIEW_RUNS / run_id, client, progress=progress)
        except (RuntimeError, ValueError) as error:
            status, message = "failed", str(error)
        except Exception:
            status, message = "failed", "The review stopped. Check Yosys, Icarus Verilog, and scikit-learn."
        else:
            status, message = "complete", "Paired review saved"
        with self.lock:
            self.job.update(status=status, message=message)


def find_run(run_id):
    if run_id in {".", ".."} or not run_id or any(
        char not in "abcdefghijklmnopqrstuvwxyzABCDEFGHIJKLMNOPQRSTUVWXYZ0123456789-_" for char in run_id
    ):
        raise FileNotFoundError
    directory = RUNS / run_id
    if not (directory / "results.json").is_file():
        raise FileNotFoundError
    return directory


def review_result(parts):
    run_id = parts[2]
    directory = next(
        path.parent for path in REVIEW_RUNS.glob("*/results.json") if path.parent.name == run_id
    )
    if len(parts) == 3:
        result = {"id": directory.name, **read_json(directory / "results.json")}
        return json.dumps(result).encode(), "application/json"
    if len(parts) == 4 and parts[3] == "report":
        return (directory / "report.md").read_bytes(), "text/plain"
    if len(parts) != 5:
        raise FileNotFoundError
    task_id, arm = parts[3:]
    result = read_json(directory / "results.json")
    task = next(case for case in result["cases"] if case["task_id"] == task_id)
    if arm == "original":
        meta = read_json(directory / "metadata.json")
        baseline = baseline_input_dir(meta["baseline_run"])
        source = baseline / meta["baseline_condition"] / task["task_id"] / "candidate.v"
        checks = directory / task["task_id"] / "original_checks.json"
    elif arm in ARMS:
        location = directory / task["task_id"] / arm
        source, checks = location / "candidate.v", location / "checks.json"
    else:
        raise FileNotFoundError
    return json.dumps({
        "source": source.read_text(encoding="utf-8") if source.is_file() else None,
        "checks": read_json(checks),
    }).encode(), "application/json"


class Handler(BaseHTTPRequestHandler):
    def setup(self):
        super().setup()
        self.connection.settimeout(15)

    def respond(self, status, content, content_type):
        self.send_response(status)
        self.send_header("Content-Type", content_type + "; charset=utf-8")
        self.send_header("Content-Length", str(len(content)))
        self.send_header("Cache-Control", "no-store")
        self.send_header("X-Content-Type-Options", "nosniff")
        self.send_header("Content-Security-Policy", "default-src 'self'; base-uri 'none'; frame-ancestors 'none'")
        self.end_headers()
        self.wfile.write(content)

    def json_response(self, status, data):
        self.respond(status, json.dumps(data, ensure_ascii=False).encode(), "application/json")

    def is_local(self, post=False):
        hosts = {f"{host}:{self.server.server_port}" for host in ("127.0.0.1", "localhost")}
        host = self.headers.get("Host")
        if host not in hosts:
            return False
        return not post or self.headers.get("Origin") == f"http://{host}"

    def do_GET(self):
        if not self.is_local():
            self.json_response(HTTPStatus.FORBIDDEN, {"error": "Open the loopback dashboard URL."})
            return
        path = urlsplit(self.path).path
        if path in ASSETS:
            asset, kind = ASSETS[path]
            self.respond(HTTPStatus.OK, (WEB / asset).read_bytes(), kind)
            return
        if path == "/api/state":
            self.json_response(HTTPStatus.OK, self.server.dashboard.state())
            return
        try:
            parts = [unquote(part) for part in path.strip("/").split("/")]
            if parts[:2] == ["api", "review"]:
                content, content_type = review_result(parts)
                self.respond(HTTPStatus.OK, content, content_type)
                return
            if parts[:2] != ["api", "runs"]:
                raise FileNotFoundError
            directory = find_run(parts[2])
            if len(parts) == 3:
                value = {"metadata": read_json(directory / "metadata.json"),
                         "rows": read_json(directory / "results.json")}
            elif len(parts) == 5:
                condition, task_id = parts[3:]
                metadata = read_json(directory / "metadata.json")
                path = suite_manifest_path(metadata.get("suite", "pilot"), metadata["manifest_sha256"])
                tasks = read_json(path)["tasks"]
                task = next(task for task in tasks if task["task_id"] == task_id)
                if condition == "reference":
                    candidate = ROOT / "data" / task_id / task["golden_file"]
                    value = {"candidate": candidate.read_text(encoding="utf-8"), "prompt": None}
                elif condition in HINTS:
                    trial = directory / condition / task_id
                    candidate = trial / "candidate.v"
                    value = {
                        "candidate": candidate.read_text(encoding="utf-8") if candidate.is_file() else None,
                        "prompt": read_json(trial / "prompt.json"),
                    }
                else:
                    raise FileNotFoundError
            else:
                raise FileNotFoundError
        except (IndexError, KeyError, OSError, StopIteration, ValueError):
            self.json_response(HTTPStatus.NOT_FOUND, {"error": "Record not found."})
            return
        self.json_response(HTTPStatus.OK, value)

    def do_POST(self):
        if not self.is_local(post=True) or self.headers.get_content_type() != "application/json":
            self.json_response(HTTPStatus.FORBIDDEN, {"error": "Use the local dashboard to make this request."})
            return
        try:
            length = int(self.headers.get("Content-Length", 0))
            if not 0 < length <= 2048:
                raise ValueError("Invalid request length.")
            payload = json.loads(self.rfile.read(length))
            if not isinstance(payload, dict):
                raise ValueError("Expected a JSON object.")
            if self.path == "/api/connect":
                self.server.dashboard.connect(payload.get("key"))
                value = self.server.dashboard.state()
            elif self.path == "/api/run":
                value = self.server.dashboard.launch(payload.get("model"), payload.get("suite", "pilot"))
            elif self.path == "/api/review":
                value = self.server.dashboard.launch_review(payload.get("model", DEFAULT_MODEL))
            else:
                self.json_response(HTTPStatus.NOT_FOUND, {"error": "Unknown action."})
                return
        except (ValueError, RuntimeError) as error:
            self.json_response(HTTPStatus.BAD_REQUEST, {"error": str(error)})
        else:
            self.json_response(HTTPStatus.OK, value)

    def log_message(self, *_args):
        pass


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--port", type=int, default=8765)
    parser.add_argument("--scafe-root", type=Path, default=PROJECT_ROOT)
    args = parser.parse_args()
    configure_cad_tools(args.scafe_root)
    with ThreadingHTTPServer(("127.0.0.1", args.port), Handler) as server:
        server.dashboard = Dashboard(args.scafe_root)
        print(f"Silicon Lab dashboard · http://127.0.0.1:{server.server_port}", flush=True)
        try:
            server.serve_forever()
        except KeyboardInterrupt:
            pass


if __name__ == "__main__":
    main()

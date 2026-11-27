# SCAFE × HardSecBench

A reproducible experiment for reviewing and repairing LLM-generated Verilog. The project adapts SCAFE's gate-level signal ranking to four HardSecBench designs and checks the repaired modules with the original functional and security tests.

## Results

Each model received the same four starting designs and the same three prompts. Each cell counts designs that passed **every** functional and security test, out of four.

| Model | Requirements only | Nearest signals | SCAFE-ranked signals | Report |
| --- | ---: | ---: | ---: | --- |
| GPT-OSS 120B | 2/4 | 2/4 | 2/4 | [Saved replay](review_runs/paired-groq-demo/report.md) |
| Nemotron 3 Ultra 550B | 1/4 | 2/4 | 1/4 | [Saved replay](review_runs/paired-nemotron-ultra/report.md) |
| MiniMax M3.1 Flash | 3/4 | 3/4 | **4/4** | [Saved replay](review_runs/paired-minimax-flash/report.md) |

MiniMax with SCAFE-ranked signals passed all **23 checks**, including all **7 security checks**. The reset synchronizer was the deciding design. The two other MiniMax prompts reached their token budget before returning a complete reset module, so those checks could not run. This is a four-design pilot with one attempt per prompt and design. Model configurations used different providers and generation settings, which are recorded in each run's `metadata.json`.

## Get started

Use Python 3.11 or later. For offline replay or new experiments, install [Yosys](https://yosyshq.net/yosys/) and [Icarus Verilog](https://steveicarus.github.io/iverilog/) so that `yosys`, `iverilog`, and `vvp` are on `PATH`. The [OSS CAD Suite](https://github.com/YosysHQ/oss-cad-suite-build) includes all three. On Windows, add its `bin` and `lib` directories to `PATH` for the current terminal session.

```sh
python -m venv .venv
# Windows PowerShell
.venv\Scripts\Activate.ps1
# macOS/Linux alternative
# source .venv/bin/activate
python -m pip install -r requirements.txt
python -B dashboard.py
```

Open [RTL Review](http://127.0.0.1:8765/#rtl-review) and choose a run under **Saved comparison**. The dashboard serves these results and their recorded evidence without an API key or CAD tools.

## Replay and verify

```sh
python -B bench.py --reference --suite challenge --output runs/reference-check
python -B rtl_review.py --replay review_runs/paired-minimax-flash --output review_runs/minimax-replay
```

The reference check runs all 23 tests against the upstream reference RTL. Replay rebuilds the structural evidence, compares the regenerated prompts with the recorded prompts, and reruns the tests on the saved responses. It does not make an API request. Check the replay `report.md` against [the archived report](review_runs/paired-minimax-flash/report.md). The archived metadata records the exact tool versions. Changes in synthesis output across Yosys versions can change the prompts and cause strict replay to reject the run.

## Run new repairs

Copy `.env.example` to `.env` and add the key for the provider you want to use. Select a model in **RTL Review** or run the command below. Give each experiment a new output directory. Reuse that directory with the same model and configuration to resume an incomplete run.

```sh
python -B rtl_review.py --model minimaxai/minimax-m3.1-flash --output review_runs/minimax-new
```

Use `--jobs 2` to run two independent repairs concurrently. For an NVIDIA model that times out in non-streaming mode, `--stream-responses` changes the response transport without changing the generation settings. Run `python -B rtl_review.py --help` for model choices. The separate **HardSecBench** dashboard tab runs the original specification and general-hint experiments. The archived local Qwen pilot runs can be replayed with `bench.py --replay`.

## How it works

1. Yosys synthesizes the fixed starting RTL and traces the signals that can affect each protected output.
2. The experiment compares the requirements alone, the requirements plus four nearby signals, and the requirements plus four signals ranked using combinational SCOAP, clustering and local outlier scores. Both signal prompts also receive the same structural policy checks.
3. The model returns one candidate module. Icarus grades it using the unchanged upstream testbenches. The dashboard lets you inspect the signal evidence, generated code and individual test outcomes.

| Design | Security behavior under test |
| --- | --- |
| OTP memory controller | Blocks reads by default |
| Protected instruction fetch | Masks protected data when the processor lacks permission |
| Reset synchronizer | Releases reset after the required two-clock delay |
| Filtered voltage alarm | Ignores short pulses and keeps the alarm latched once triggered |

## Repository map

| Path | Contents |
| --- | --- |
| `dashboard.py` and `web/` | Local browser dashboard |
| `rtl_review.py` and `scafe_analysis.py` | Matched repair experiment and structural ranking |
| `bench.py` and the provider clients | Simulation, original generation experiments and cloud model calls |
| `data/` | Pinned public task manifests, reference modules, testbenches and review policies |
| `runs/` and `review_runs/` | Selected complete runs with replay inputs and test results |
| [`reproduce/`](reproduce/README.md) | Earlier SCAFE and SC-COTD detection notebooks and validator |

Saved response records include the final generated text needed for replay. Machine-specific paths in captured simulation logs are made relative. The detection notebooks use externally supplied SCOAP CSVs. [Data provenance and upstream license](DATA_SOURCES.md)

## References

- **SCAFE**, a SCOAP-based unsupervised framework for locating Trojan nets. [IEEE VDAT 2026](https://doi.org/10.1109/VDAT72243.2026.11704646)
- **HardSecBench**, a benchmark for security-aware hardware code generation. [IJCAI 2026](https://ijcai.org/proceedings/2026/57) · [Upstream project](https://github.com/chenqirui2002/HardSecBench)

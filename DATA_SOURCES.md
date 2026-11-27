# Dataset and run provenance

The HardSecBench Verilog files in `data/` come from the upstream filtered dataset at commit `d4ce6771003b86eaca43769900fae7600069a8ff`. The [pilot manifest](data/manifest.json) and [challenge manifest](data/challenge.json) identify the source archive hash, upstream tasks and seed IDs. The files retain the upstream [MIT license and copyright notice](UPSTREAM-LICENSE).

The paired repair experiments start with the recorded `no_hint` designs from [the GPT-OSS Challenge run](runs/groq-20261121-105022-fbe478/report.md). [Review policy annotations](data/review.json) specify the output signals and checks used for structural evidence. The functional and security testbenches are unchanged. Provider records preserve final responses, completion status and available usage metadata. The archive includes completed runs and excludes interrupted sessions.

The SCAFE notebooks in `reproduce/` describe the earlier detection work and its baseline. They use separate SCOAP CSV inputs, such as STMT output computed on a locally obtained Trust-HUB benchmark. The Trust-HUB corpus, model weights and CAD binaries are external dependencies.

[HardSecBench pinned revision](https://github.com/chenqirui2002/HardSecBench/tree/d4ce6771003b86eaca43769900fae7600069a8ff) · [SCAFE publication](https://doi.org/10.1109/VDAT72243.2026.11704646)

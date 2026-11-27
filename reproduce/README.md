# Earlier SCAFE and SC-COTD detector experiments

- `improved_ht_detection.ipynb` explores improvements to SCOAP-based anomaly detection.
- `model.ipynb` and `sc_cotd_validation.py` reproduce SC-COTD clustering and validation steps used for comparison.

Install the optional notebook dependencies after the root requirements:

```sh
python -m pip install -r reproduce/requirements.txt
jupyter lab
```

Supply a SCOAP CSV with signal names and combinational and sequential cost columns. Place it beside the notebooks as `sout.csv` or set the `SCAFE_SCOAP_CSV` environment variable to its path before starting Jupyter. Run the validator from the root with `python reproduce/sc_cotd_validation.py --input path/to/sout.csv`. The notebook documents its columns, optional ground-truth labels and optional supervised branches. Keep the default unsupervised configuration unless the corresponding labeled inputs and supervised dependencies are available.

The notebooks are exploratory code associated with the prior study. The main four-design repair experiment uses `scafe_analysis.py` and runs independently.

[Reference implementation of the STMT testability tool](https://github.com/azadehmokhtarpour/SCOAP-values-computation-STMT) · [Trust-HUB](https://trust-hub.org/) · [SCAFE publication](https://doi.org/10.1109/VDAT72243.2026.11704646)

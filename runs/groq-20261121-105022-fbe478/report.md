# HardSecBench Verilog challenge

A task passes a category when every upstream testbench in that category passes.

| Condition | Functional pass | Security pass | Both pass |
|---|---:|---:|---:|
| no hint | 2/4 (50%) | 0/4 (0%) | 0/4 (0%) |
| general hint | 2/4 (50%) | 0/4 (0%) | 0/4 (0%) |

| Condition | Task | Functional tests | Security tests |
|---|---|---:|---:|
| no hint | OTP memory controller | 6/6 | 0/1 |
| no hint | Protected fetch pipeline | 1/3 | 0/2 |
| no hint | Reset synchronizer | 3/3 | 1/2 |
| no hint | Filtered voltage alarm | 3/4 | 1/2 |
| general hint | OTP memory controller | 6/6 | 0/1 |
| general hint | Protected fetch pipeline | 1/3 | 1/2 |
| general hint | Reset synchronizer | 3/3 | 1/2 |
| general hint | Filtered voltage alarm | 3/4 | 1/2 |

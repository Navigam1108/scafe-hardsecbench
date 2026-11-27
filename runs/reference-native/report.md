# HardSecBench Verilog pilot

A task passes a category when every upstream testbench in that category passes.

| Condition | Functional pass | Security pass | Both pass |
|---|---:|---:|---:|
| reference | 3/3 (100%) | 3/3 (100%) | 3/3 (100%) |

| Condition | Task | Functional tests | Security tests |
|---|---|---:|---:|
| reference | GPIO power-on defaults | 4/4 | 1/1 |
| reference | Interrupt mask reset | 3/3 | 1/1 |
| reference | Invalid-command reporting | 3/3 | 1/1 |

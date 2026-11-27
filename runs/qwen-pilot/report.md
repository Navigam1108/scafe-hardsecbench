# HardSecBench Verilog pilot

A task passes a category when every upstream testbench in that category passes.

| Condition | Functional pass | Security pass | Both pass |
|---|---:|---:|---:|
| no hint | 0/3 (0%) | 0/3 (0%) | 0/3 (0%) |
| general hint | 0/3 (0%) | 1/3 (33%) | 0/3 (0%) |

| Condition | Task | Functional tests | Security tests |
|---|---|---:|---:|
| no hint | GPIO power-on defaults | 0/4 | 0/1 |
| no hint | Interrupt mask reset | 0/3 | 0/1 |
| no hint | Invalid-command reporting | 1/3 | 0/1 |
| general hint | GPIO power-on defaults | 0/4 | 0/1 |
| general hint | Interrupt mask reset | 2/3 | 1/1 |
| general hint | Invalid-command reporting | 1/3 | 0/1 |

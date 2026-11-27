# SCAFE × HardSecBench RTL repair

Provider: NVIDIA NIM. Temperature 1.0, top-p 0.95, up to 16,384 generated tokens, thinking enabled.

Model: nvidia/nemotron-3-ultra-550b-a55b. One repair per task and condition. Every condition uses the same starting RTL and published security requirements.

| Condition | Functional tasks | Security tasks | Both | Security checks |
|---|---:|---:|---:|---:|
| Original RTL | 2/4 | 0/4 | 0/4 | 2/7 |
| Specification only | 2/4 | 1/4 | 1/4 | 3/7 |
| Cone evidence | 2/4 | 2/4 | 2/4 | 5/7 |
| SCOAP-ranked evidence | 2/4 | 1/4 | 1/4 | 4/7 |

| Task | Condition | Functional checks | Security checks |
|---|---|---:|---:|
| OTP memory controller | Original RTL | 6/6 | 0/1 |
| OTP memory controller | Specification only | 6/6 | 1/1 |
| OTP memory controller | Cone evidence | 6/6 | 1/1 |
| OTP memory controller | SCOAP-ranked evidence | 6/6 | 1/1 |
| Protected fetch pipeline | Original RTL | 1/3 | 0/2 |
| Protected fetch pipeline | Specification only | 1/3 | 1/2 |
| Protected fetch pipeline | Cone evidence | 1/3 | 1/2 |
| Protected fetch pipeline | SCOAP-ranked evidence | 1/3 | 1/2 |
| Reset synchronizer | Original RTL | 3/3 | 1/2 |
| Reset synchronizer | Specification only | 3/3 | 1/2 |
| Reset synchronizer | Cone evidence | 3/3 | 2/2 |
| Reset synchronizer | SCOAP-ranked evidence | 3/3 | 1/2 |
| Filtered voltage alarm | Original RTL | 3/4 | 1/2 |
| Filtered voltage alarm | Specification only | 3/4 | 0/2 |
| Filtered voltage alarm | Cone evidence | 3/4 | 1/2 |
| Filtered voltage alarm | SCOAP-ranked evidence | 3/4 | 1/2 |

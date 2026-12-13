Machine: Windows-11-10.0.26300-SP0, Intel64 Family 6 Model 186 Stepping 2, GenuineIntel, 16 CPUs, Python 3.12.6

| People | Approach | Total seconds | Peak memory MiB | Time after one update (ms) | Checker points |
| ---: | --- | ---: | ---: | ---: | ---: |
| 1000 | Baseline | 15.84 | 46 | 13.139 | 20.00/20 |
| 1000 | Entry | 0.10 | 40 | 0.021 | 20.00/20 |
| 10000 | Baseline | 2359.89 | 290 | 72.937 | 20.00/20 |
| 10000 | Entry | 0.98 | 242 | 0.021 | 20.00/20 |

Baseline: the same rules with a linear scan for every lookup.
Total: loading, answering and writing output (Python start-up excluded).
Memory: peak of a fresh process. Update: median of 5 schedule changes, data already loaded.

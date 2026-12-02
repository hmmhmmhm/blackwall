# Startup CPU halt investigation

The prior appended UDF fault was retested with a startup loop that exits if Renode reports `cpu.IsHalted`. The first attempt was interrupted; its partial log is retained. A second run of the same candidate waited the configured 60-host-second startup bound and recorded `halted: false`, CFSR `0x10001`, HFSR `0x40000000`, PC `0xeffffffe`, and no return-address observation. The command exited 1 and classified the result as a CPU fault. This demonstrates that `IsHalted` alone does not detect this failure or resolve its reporting delay; the experimental loop change was reverted. There is no basis here to equate ordinary stalled or sleeping execution with an unrecoverable fault.

The earlier 120-second and current 60-second bounds differ by configuration and are not evidence of a speedup. A reliable fault-stop condition that does not discard recoverable guest exceptions remains to be investigated. Virtual input only; no physical hardware was accessed.

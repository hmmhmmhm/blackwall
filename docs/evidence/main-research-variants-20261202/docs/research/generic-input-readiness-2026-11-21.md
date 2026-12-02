# Generic input readiness observation

The generic virtual runner now records GPIO27 configuration and level, UART0 power, transfer count and receive queue at its paused observation boundary. It does not inject a touch or send UART data. With the Faceclaw 39 main and startup-version controller fixture, the 20-second run reached its virtual limit; GPIO27 was configured with value 0x53, UART0 was on, and no screen was captured. This is a model observation, not proof that a touch scenario will succeed.

An earlier run with the default controller fixture stopped at an unmodeled controller read before the limit; it is retained separately. Both observations and the selected fixture differences are in [the evidence](../data/generic-input-readiness-2026-11-21.json). Six entry smokes, an observer-on/off pair, and 73 generic tests were repeated after the observation change; see [regression data](../data/p02-readiness-regression-2026-11-21.json). No physical hardware was accessed.

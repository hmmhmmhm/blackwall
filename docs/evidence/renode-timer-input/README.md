# Pinned Renode timer source

`timer14-research-01/AmbiqApollo4_Timer.cs` is the unmodified file at
`src/Emulator/Peripherals/Peripherals/Timers/AmbiqApollo4_Timer.cs` in Renode
infrastructure commit `066a7f13c052215632d469c995c89aea37c573b1`. Its MIT
license is retained as `timer14-research-01/MIT.txt`. The generator checks both
input hashes before applying Blackwall's timer adaptations.

From the repository root, set `OUTPUT` to a new file path and generate the
Timer7 candidate:

```sh
python3 tools/timer14_engine_source.py docs/evidence/renode-timer-input \
  "$OUTPUT" --timer7-pwm
```

The generated source is a model input. Generating it does not execute firmware,
validate the simulation, or establish physical-device behavior.

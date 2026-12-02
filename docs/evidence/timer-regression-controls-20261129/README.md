# Historical virtual timer regression controls

These files preserve two local Renode timer control experiments. Each directory contains the original launch script, board definition, guest control scripts, synthetic spin guest, and recorded JSON result. The source files were retained byte for byte. The original reports record 34 checks for `timer0` and 27 for `timer14`; these are historical results, not a fresh test run.

Both experiments used the same generated model, preserved here as `strict.cs`. Its SHA-256 digest is:

```text
ccb257b2287c3f6d79d8915a5b5a313cbd93b9f7d1db0f79460a928a82de25d6
```

The model was independently reconstructed in memory from a historical Blackwall core, a frozen extension, the pinned Timer14 engine, and the Timer14 adapter, and then compared byte for byte with both historical model copies. It includes adapted Antmicro code under the MIT notices retained in the source; the corresponding [MIT license text](../../../licenses/MIT.txt) is included in this repository.

The launch scripts refer to `/work`, the original container workspace. To prepare a future reproduction, supply this `strict.cs` alongside one control directory's files in that workspace and use a compatible Renode environment. A compatible environment and a fresh run have not been verified; the recorded reports are not proof of a current result.

`spin.bin` is a 10-byte synthetic Cortex-M vector and infinite loop: its bytes are `0010002009000100fee7`. It is not a physical-device dump. These controls concern modeled timer behavior and do not establish physical-device timing, original interrupt-handler behavior, or hardware compatibility.

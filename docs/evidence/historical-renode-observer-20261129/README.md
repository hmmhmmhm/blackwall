# Historical Renode result observer

`result.py` is a byte-exact copy of a locally retained Renode result observer. An inventory comparison found 1,407 identical copies among same-size files; 27 same-size candidates could not be read and were not counted. The 1,407 copies are not evidence of 1,407 independent runs.

The script reads a Renode monitor and modeled peripheral state and writes an observation to the console. It requires a compatible Renode environment and specific model components. It is historical source evidence, not a standalone program or a fresh test result. The current [main probe generator](../../../tools/run_renode_main_probe.py) contains a related result observer template, but its output is not byte-identical to this retained version.

No `probe.resc` adjacent to the matching copies contained the literal filename `result.py` in the bounded check. This does not rule out other references or prove that any copy was unused. Original experiment directories remain in place. The file does not establish physical-device behavior or compatibility.

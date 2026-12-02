# Export a captured command list

`tools/command_list_export.py` extracts a known sequence of 32-bit words from a memory snapshot. Provide the snapshot base address, the aligned command-list address, and the number of words:

```sh
python3 tools/command_list_export.py \
  --snapshot SNAPSHOT --base 0x21000000 --address ADDRESS \
  --words COUNT --output OUTPUT
```

The output starts with `NCL0`, followed by a little-endian 32-bit word count and the selected little-endian words. The command accepts 1–4,096 words, checks alignment and snapshot bounds, and requires a new output file outside the repository.

The tool does not find command lists or validate GPU behavior. Its output contains captured bytes and inherits the sensitivity and redistribution restrictions of the input. Review both before sharing. The tests use synthetic input and do not establish physical-device behavior.

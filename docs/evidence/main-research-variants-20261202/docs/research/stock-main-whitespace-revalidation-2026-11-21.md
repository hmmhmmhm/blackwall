# Stock main fixture whitespace revalidation

Two previously pinned model inputs contained spaces on otherwise empty lines. The original inputs and hash manifest were preserved privately. Exactly four spaces were removed from each affected line and the stock main runner's expected hashes were updated. The Python source has an identical parsed AST; the C# input differs only by the stated blank-line whitespace. Historical evidence retains its original model hashes.

A fresh stock 2.4 direct-main virtual frame scenario observed the original main reset and produced SHA-256 `5bed2a24ac17aa73a627552376d35af5c27988fd57e60e12faa7c29b55403501`, matching the prior recorded frame and the same run's guest SRAM. Eight stock frame tests and 20 frame CLI tests passed. Input and deterministic fill copies were verified and removed; the original image, logs, model copies, frame and backup remain. This bounded scenario does not establish physical hardware behavior.

[Hashes, witness and cleanup](../data/stock-main-whitespace-revalidation-2026-11-21.json).

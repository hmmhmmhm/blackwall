# Stock 2.4 main-reset display model

These source and configuration files describe the pinned virtual stock 2.4 main-reset display scenario. The model uses synthetic touch, controller and UART behavior; it does not contain the firmware image. The main image is supplied separately at execution time. `strict.cs` and `probe.resc` are reused by hash from `models/faceclaw38`. The scenario and its verification are described in [the research record](../../docs/research/stock-direct-frame-reaudit-2026-11-20.md).

`board.repl` is deterministically assembled from the pinned `models/stock24/board.repl` by `stock_main_frame.derive_main_board` and verified against the reviewed main-reset board SHA-256. The original boot-board fixture remains the source of the embedded peripheral test data.

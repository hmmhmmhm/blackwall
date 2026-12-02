# Experimental cross-family MSPI0 retention read

A private experimental model extends the existing exact-PC MSPI0 retention response with an 18-byte guest instruction signature, while keeping the existing base-register, powered-on, and disabled-engine conditions. The signature occurs once in each of the four examined stock 2.4, Faceclaw 38, Faceclaw 39, and Glassly images. Matching bytes do not prove semantic equivalence or compatibility with other images.

The same model and board ran the original stock and Faceclaw 39 binaries. Stock passed the previous `0x400602b0` read guard and stopped at the next unsupported `0x47ff0000` read. Faceclaw 39 reached the 15-second virtual observation limit without a recorded unsupported access. These runs do not demonstrate a stock first screen, complete boot, or physical behavior.

The modified-stock negative control stopped earlier at an unrelated `0x40061118` write, before reaching the intended read. It is therefore inconclusive for the signature guard. The unchanged existing exact-PC branch also bypasses the new signature, and the new guest-code reads have not been tested for observer side effects. These are blockers to promoting this prototype into a generic model.

The frozen models and production CLI remain unchanged. The experiment source, model, board and logs remain in the private simulator directory. After hash and content checks, duplicate image and deterministic fill copies were removed; the recorded free-space delta was 23,461,888 bytes and may include unrelated filesystem activity. Details: [run results and cleanup](../data/mspi0-cross-family-prototype-2026-11-21.json).

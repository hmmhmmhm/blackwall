# Appended reference-layout candidate frame

The reference-candidate frame scenario accepts a candidate at least as long as the reviewed reference and no larger than the mapped `0x3c0000`-byte main region. Reset vectors, the parser and other required profile anchors remain subject to the existing checks. This does not establish that arbitrary layouts or changed anchor behavior are supported.

A candidate consisting of the reviewed Faceclaw 38 main plus 16 appended Thumb NOP bytes executed from main reset in the virtual scenario. The frame witness, reset observer and captured guest SRAM were independently rechecked: the 576×288 frame hash and memory bytes agree. The scenario used virtual touch and UART replies. The appended bytes were not observed executing; the result is a loading and display-path check, not proof of their behavior. No bootloader or physical hardware was used. [Evidence](../data/appended-reference-frame-2026-11-20.json); 46 related tests passed.

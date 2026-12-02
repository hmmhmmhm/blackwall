check('nominal-LFRC-nine-ticks',t.Counter==9 and t.Frequency==900)
g.WriteDoubleWord(0x73c0,0x610)
g.WriteDoubleWord(0x73c4,0xfffffffe)
g.WriteDoubleWord(0x73c0,0x611)

check('XT-1024-ticks',t.Counter==1024 and t.Frequency==32768)
old=t.Counter
for n in range(10):g.ReadDoubleWord(0x73c4)
check('reads-do-not-increment',t.Counter==old)
blocked('running-counter-write',lambda:g.WriteDoubleWord(0x73c4,5))
g.WriteDoubleWord(0x73c0,0xa10)

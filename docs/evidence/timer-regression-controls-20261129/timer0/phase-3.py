check('disable-preserves-count',t.Timer0Counter==held)
w(0x200,0x121);w(0x10,0xfffe);held=t.Timer0Counter

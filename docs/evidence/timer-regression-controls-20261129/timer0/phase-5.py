check('global0-gate-resumes',t.Timer0Counter>held)
blocked('running-counter-write',lambda:w(0x204,0))
w(0x200,0x123)

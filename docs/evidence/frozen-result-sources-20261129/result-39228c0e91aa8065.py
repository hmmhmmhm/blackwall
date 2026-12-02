import json
from System import Console
m=monitor.Machine
policy=None
if True:
    p=memory_policy
    policy=dict(violations=int(p.Violations),operation=str(p.LastOperation),address=int(p.LastAddress),
        width=int(p.LastWidth),pc=int(p.LastPC),written_bytes=int(p.WrittenBytes))
Console.WriteLine('BLACKWALL_MEMORY '+json.dumps(dict(policy=policy,
    sentinel=int(m.SystemBus.ReadDoubleWord(0x20000000)),result=int(m.SystemBus.ReadDoubleWord(0x20000004)),
    main_word=int(m.SystemBus.ReadDoubleWord(0x438800)))))

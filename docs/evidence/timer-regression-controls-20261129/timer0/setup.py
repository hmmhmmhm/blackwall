import json
from System import Console
m=monitor.Machine;b=m.SystemBus;g=m['sysbus.guard'];t=g.Timer14;checks=[]
def check(n,v):
    if not v:raise Exception(n)
    checks.append(n)
def state():return (t.Timer0Control,t.Timer0Counter,t.Timer0Compare0,t.Timer0Compare1,t.Timer0Mode,t.Control,t.Counter,t.Compare0,t.Compare1,t.GlobalEnable,t.Enable,t.Status,t.Timer0IRQ.IsSet,t.IRQ.IsSet,t.Reads,t.Writes)
def blocked(n,fn):
    old=state();count=g.AccessCount
    try:fn()
    except Exception as e:
        if 'BLACKWALL unsupported' not in str(e):raise
    else:raise Exception(n+' accepted')
    check(n,state()==old and g.AccessCount==count+1)
def w(offset,value):b.WriteDoubleWord(0x40008000+offset,value)
check('timer0-reset',t.Timer0Enabled and t.Timer0Control==t.Timer0Counter==t.Timer0Compare0==t.Timer0Compare1==0)
blocked('unconfigured-start',lambda:w(0x200,0x121))
blocked('other-channel',lambda:b.ReadDoubleWord(0x40008220))
blocked('other-global-bit',lambda:w(0x10,0xfffd))
blocked('other-interrupt-bit',lambda:w(0x60,4))
blocked('unknown-clock',lambda:w(0x200,0x220))
blocked('unknown-function',lambda:w(0x200,0x110))
blocked('unknown-trigger',lambda:w(0x210,0x200))
blocked('unknown-period',lambda:w(0x208,5))
w(0x200,0x120);w(0x210,0x100);w(0x208,6000);w(0x20c,0xffffffff);w(0x200,0x122)
check('source-config-clear-held',t.Timer0Control==0x122 and t.Timer0Counter==0 and not t.Timer0Running)

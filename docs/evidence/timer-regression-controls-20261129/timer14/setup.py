import json
from System import Console
m=monitor.Machine;b=m.SystemBus;g=m['sysbus.guard'];t=g.Timer14;checks=[]
def check(n,v):
    if not v:raise Exception(n+' state='+repr(state()))
    checks.append(n)
def state():return (t.Control,t.Counter,t.Compare0,t.Compare1,t.GlobalEnable,t.Enable,t.Status,t.Reads,t.Writes)
def blocked(n,fn):
    old=state();count=g.AccessCount
    try:fn()
    except Exception as e:
        if 'BLACKWALL unsupported' not in str(e):raise
    else:raise Exception(n+' accepted')
    check(n,state()==old and g.AccessCount==count+1)
check('source-reset',t.Control==t.Counter==t.Compare0==t.Compare1==t.Enable==t.Status==0 and t.GlobalEnable==0xffff)
blocked('unconfigured-enable',lambda:g.WriteDoubleWord(0x73c0,0xa11))
blocked('other-timer',lambda:g.ReadDoubleWord(0x7200))
blocked('other-global-domain',lambda:g.WriteDoubleWord(0x7010,0xfffe))
blocked('other-interrupt',lambda:g.WriteDoubleWord(0x7060,1))
blocked('unsupported-function',lambda:g.WriteDoubleWord(0x73c0,0xa40))
blocked('unsupported-clock',lambda:g.WriteDoubleWord(0x73c0,0x110))
blocked('trigger-config',lambda:g.WriteDoubleWord(0x73d0,0x100))
blocked('clear-alias-read',lambda:g.ReadDoubleWord(0x7068))
g.WriteDoubleWord(0x73c8,0xffffffff);g.WriteDoubleWord(0x73cc,0xffffffff);g.WriteDoubleWord(0x73c0,0xa13)
check('clear-held',t.Counter==0 and t.Control==0xa13)

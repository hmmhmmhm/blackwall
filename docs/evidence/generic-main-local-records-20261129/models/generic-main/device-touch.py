# Executed by the generic Renode runtime only for the explicitly selected scenario.
def run_device_touch(m, cpu, e, clr, TypeManager, time):
    device_touch = dict(attempted=False)
    try:
        from System import Func
        clr.AddReference(TypeManager.Instance.GetTypeByName('Antmicro.Renode.Peripherals.Miscellaneous.BlackwallRuntimeInputDelay').Assembly)
        from Antmicro.Renode.Peripherals.Miscellaneous import BlackwallRuntimeInputDelay
        g=m['sysbus.guard']; gpio=g.GpioInterrupts; uart=g.Uarts[0]
        pad=0x4001006c
        ready=(g.GpioConfig.Values.ContainsKey(pad) and int(g.GpioConfig.Values[pad])==0x53 and str(g.UartPowers[0].Phase)=='on' and bool(gpio.Pin27High))
        device_touch=dict(attempted=False, ready=bool(ready), tx_before=int(uart.DmaTx.Transfers.Count))
        if not ready: raise ValueError('Virtual touch or UART is not ready')
        if ready:
            before_pc=int(cpu.PC.RawValue); before_ticks=int(m.ElapsedVirtualTime.TimeElapsed.Ticks)
            accepted=bool(gpio.TrySetPin27(False,True))
            device_touch.update(attempted=True,accepted=accepted,pc_unchanged=int(cpu.PC.RawValue)==before_pc, start_ticks=before_ticks)
            if not accepted: raise ValueError('Virtual touch rejected')
            if accepted:
                def release(): return bool(gpio.TrySetPin27(True,True))
                def finish(): m.Pause(); return True
                pulse=BlackwallRuntimeInputDelay(m,1,Func[bool](release))
                stop=BlackwallRuntimeInputDelay(m,5,Func[bool](finish))
                e.StartAll(); deadline=time.time()+20
                while not m.IsPaused and not cpu.IsHalted and time.time()<deadline: time.sleep(0.01)
                e.PauseAll()
                device_touch.update(released=bool(pulse.Fired and pulse.Accepted),deadline_fired=bool(stop.Fired),tx_after=int(uart.DmaTx.Transfers.Count),requests=[''.join('%02x'%int(v) for v in t.Data) for t in list(uart.DmaTx.Transfers)[device_touch['tx_before']:]])
                if not pulse.Fired or not pulse.Accepted or not stop.Fired or cpu.IsHalted: raise ValueError('Touch pulse or deadline failed')
                from System import Array,Byte
                def crc(values):
                    value=0
                    for byte in values:
                        value ^= byte
                        for unused in range(8): value=(value>>1)^(0xa001 if value&1 else 0)
                    return value
                requests=[[int(x) for x in t.Data] for t in list(uart.DmaTx.Transfers)[device_touch['tx_before']:]]
                if len(requests)!=2: raise ValueError('Expected two UART touch requests')
                replies=[]
                for data in requests:
                    if len(data)<11 or data[0]!=1 or len(data)!=11+data[3]*256+data[4] or crc(data[:7])!=data[7]*256+data[8] or crc(data[9:-2])!=data[-2]*256+data[-1]: raise ValueError('Invalid UART request framing or CRC')
                    h=[1,data[1],data[2],0,1,0,0];a=crc(h);b=crc([10]);replies+=h+[a>>8,a&255,10,b>>8,b&255]
                before=int(uart.DmaTx.Transfers.Count); accepted=bool(uart.TryReceive(Array[Byte](replies),g.UartPowers[0].Phase=='on'))
                device_touch.update(reply_accepted=accepted,reply_bytes=''.join('%02x'%b for b in replies))
                if not accepted: raise ValueError('UART reply rejected')
                followup=BlackwallRuntimeInputDelay(m,100,Func[bool](finish));e.StartAll();deadline=time.time()+30
                while not m.IsPaused and not cpu.IsHalted and time.time()<deadline:time.sleep(0.01)
                e.PauseAll();device_touch.update(followup_timer=bool(followup.Fired),followup_requests=[''.join('%02x'%int(v) for v in t.Data) for t in list(uart.DmaTx.Transfers)[before:]])
                if not followup.Fired or cpu.IsHalted: raise ValueError('UART follow-up deadline failed')
                followups=[[int(x) for x in t.Data] for t in list(uart.DmaTx.Transfers)[before:]]
                matching=[]
                for data in followups:
                    if len(data)<11 or data[0]!=1 or len(data)!=11+data[3]*256+data[4] or crc(data[:7])!=data[7]*256+data[8] or crc(data[9:-2])!=data[-2]*256+data[-1]:raise ValueError('Invalid followup framing or CRC')
                    if data[6]==2 and data[9:-2]==[2,1,1,0,0,0,0,0]:matching.append(data)
                if len(matching)!=1:raise ValueError('Expected one UI schedule request')
                data=matching[0];h=[1,data[1],data[2],0,1,0,0];a=crc(h);b=crc([2]);reply=h+[a>>8,a&255,2,b>>8,b&255]
                accepted=bool(uart.TryReceive(Array[Byte](reply),g.UartPowers[0].Phase=='on'));device_touch['schedule_reply_accepted']=accepted
                device_touch['schedule_reply_bytes']=''.join('%02x'%byte for byte in reply)
                if not accepted:raise ValueError('Schedule reply rejected')
                mode=(int(g.McuClock.ModeWord)>>3)&3;device_touch['clock_mode']=mode
                if mode!=2 or int(cpu.PerformanceInMips)!=10:raise ValueError('Expected high-power cadence precondition')
                before_state=([int(cpu.GetRegister(n).RawValue) for n in range(16)],int(m.ElapsedVirtualTime.TimeElapsed.Ticks),int(cpu.ExecutedInstructions));cpu.PerformanceInMips=167
                after_state=([int(cpu.GetRegister(n).RawValue) for n in range(16)],int(m.ElapsedVirtualTime.TimeElapsed.Ticks),int(cpu.ExecutedInstructions));device_touch['cadence_registers_time_unchanged']=before_state==after_state
                if before_state!=after_state:raise ValueError('Cadence altered paused state')
                display_wait=BlackwallRuntimeInputDelay(m,500,Func[bool](finish));e.StartAll();deadline=time.time()+60
                while not m.IsPaused and not cpu.IsHalted and time.time()<deadline:time.sleep(0.01)
                e.PauseAll();device_touch.update(display_timer=bool(display_wait.Fired),display_captures=int(g.GpuCommandDevice.CompleteScreenCaptures),display_detail=bool(g.GpuCommandDevice.CompleteScreenHasDetail))
                if not display_wait.Fired or cpu.IsHalted: raise ValueError('Display observation deadline failed')
                if not device_touch['display_detail']: raise ValueError('No detailed frame observed')
    except Exception as touch_error:
        device_touch['error']=str(touch_error)
    return device_touch

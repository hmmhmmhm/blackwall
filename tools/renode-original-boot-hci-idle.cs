namespace Antmicro.Renode.Peripherals.Miscellaneous
{
    using System;
    using System.Collections.Generic;
    using System.Security.Cryptography;
    using Antmicro.Renode.Core;
    using Antmicro.Renode.Peripherals.CPU;

    public sealed class BlackwallOriginalBootHciIdle
    {
        public BlackwallOriginalBootHciIdle(IMachine machine,CortexM cpu,BlackwallG2StartupFixture guard,
            BlackwallStrictIom iom,Func<bool> lineage,string payloadSha)
        {
            this.machine=machine;
            this.cpu=cpu;
            this.iom=iom;
            this.lineage=lineage;
            this.payloadSha=payloadSha;
            this.guard=guard;
            reset=(BlackwallEm9305ResetHypothesis)guard.Em9305Reset;
            peer=reset.HciPeer;
            cpu.AddHook(0x54a40c,(c,pc)=> {
                if(Before!=null && After==null)After=Snapshot();
            });
        }

        public bool IsIdleSite => machine.SystemBus.TryGetCurrentCPU(out var current) && current==cpu
            && cpu.PC.RawValue==0x54a408;

        public bool TryRead(ulong address,uint pad,out uint value)
        {
            value=0;
            if(Before!=null || !IsIdleSite || address!=0x40010410 || pad!=0x93
                || cpu.VectorTableOffset!=0x438000 || cpu.GetRegister(8).RawValue!=address
                || cpu.GetRegister(14).RawValue!=0x54a409 || cpu.GetRegister(13).RawValue!=0x20048918
                || !reset.Released || reset.Held || peer.State!="Consumed" || !peer.CsKnown
                || !peer.CsHigh || peer.ReadyLevel!=0 || peer.Headers!=1 || peer.Payloads!=1
                || peer.PayloadBytes!=4 || peer.Frames!=1 || peer.Aborts!=0 || Pending()
                || !iom.SpiWordTransfer.Quiescent || !lineage())
                return false;

            var before=Snapshot();
            if((uint)before["length"]!=4 || (uint)before["direction"]!=1
                || (string)before["payload_sha256"]!=payloadSha || !reset.TryRead(address,pad,out value))
                return false;
            Before=before;
            return true;
        }

        private bool Pending() => guard.GpioInterrupts.Pending117 || iom.IRQ.IsSet
            || peer.RuntimeEventPending || peer.CommandsAccepted!=0;

        private Dictionary<string,object> Snapshot()
        {
            var bus=machine.SystemBus;
            var length=bus.ReadDoubleWord(0x20048938);
            var direction=bus.ReadDoubleWord(0x2004893c)&0xff;
            var destination=bus.ReadDoubleWord(0x20048944);
            var digest="";
            if(length==4 && destination>=0x20000000 && destination<=0x2037fffc)
            {
                using(var sha=SHA256.Create())
                    digest=BitConverter.ToString(sha.ComputeHash(bus.ReadBytes(destination,4,true))).Replace("-","").ToLowerInvariant();
            }
            return new Dictionary<string,object> {
                {"pc",cpu.PC.RawValue}, {"r0",cpu.GetRegister(0).RawValue}, {"r8",cpu.GetRegister(8).RawValue},
                {"sp",cpu.GetRegister(13).RawValue}, {"lr",cpu.GetRegister(14).RawValue}, {"vtor",cpu.VectorTableOffset},
                {"ticks",machine.ElapsedVirtualTime.TimeElapsed.Ticks}, {"instructions",cpu.ExecutedInstructions},
                {"samples",reset.Samples}, {"last_read_pc",reset.LastReadPc}, {"peer",peer.State},
                {"cs_known",peer.CsKnown}, {"cs_high",peer.CsHigh}, {"ready",peer.ReadyLevel},
                {"headers",peer.Headers}, {"payloads",peer.Payloads}, {"payload_bytes",peer.PayloadBytes},
                {"frames",peer.Frames}, {"aborts",peer.Aborts}, {"pending",Pending()},
                {"length",length}, {"direction",direction}, {"destination",destination}, {"payload_sha256",digest},
            };
        }

        public Dictionary<string,object> Before { get; private set; }
        public Dictionary<string,object> After { get; private set; }
        private readonly IMachine machine;
        private readonly CortexM cpu;
        private readonly BlackwallG2StartupFixture guard;
        private readonly BlackwallStrictIom iom;
        private readonly BlackwallEm9305ResetHypothesis reset;
        private readonly BlackwallEm9305EventPeer peer;
        private readonly Func<bool> lineage;
        private readonly string payloadSha;
    }
}

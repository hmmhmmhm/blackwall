namespace Antmicro.Renode.Peripherals.Miscellaneous
{
    using System;
    using System.Collections.Generic;
    using System.Security.Cryptography;
    using Antmicro.Renode.Core;
    using Antmicro.Renode.Peripherals.CPU;

    public sealed class BlackwallOriginalBootHciReplyIdle
    {
        public BlackwallOriginalBootHciReplyIdle(IMachine machine, CortexM cpu, BlackwallG2StartupFixture guard,
            BlackwallStrictIom iom, BlackwallOriginalBootHciReplyPayload payload, Func<bool> lineage, ulong afterPc)
        {
            this.machine = machine;
            this.cpu = cpu;
            this.guard = guard;
            this.iom = iom;
            this.payload = payload;
            this.lineage = lineage;
            reset = (BlackwallEm9305ResetHypothesis)guard.Em9305Reset;
            peer = reset.HciPeer;
            cpu.AddHook(afterPc, (c,pc) => {
                if(Before!=null && After==null) After=Snapshot();
            });
        }

        public bool TryRead(ulong address, uint pad, out uint value)
        {
            value = 0;
            if(Before!=null || address!=0x40010410 || pad!=0x93
                || !machine.SystemBus.TryGetCurrentCPU(out var current) || current!=cpu
                || cpu.PC.RawValue!=0x54a408 || cpu.VectorTableOffset!=0x438000
                || Register(0)!=0 || Register(4)!=0 || Register(8)!=address || Register(9)!=15
                || Register(5)!=0x2007713c || Register(6)!=0x20048964 || Register(7)!=0x2007713c
                || Register(13)!=0x200488d8 || Register(14)!=0x54a409
                || !reset.Released || reset.Held || peer.State!="Consumed" || !peer.CsKnown || !peer.CsHigh
                || peer.ReadyLevel!=0 || peer.Position!=15 || peer.CommandsAccepted!=1 || peer.Replies!=1
                || peer.Headers!=3 || peer.Payloads!=3 || peer.Frames!=3 || peer.PayloadBytes!=19
                || peer.Aborts!=0 || peer.RuntimeEventsConsumed!=0 || Pending() || !iom.SpiWordTransfer.Quiescent
                || payload.Received==null || reset.LastReadPc!=0x54a388
                || (uint)payload.Received["samples"]!=reset.Samples || !lineage()
                || Word(0x64)!=0x54a6c7 || Word(0x20)!=15 || (Word(0x24)&0xff)!=1
                || Word(8)!=0x20048968 || Word(0x2c)!=0x20048968
                || machine.SystemBus.ReadDoubleWord(0x20048964)!=15)
                return false;
            var before = Snapshot();
            if(!String.Equals((string)before["reply_sha256"],(string)payload.Received["reply_sha256"],StringComparison.Ordinal)
                || !reset.TryRead(address,pad,out value))
                return false;
            Before = before;
            return true;
        }

        private ulong Register(int index) => cpu.GetRegister(index).RawValue;
        private uint Word(ulong offset) => machine.SystemBus.ReadDoubleWord(0x200488d8+offset);
        private bool Pending() => guard.GpioInterrupts.Pending117 || iom.IRQ.IsSet || peer.RuntimeEventPending;

        private Dictionary<string,object> Snapshot()
        {
            string digest;
            using(var sha=SHA256.Create())
                digest=BitConverter.ToString(sha.ComputeHash(machine.SystemBus.ReadBytes(0x20048968,15,true)))
                    .Replace("-","").ToLowerInvariant();
            return new Dictionary<string,object> {
                {"pc",cpu.PC.RawValue}, {"r0",Register(0)}, {"r4",Register(4)}, {"r5",Register(5)},
                {"r6",Register(6)}, {"r7",Register(7)}, {"r8",Register(8)}, {"r9",Register(9)},
                {"sp",Register(13)}, {"lr",Register(14)}, {"vtor",cpu.VectorTableOffset}, {"caller",Word(0x64)},
                {"ticks",machine.ElapsedVirtualTime.TimeElapsed.Ticks}, {"instructions",cpu.ExecutedInstructions},
                {"samples",reset.Samples}, {"last_read_pc",reset.LastReadPc}, {"peer",peer.State},
                {"cs_known",peer.CsKnown}, {"cs_high",peer.CsHigh}, {"ready",peer.ReadyLevel}, {"position",peer.Position},
                {"headers",peer.Headers}, {"payloads",peer.Payloads}, {"frames",peer.Frames}, {"payload_bytes",peer.PayloadBytes},
                {"commands",peer.CommandsAccepted}, {"replies",peer.Replies}, {"aborts",peer.Aborts},
                {"runtime_events",peer.RuntimeEventsConsumed}, {"pending",Pending()},
                {"spi_quiescent",iom.SpiWordTransfer.Quiescent}, {"length",Word(0x20)},
                {"direction",Word(0x24)&0xff}, {"destination",Word(0x2c)},
                {"returned_length",machine.SystemBus.ReadDoubleWord(0x20048964)}, {"reply_sha256",digest},
            };
        }

        public Dictionary<string,object> Before { get; private set; }
        public Dictionary<string,object> After { get; private set; }
        private readonly IMachine machine;
        private readonly CortexM cpu;
        private readonly BlackwallG2StartupFixture guard;
        private readonly BlackwallStrictIom iom;
        private readonly BlackwallOriginalBootHciReplyPayload payload;
        private readonly BlackwallEm9305ResetHypothesis reset;
        private readonly BlackwallEm9305EventPeer peer;
        private readonly Func<bool> lineage;
    }
}

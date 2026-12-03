namespace Antmicro.Renode.Peripherals.Miscellaneous
{
    using System;
    using System.Collections.Generic;
    using System.Security.Cryptography;
    using Antmicro.Renode.Core;
    using Antmicro.Renode.Peripherals.CPU;

    public sealed class BlackwallOriginalBootHciVersionWriteReady
    {
        public BlackwallOriginalBootHciVersionWriteReady(IMachine machine, CortexM cpu, BlackwallG2StartupFixture guard,
            BlackwallStrictIom iom, BlackwallOriginalBootHciReplyIdle idle, Func<bool> lineage, string commandSha, ulong afterPc)
        {
            this.machine = machine;
            this.cpu = cpu;
            this.guard = guard;
            this.iom = iom;
            this.idle = idle;
            this.lineage = lineage;
            this.commandSha = commandSha;
            reset = (BlackwallEm9305ResetHypothesis)guard.Em9305Reset;
            peer = reset.HciPeer;
            cpu.AddHook(afterPc, (c,pc) => {
                if(Before!=null && After==null) After=Snapshot();
            });
        }

        public bool TryRead(ulong address, uint pad, out uint value)
        {
            value=0;
            if(Before!=null || address!=0x40010410 || pad!=0x93
                || !machine.SystemBus.TryGetCurrentCPU(out var current) || current!=cpu
                || cpu.PC.RawValue!=0x549fce || cpu.VectorTableOffset!=0x438000
                || Register(0)!=address || Register(4)!=0x2007713c || Register(5)!=0 || Register(8)!=9
                || Register(10)!=0x20048894 || Register(13)!=0x200485b8 || Register(14)!=0x549fb7
                || !reset.Released || reset.Held || !peer.HasVersionScenario || peer.State!="WriteHeaderReady"
                || !peer.CsKnown || peer.CsHigh || peer.ReadyLevel!=1 || peer.Position!=15 || peer.Headers!=3
                || peer.Payloads!=3 || peer.Frames!=3 || peer.PayloadBytes!=19 || peer.CommandsAccepted!=1
                || peer.WriteHeaders!=1 || peer.CommandBytes!=0 || peer.Replies!=1 || peer.Aborts!=0
                || peer.RuntimeEventsConsumed!=0 || Pending() || !iom.SpiWordTransfer.Quiescent
                || idle.After==null || (ulong)idle.After["r0"]!=0 || reset.LastReadPc!=0x54a408
                || (uint)idle.After["samples"]!=reset.Samples || !lineage()
                || Word(0x44)!=0x54a1a9 || Word(0x1ac)!=0x54a687 || Word(0x1cc)!=0x54ab05
                || (Word(4)&0xffff)!=0x42)
                return false;

            var before=Snapshot();
            if((string)before["command_sha256"]!=commandSha || !reset.TryRead(address,pad,out value))
                return false;
            Before=before;
            return true;
        }

        private ulong Register(int index) => cpu.GetRegister(index).RawValue;
        private uint Word(ulong offset) => machine.SystemBus.ReadDoubleWord(0x200485b8+offset);
        private bool Pending() => guard.GpioInterrupts.Pending117 || iom.IRQ.IsSet || peer.RuntimeEventPending;

        private Dictionary<string,object> Snapshot()
        {
            string digest;
            using(var sha=SHA256.Create())
                digest=BitConverter.ToString(sha.ComputeHash(machine.SystemBus.ReadBytes(0x20048894,9,true)))
                    .Replace("-","").ToLowerInvariant();
            return new Dictionary<string,object> {
                {"pc",cpu.PC.RawValue}, {"r0",Register(0)}, {"r4",Register(4)}, {"r5",Register(5)},
                {"length",Register(8)}, {"command",Register(10)}, {"sp",Register(13)}, {"lr",Register(14)},
                {"vtor",cpu.VectorTableOffset}, {"caller",Word(0x44)}, {"write_wrapper",Word(0x1ac)},
                {"version_caller",Word(0x1cc)}, {"header_request",Word(4)&0xffff},
                {"ticks",machine.ElapsedVirtualTime.TimeElapsed.Ticks}, {"instructions",cpu.ExecutedInstructions},
                {"samples",reset.Samples}, {"last_read_pc",reset.LastReadPc}, {"peer",peer.State},
                {"cs_known",peer.CsKnown}, {"cs_high",peer.CsHigh}, {"ready",peer.ReadyLevel}, {"position",peer.Position},
                {"headers",peer.Headers}, {"payloads",peer.Payloads}, {"frames",peer.Frames}, {"payload_bytes",peer.PayloadBytes},
                {"commands",peer.CommandsAccepted}, {"write_headers",peer.WriteHeaders}, {"command_bytes",peer.CommandBytes},
                {"replies",peer.Replies}, {"aborts",peer.Aborts}, {"runtime_events",peer.RuntimeEventsConsumed},
                {"pending",Pending()}, {"spi_quiescent",iom.SpiWordTransfer.Quiescent},
                {"version_scenario",peer.HasVersionScenario}, {"command_sha256",digest},
            };
        }

        public Dictionary<string,object> Before { get; private set; }
        public Dictionary<string,object> After { get; private set; }
        private readonly IMachine machine;
        private readonly CortexM cpu;
        private readonly BlackwallG2StartupFixture guard;
        private readonly BlackwallStrictIom iom;
        private readonly BlackwallOriginalBootHciReplyIdle idle;
        private readonly BlackwallEm9305ResetHypothesis reset;
        private readonly BlackwallEm9305EventPeer peer;
        private readonly Func<bool> lineage;
        private readonly string commandSha;
    }
}

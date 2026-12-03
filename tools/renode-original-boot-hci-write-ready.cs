namespace Antmicro.Renode.Peripherals.Miscellaneous
{
    using System;
    using System.Collections.Generic;
    using System.Security.Cryptography;
    using Antmicro.Renode.Core;
    using Antmicro.Renode.Peripherals.CPU;

    public sealed class BlackwallOriginalBootHciWriteReady
    {
        public BlackwallOriginalBootHciWriteReady(IMachine machine, CortexM cpu, BlackwallG2StartupFixture guard,
            BlackwallStrictIom iom, Func<bool> lineage, string commandSha, ulong afterLoadPc)
        {
            this.machine = machine;
            this.cpu = cpu;
            this.guard = guard;
            this.iom = iom;
            this.lineage = lineage;
            this.commandSha = commandSha;
            reset = (BlackwallEm9305ResetHypothesis)guard.Em9305Reset;
            peer = reset.HciPeer;
            cpu.AddHook(afterLoadPc, (c, pc) => {
                if(Before != null && After == null) After = Snapshot();
            });
        }

        public bool IsWriteReadySite => machine.SystemBus.TryGetCurrentCPU(out var current)
            && current == cpu && cpu.PC.RawValue == 0x549fce;

        public bool TryRead(ulong address, uint pad, out uint value)
        {
            value = 0;
            if(Before != null || !IsWriteReadySite || address != 0x40010410 || pad != 0x93
                || cpu.VectorTableOffset != 0x438000 || Register(0) != address
                || Register(5) != 0 || Register(8) != 9 || Register(10) != 0x20048978
                || Register(13) != 0x20048790 || Register(14) != 0x549fb7
                || !reset.Released || reset.Held || !peer.HasReadScenario || peer.State != "WriteHeaderReady"
                || !peer.CsKnown || peer.CsHigh || peer.ReadyLevel != 1
                || peer.Position != 4 || peer.Headers != 1 || peer.Payloads != 1 || peer.PayloadBytes != 4
                || peer.Frames != 1 || peer.WriteHeaders != 0 || peer.CommandBytes != 0 || peer.Aborts != 0
                || peer.Replies != 0 || Pending() || !iom.SpiWordTransfer.Quiescent || !lineage())
                return false;

            var before = Snapshot();
            if((string)before["command_sha256"] != commandSha || !reset.TryRead(address, pad, out value))
                return false;
            Before = before;
            return true;
        }

        private ulong Register(int index) => cpu.GetRegister(index).RawValue;
        private bool Pending() => guard.GpioInterrupts.Pending117 || iom.IRQ.IsSet
            || peer.RuntimeEventPending || peer.CommandsAccepted != 0;

        private Dictionary<string, object> Snapshot()
        {
            string digest;
            using(var sha = SHA256.Create())
                digest = BitConverter.ToString(sha.ComputeHash(machine.SystemBus.ReadBytes(0x20048978, 9, true)))
                    .Replace("-", "").ToLowerInvariant();
            return new Dictionary<string, object> {
                {"pc", cpu.PC.RawValue}, {"r0", Register(0)}, {"r5", Register(5)}, {"length", Register(8)},
                {"command", Register(10)}, {"sp", Register(13)}, {"lr", Register(14)},
                {"vtor", cpu.VectorTableOffset}, {"ticks", machine.ElapsedVirtualTime.TimeElapsed.Ticks},
                {"instructions", cpu.ExecutedInstructions}, {"samples", reset.Samples}, {"last_read_pc", reset.LastReadPc},
                {"peer", peer.State}, {"cs_known", peer.CsKnown}, {"cs_high", peer.CsHigh}, {"ready", peer.ReadyLevel},
                {"position", peer.Position}, {"headers", peer.Headers}, {"payloads", peer.Payloads},
                {"payload_bytes", peer.PayloadBytes}, {"frames", peer.Frames}, {"aborts", peer.Aborts},
                {"write_headers", peer.WriteHeaders}, {"command_bytes", peer.CommandBytes}, {"replies", peer.Replies},
                {"pending", Pending()}, {"command_sha256", digest},
            };
        }

        public Dictionary<string, object> Before { get; private set; }
        public Dictionary<string, object> After { get; private set; }
        private readonly IMachine machine;
        private readonly CortexM cpu;
        private readonly BlackwallG2StartupFixture guard;
        private readonly BlackwallStrictIom iom;
        private readonly BlackwallEm9305ResetHypothesis reset;
        private readonly BlackwallEm9305EventPeer peer;
        private readonly Func<bool> lineage;
        private readonly string commandSha;
    }
}

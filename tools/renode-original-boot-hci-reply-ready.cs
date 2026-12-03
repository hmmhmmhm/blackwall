namespace Antmicro.Renode.Peripherals.Miscellaneous
{
    using System;
    using System.Collections.Generic;
    using System.Security.Cryptography;
    using Antmicro.Renode.Core;
    using Antmicro.Renode.Peripherals.CPU;

    public sealed class BlackwallOriginalBootHciReplyReady
    {
        public BlackwallOriginalBootHciReplyReady(IMachine machine, CortexM cpu, BlackwallG2StartupFixture guard,
            BlackwallStrictIom iom, BlackwallOriginalBootHciWriteReady confirm, Func<bool> lineage,
            string commandSha, ulong afterPc)
        {
            this.machine = machine;
            this.cpu = cpu;
            this.guard = guard;
            this.iom = iom;
            this.confirm = confirm;
            this.lineage = lineage;
            this.commandSha = commandSha;
            reset = (BlackwallEm9305ResetHypothesis)guard.Em9305Reset;
            peer = reset.HciPeer;
            cpu.AddHook(afterPc, (c, pc) => {
                if(Before != null && After == null) After = Snapshot();
            });
        }

        public bool IsReplySite => machine.SystemBus.TryGetCurrentCPU(out var current)
            && current == cpu && cpu.PC.RawValue == 0x54a6a0;

        public bool TryRead(ulong address, uint pad, out uint value)
        {
            value = 0;
            if(Before != null || !IsReplySite || address != 0x40010410 || pad != 0x93
                || cpu.VectorTableOffset != 0x438000 || Register(0) != address || Register(4) != 0 || Register(9) != 0
                || Register(5) != 0x20048978 || Register(6) != 0x20048968 || Register(7) != 0x20048964
                || Register(8) != 0x2007713c || Register(13) != 0x20048940
                || !reset.Released || reset.Held || !peer.HasReadScenario || peer.State != "ReplyQueued"
                || !peer.CsKnown || !peer.CsHigh || peer.ReadyLevel != 1 || peer.CommandsAccepted != 1
                || peer.Headers != 2 || peer.Payloads != 2 || peer.Frames != 2 || peer.PayloadBytes != 4
                || peer.WriteHeaders != 1 || peer.CommandBytes != 9 || peer.Replies != 0 || peer.Aborts != 0
                || peer.RuntimeEventsConsumed != 0 || Pending() || !iom.SpiWordTransfer.Quiescent || !lineage()
                || confirm.Before == null || confirm.After == null || (ulong)confirm.After["r0"] != 1u << 21
                || (uint)confirm.Before["samples"] + 1 != reset.Samples
                || (uint)confirm.After["samples"] != reset.Samples || reset.LastReadPc != 0x549fdc)
                return false;
            var before = Snapshot();
            if((uint)before["caller"] != 0x54b113 || (uint)before["saved_length_ptr"] != 0x20048964
                || (string)before["command_sha256"] != commandSha || !(bool)before["accepted_command_matches"]
                || !reset.TryRead(address, pad, out value))
                return false;
            Before = before;
            return true;
        }

        private ulong Register(int index) => cpu.GetRegister(index).RawValue;

        private bool Pending() => guard.GpioInterrupts.Pending117 || iom.IRQ.IsSet || peer.RuntimeEventPending;

        private Dictionary<string, object> Snapshot()
        {
            var bus = machine.SystemBus;
            var command = bus.ReadBytes(0x20048978, 9, true);
            var commandHex = BitConverter.ToString(command).Replace("-", "").ToLowerInvariant();
            var transmit = peer.Transmitted;
            string digest;
            string txDigest;
            using(var sha = SHA256.Create())
            {
                digest = BitConverter.ToString(sha.ComputeHash(command)).Replace("-", "").ToLowerInvariant();
                txDigest = BitConverter.ToString(sha.ComputeHash(System.Text.Encoding.ASCII.GetBytes(transmit)))
                    .Replace("-", "").ToLowerInvariant();
            }
            return new Dictionary<string, object> {
                {"pc", cpu.PC.RawValue}, {"r0", Register(0)}, {"r4", Register(4)}, {"r5", Register(5)},
                {"r6", Register(6)}, {"r7", Register(7)}, {"r8", Register(8)}, {"r9", Register(9)},
                {"sp", Register(13)}, {"lr", Register(14)}, {"vtor", cpu.VectorTableOffset},
                {"caller", bus.ReadDoubleWord(0x2004895c)}, {"saved_length_ptr", bus.ReadDoubleWord(0x20048960)},
                {"ticks", machine.ElapsedVirtualTime.TimeElapsed.Ticks}, {"instructions", cpu.ExecutedInstructions},
                {"samples", reset.Samples}, {"last_read_pc", reset.LastReadPc}, {"peer", peer.State},
                {"cs_known", peer.CsKnown}, {"cs_high", peer.CsHigh}, {"ready", peer.ReadyLevel},
                {"headers", peer.Headers}, {"payloads", peer.Payloads}, {"frames", peer.Frames},
                {"payload_bytes", peer.PayloadBytes}, {"position", peer.Position}, {"aborts", peer.Aborts},
                {"write_headers", peer.WriteHeaders}, {"command_bytes", peer.CommandBytes},
                {"commands", peer.CommandsAccepted}, {"replies", peer.Replies}, {"pending", Pending()},
                {"runtime_events", peer.RuntimeEventsConsumed}, {"quiescent", iom.SpiWordTransfer.Quiescent},
                {"command_sha256", digest}, {"tx_hex_sha256", txDigest}, {"tx_bytes", transmit.Length / 2},
                {"accepted_command_matches", peer.CommandHex == commandHex && transmit.EndsWith(commandHex, StringComparison.Ordinal)},
            };
        }

        public Dictionary<string, object> Before { get; private set; }
        public Dictionary<string, object> After { get; private set; }
        private readonly IMachine machine;
        private readonly CortexM cpu;
        private readonly BlackwallG2StartupFixture guard;
        private readonly BlackwallStrictIom iom;
        private readonly BlackwallOriginalBootHciWriteReady confirm;
        private readonly BlackwallEm9305ResetHypothesis reset;
        private readonly BlackwallEm9305EventPeer peer;
        private readonly Func<bool> lineage;
        private readonly string commandSha;
    }
}

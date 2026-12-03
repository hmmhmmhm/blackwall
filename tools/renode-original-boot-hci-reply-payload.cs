namespace Antmicro.Renode.Peripherals.Miscellaneous
{
    using System;
    using System.Collections.Generic;
    using System.Security.Cryptography;
    using Antmicro.Renode.Core;
    using Antmicro.Renode.Peripherals.CPU;

    public sealed class BlackwallOriginalBootHciReplyPayload
    {
        public BlackwallOriginalBootHciReplyPayload(IMachine machine, CortexM cpu, BlackwallG2StartupFixture guard,
            BlackwallStrictIom iom, BlackwallOriginalBootHciReplyReady reply, Func<bool> lineage,
            string commandSha, ulong afterPc, ulong receivedPc)
        {
            this.machine = machine;
            this.cpu = cpu;
            this.guard = guard;
            spi = iom.SpiWordTransfer;
            this.iom = iom;
            this.reply = reply;
            this.lineage = lineage;
            this.commandSha = commandSha;
            reset = (BlackwallEm9305ResetHypothesis)guard.Em9305Reset;
            peer = reset.HciPeer;
            cpu.AddHook(afterPc, (c, pc) => {
                if(Before != null && After == null) After = Snapshot();
            });
            cpu.AddHook(receivedPc, (c, pc) => {
                if(After != null && Received == null && Register(0) == 0 && peer.State == "AwaitReplyRelease"
                    && Word(0x20) == 15 && (Word(0x24)&0xff) == 1 && Word(0x2c) == 0x20048968)
                {
                    Received = Snapshot();
                    Received["reply_sha256"] = Digest(0x20048968, 15);
                }
            });
        }

        public bool TryRead(ulong address, uint pad, out uint value)
        {
            value = 0;
            if(Before != null || address != 0x40010410 || pad != 0x93
                || !machine.SystemBus.TryGetCurrentCPU(out var current) || current != cpu
                || cpu.PC.RawValue != 0x54a388 || cpu.VectorTableOffset != 0x438000
                || Register(0) != 15 || Register(4) != 0 || Register(8) != address || Register(9) != 15
                || Register(5) != 0x2007713c || Register(6) != 0x20048964 || Register(7) != 0x2007713c
                || Register(10) != 0x200488e8 || Register(13) != 0x200488d8 || Register(14) != 0x57b35b
                || !reset.Released || reset.Held || peer.State != "ReplyPayloadReady" || !peer.CsKnown || peer.CsHigh
                || !peer.PayloadReady || peer.ReadyLevel != 1 || !peer.CanReceive(15) || peer.Position != 2
                || peer.CommandsAccepted != 1 || peer.Replies != 0 || peer.Headers != 3 || peer.Payloads != 2
                || peer.Frames != 2 || peer.PayloadBytes != 4 || peer.Aborts != 0 || peer.RuntimeEventsConsumed != 0
                || Pending() || !spi.Quiescent || spi.LastReceiveWord != 0x0fc0 || !lineage()
                || reply.Before == null || reply.After == null || (ulong)reply.After["r0"] != 1u << 21
                || (uint)reply.After["samples"] + 1 != reset.Samples || reset.LastReadPc != 0x54a264
                || Word(0x64) != 0x54a6c7 || (Word(0)&0xffff) != 0x0fc0 || (Word(4)&0xffff) != 0x81
                || Word(8) != 0x20048968 || Word(0x20) != 2 || (Word(0x24)&0xff) != 2
                || Word(0x28) != 0x200488dc || Word(0x2c) != 0x200488d8
                || Digest(0x20048978,9) != commandSha)
                return false;
            var before = Snapshot();
            if(!reset.TryRead(address,pad,out value)) return false;
            Before = before;
            return true;
        }

        private ulong Register(int index) => cpu.GetRegister(index).RawValue;
        private uint Word(ulong offset) => machine.SystemBus.ReadDoubleWord(0x200488d8 + offset);
        private bool Pending() => guard.GpioInterrupts.Pending117 || iom.IRQ.IsSet || peer.RuntimeEventPending;

        private string Digest(ulong address,int size)
        {
            using(var sha=SHA256.Create())
                return BitConverter.ToString(sha.ComputeHash(machine.SystemBus.ReadBytes(address,size,true)))
                    .Replace("-","").ToLowerInvariant();
        }

        private Dictionary<string,object> Snapshot()
        {
            return new Dictionary<string,object> {
                {"pc",cpu.PC.RawValue}, {"r0",Register(0)}, {"r4",Register(4)}, {"r5",Register(5)},
                {"r6",Register(6)}, {"r7",Register(7)}, {"r8",Register(8)}, {"r9",Register(9)}, {"r10",Register(10)},
                {"sp",Register(13)}, {"lr",Register(14)}, {"vtor",cpu.VectorTableOffset}, {"caller",Word(0x64)},
                {"ticks",machine.ElapsedVirtualTime.TimeElapsed.Ticks}, {"instructions",cpu.ExecutedInstructions},
                {"samples",reset.Samples}, {"last_read_pc",reset.LastReadPc}, {"peer",peer.State},
                {"cs_known",peer.CsKnown}, {"cs_high",peer.CsHigh}, {"pending",Pending()}, {"ready",peer.ReadyLevel},
                {"headers",peer.Headers}, {"payloads",peer.Payloads}, {"frames",peer.Frames},
                {"payload_bytes",peer.PayloadBytes}, {"position",peer.Position}, {"commands",peer.CommandsAccepted},
                {"replies",peer.Replies}, {"aborts",peer.Aborts}, {"runtime_events",peer.RuntimeEventsConsumed},
                {"header",Word(0)&0xffff}, {"tx_header",Word(4)&0xffff}, {"length",Word(0x20)},
                {"direction",Word(0x24)&0xff}, {"tx_buffer",Word(0x28)}, {"rx_buffer",Word(0x2c)},
                {"command_sha256",Digest(0x20048978,9)}, {"spi_word",spi.LastReceiveWord},
                {"spi_completed",spi.Completed}, {"spi_bytes",spi.BytesExchanged}, {"spi_quiescent",spi.Quiescent},
            };
        }

        public Dictionary<string,object> Before { get; private set; }
        public Dictionary<string,object> After { get; private set; }
        public Dictionary<string,object> Received { get; private set; }
        private readonly IMachine machine;
        private readonly CortexM cpu;
        private readonly BlackwallG2StartupFixture guard;
        private readonly BlackwallStrictIom iom;
        private readonly BlackwallSpiWordTransfer spi;
        private readonly BlackwallOriginalBootHciReplyReady reply;
        private readonly BlackwallEm9305ResetHypothesis reset;
        private readonly BlackwallEm9305EventPeer peer;
        private readonly Func<bool> lineage;
        private readonly string commandSha;
    }
}

namespace Antmicro.Renode.Peripherals.Miscellaneous
{
    using System.Collections.Generic;
    using Antmicro.Renode.Core;
    using Antmicro.Renode.Peripherals.CPU;

    public sealed class BlackwallOriginalBootHciHeaderObserver
    {
        public BlackwallOriginalBootHciHeaderObserver(IMachine machine, CortexM cpu, BlackwallG2StartupFixture guard)
        {
            var reset = (BlackwallEm9305ResetHypothesis)guard.Em9305Reset;
            guard.GpioOutput.OutputWritten += (pin,high) => {
                if(pin!=149) return;
                ChipSelectWrites++;
                if(ChipSelect.Count<64)
                    ChipSelect.Add(new ulong[] { machine.ElapsedVirtualTime.TimeElapsed.Ticks, cpu.PC.RawValue,
                        cpu.ExecutedInstructions, high ? 1u : 0u });
            };
            cpu.AddHook(0x54a264,(c,pc) => {
                ReadHits++;
                if(Before==null) Before=Capture(machine,cpu,guard,reset);
            });
            cpu.AddHook(0x54a268,(c,pc) => {
                ReturnHits++;
                if(After==null) After=Capture(machine,cpu,guard,reset);
            });
        }

        private Dictionary<string,object> Capture(IMachine machine, CortexM cpu,
            BlackwallG2StartupFixture guard, BlackwallEm9305ResetHypothesis reset)
        {
            var peer=reset.HciPeer;
            guard.GpioConfig.Values.TryGetValue(0x400101d4,out var configuration);
            return new Dictionary<string,object> {
                {"pc",cpu.PC.RawValue}, {"lr",cpu.GetRegister(14).RawValue}, {"sp",cpu.GetRegister(13).RawValue},
                {"vtor",cpu.VectorTableOffset}, {"r8",cpu.GetRegister(8).RawValue}, {"r0",cpu.GetRegister(0).RawValue},
                {"ticks",machine.ElapsedVirtualTime.TimeElapsed.Ticks}, {"instructions",cpu.ExecutedInstructions},
                {"pad117",configuration}, {"reset_phase",reset.Phase}, {"asserted_at",reset.AssertedAt},
                {"released_at",reset.ReleasedAt}, {"last_us",reset.LastMicroseconds}, {"samples",reset.Samples},
                {"last_read_pc",reset.LastReadPc}, {"held",reset.Held}, {"released",reset.Released},
                {"peer",peer.State}, {"cs_known",peer.CsKnown}, {"cs_high",peer.CsHigh}, {"ready",peer.ReadyLevel},
                {"headers",peer.Headers}, {"payloads",peer.Payloads}, {"frames",peer.Frames},
                {"position",peer.Position}, {"commands",peer.CommandsAccepted}, {"aborts",peer.Aborts},
                {"chip_select_writes",ChipSelectWrites},
            };
        }

        public int ReadHits { get; private set; }
        public int ReturnHits { get; private set; }
        public int ChipSelectWrites { get; private set; }
        public List<ulong[]> ChipSelect { get; } = new List<ulong[]>();
        public Dictionary<string,object> Before { get; private set; }
        public Dictionary<string,object> After { get; private set; }
    }
}

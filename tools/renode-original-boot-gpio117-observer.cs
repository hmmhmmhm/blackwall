namespace Antmicro.Renode.Peripherals.Miscellaneous
{
    using System.Collections.Generic;
    using Antmicro.Renode.Peripherals.CPU;

    public sealed class BlackwallOriginalBootGpio117Observer
    {
        public BlackwallOriginalBootGpio117Observer(CortexM cpu, BlackwallEm9305ResetHypothesis reset)
        {
            cpu.AddHook(0x54a52c, (c, pc) => {
                if(Matches(cpu) && Asserted == null) Asserted = Capture(cpu, reset);
            });
            cpu.AddHook(0x54a53a, (c, pc) => {
                if(Matches(cpu) && Released == null) Released = Capture(cpu, reset);
            });
            cpu.AddHook(0x54a54c, (c, pc) => {
                if(!Matches(cpu)) return;
                FallReads++;
                Sample(cpu, reset, FallPhases);
            });
            cpu.AddHook(0x54a574, (c, pc) => {
                if(!Matches(cpu)) return;
                RiseReads++;
                Sample(cpu, reset, RisePhases);
            });
        }

        private static bool Matches(CortexM cpu)
        {
            return cpu.VectorTableOffset == 0x438000 && cpu.GetRegister(13).RawValue == 0x20048980;
        }

        private static void Sample(CortexM cpu, BlackwallEm9305ResetHypothesis reset,
            Dictionary<string, Dictionary<string,long>> phases)
        {
            if(!phases.ContainsKey(reset.Phase)) phases.Add(reset.Phase, Capture(cpu, reset));
        }

        private static Dictionary<string,long> Capture(CortexM cpu, BlackwallEm9305ResetHypothesis reset)
        {
            return new Dictionary<string,long> {
                {"pc", (long)cpu.PC.RawValue}, {"lr", (long)cpu.GetRegister(14).RawValue},
                {"sp", (long)cpu.GetRegister(13).RawValue}, {"vtor", cpu.VectorTableOffset},
                {"r0", (long)cpu.GetRegister(0).RawValue}, {"r6", (long)cpu.GetRegister(6).RawValue},
                {"held", reset.Held ? 1 : 0}, {"released", reset.Released ? 1 : 0},
                {"asserted_at", (long)reset.AssertedAt}, {"released_at", (long)reset.ReleasedAt},
                {"last_us", (long)reset.LastMicroseconds}, {"writes", reset.ResetWrites},
                {"samples", reset.Samples}, {"last_pc", reset.LastReadPc},
            };
        }

        public Dictionary<string,long> Asserted { get; private set; }
        public Dictionary<string,long> Released { get; private set; }
        public int FallReads { get; private set; }
        public int RiseReads { get; private set; }
        public Dictionary<string,Dictionary<string,long>> FallPhases { get; } = new Dictionary<string,Dictionary<string,long>>();
        public Dictionary<string,Dictionary<string,long>> RisePhases { get; } = new Dictionary<string,Dictionary<string,long>>();
    }
}

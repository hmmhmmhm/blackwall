namespace Antmicro.Renode.Peripherals.Miscellaneous
{
    using System;
    using System.Collections.Generic;
    using Antmicro.Renode.Peripherals.CPU;

    // Opt-in role-input hypothesis. The caller is the existing RD4 double-word path.
    public sealed class BlackwallOriginalBootGpio156
    {
        public BlackwallOriginalBootGpio156(uint readPc, uint callerLr, Func<bool> originalBootObserved)
        {
            this.readPc = readPc;
            this.callerLr = callerLr;
            this.originalBootObserved = originalBootObserved;
        }

        public bool TryRead(CortexM cpu, bool configured, int reads, out uint value)
        {
            value = 0;
            var pc = (uint)cpu.PC.RawValue;
            var lr = (uint)cpu.GetRegister(14).RawValue;
            var pin = (uint)cpu.GetRegister(0).RawValue;
            var address = (uint)cpu.GetRegister(1).RawValue;
            var bank = (uint)cpu.GetRegister(3).RawValue;
            var vtor = cpu.VectorTableOffset;
            if(!Matches(pc, lr, pin, address, bank, vtor, configured, reads)
                || !originalBootObserved()) return false;

            var output = (uint)cpu.GetRegister(2).RawValue;
            Samples.Add(new uint[] { pc, lr, pin, address, bank, vtor, output, 0x93, value });
            return true;
        }

        public bool Matches(uint pc, uint lr, uint pin, uint address, uint bank, uint vtor,
            bool configured, int reads)
        {
            return pc == readPc && lr == callerLr && pin == 156 && address == 0x40010414
                && bank == 4 && vtor == 0x438000 && configured && reads >= 0 && reads < 5;
        }

        public List<uint[]> Samples { get; } = new List<uint[]>();
        private readonly uint readPc;
        private readonly uint callerLr;
        private readonly Func<bool> originalBootObserved;
    }
}

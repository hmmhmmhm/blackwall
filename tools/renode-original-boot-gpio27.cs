namespace Antmicro.Renode.Peripherals.Miscellaneous
{
    using System;
    using Antmicro.Renode.Core;
    using Antmicro.Renode.Peripherals.CPU;

    public sealed class BlackwallOriginalBootGpio27
    {
        public BlackwallOriginalBootGpio27(IMachine machine, Func<bool> hasLineage)
        {
            this.machine = machine;
            this.hasLineage = hasLineage;
        }

        public bool TrySample(CortexM cpu, bool configured, BlackwallGpioInterruptIdle source,
            BlackwallGpioRoleInput input, out uint value)
        {
            value = 0;
            var pc = (uint)cpu.PC.RawValue;
            var lr = (uint)cpu.GetRegister(14).RawValue;
            var pin = (uint)cpu.GetRegister(0).RawValue;
            var address = (uint)cpu.GetRegister(1).RawValue;
            var output = (uint)cpu.GetRegister(2).RawValue;
            var bank = (uint)cpu.GetRegister(3).RawValue;
            var sp = (uint)cpu.GetRegister(13).RawValue;
            var vtor = cpu.VectorTableOffset;
            if(!Matches(pc, lr, pin, address, bank, output, sp, vtor, configured, input.TouchReads,
                source.RuntimePin27 && source.Pin27High && source.FallingEdges == 0) || !hasLineage())
                return false;

            var startupLr = machine.SystemBus.ReadDoubleWord(sp + 12);
            if(startupLr != 0x52f0c3 || !input.TryRuntimeTouchSample(pin, input.ReadPc, configured, source, out value))
                return false;

            Sample = new uint[] { pc, lr, pin, address, bank, output, sp, vtor, startupLr, 0x53, value,
                (uint)input.TouchReads, (uint)source.FallingEdges };
            return true;
        }

        public bool Matches(uint pc, uint lr, uint pin, uint address, uint bank, uint output, uint sp,
            uint vtor, bool configured, int reads, bool idleHigh)
        {
            return Sample == null && pc == 0x48a7a4 && lr == 0x5574d1 && pin == 27
                && address == 0x40010404 && bank == 0 && output == sp && (sp & 3) == 0
                && sp >= 0x20000000 && sp <= 0x2037fff0 && vtor == 0x438000
                && configured && reads == 0 && idleHigh;
        }

        public uint[] Sample { get; private set; }
        private readonly IMachine machine;
        private readonly Func<bool> hasLineage;
    }
}

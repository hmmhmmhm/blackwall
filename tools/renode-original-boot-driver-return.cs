namespace Antmicro.Renode.Peripherals.Miscellaneous
{
    using System.Collections.Generic;
    using Antmicro.Renode.Core;
    using Antmicro.Renode.Peripherals.CPU;

    public sealed class BlackwallOriginalBootDriverReturn
    {
        public BlackwallOriginalBootDriverReturn(IMachine machine, CortexM cpu, BlackwallStrictIom iom)
        {
            this.machine=machine;
            this.cpu=cpu;
            this.iom=iom;
            foreach(var address in new ulong[] {
                0x549f08, 0x54ae28, 0x54ae2a, 0x549f0e, 0x4c96a8, 0x4c96ae,
                0x4c96be, 0x4c96c2, 0x4c96ce, 0x4c96dc, 0x4c96ea,
                0x4c96f2, 0x4c9704, 0x4c9706 })
                cpu.AddHook(address,(c,pc)=>Observe(pc));
        }

        private void Observe(ulong pc)
        {
            // A hit before the established version transaction cannot begin an observation.
            if(Rows.Count==0 && pc!=0x549f08)
                return;
            if(Rows.Count==16)
            {
                Dropped++;
                if(pc==0x4c9706) cpu.IsHalted=true;
                return;
            }
            var sp=Register(13);
            var bus=machine.SystemBus;
            var caller=pc==0x549f08 && sp==0x200489b8 ? bus.ReadDoubleWord(sp+0x34) : 0;
            Rows.Add(new ulong[] {
                pc, cpu.ExecutedInstructions, (ulong)machine.ElapsedVirtualTime.TimeElapsed.Ticks,
                cpu.VectorTableOffset, sp, Register(14), Register(0), Register(1), Register(4), caller,
                bus.ReadByte(0x2007839f), bus.ReadDoubleWord(0x200774b0), bus.ReadDoubleWord(0x200774ac),
                bus.ReadByte(0x20078462), (ulong)iom.RetentionSnapshotReads,
                cpu.IsHalted ? 1u : 0u,
            });
            if(pc==0x4c9706) cpu.IsHalted=true;
        }

        private ulong Register(int index) => cpu.GetRegister(index).RawValue;
        public List<ulong[]> Rows { get; } = new List<ulong[]>();
        public int Dropped { get; private set; }
        private readonly IMachine machine;
        private readonly CortexM cpu;
        private readonly BlackwallStrictIom iom;
    }
}

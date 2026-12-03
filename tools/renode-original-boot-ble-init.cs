namespace Antmicro.Renode.Peripherals.Miscellaneous
{
    using System.Collections.Generic;
    using Antmicro.Renode.Core;
    using Antmicro.Renode.Peripherals.CPU;

    public sealed class BlackwallOriginalBootBleInit
    {
        public BlackwallOriginalBootBleInit(IMachine machine, CortexM cpu, BlackwallG2StartupFixture guard)
        {
            this.machine=machine;
            this.cpu=cpu;
            this.guard=guard;
            foreach(var address in new ulong[] {
                0x4c9706, 0x54b3e6, 0x4c970a, 0x54bd9e, 0x54bda2, 0x54be02,
                0x4c9714, 0x4c9722, 0x4c9732, 0x4c9750, 0x4c9774,
                0x4c97bc, 0x4c97c0, 0x4c93de, 0x4c93c8, 0x4c97ce, 0x4c97d2, 0x4cc678 })
                cpu.AddHook(address,(c,pc)=>Observe(pc));
        }

        private void Observe(ulong pc)
        {
            if(Rows.Count==0 && pc!=0x4c9706) return;
            if((pc==0x4c93de && Reg(14)!=0x4c97c9) || (pc==0x4c93c8 && Reg(14)!=0x4c97cf)) return;
            var stop=pc==0x4cc678 || pc==0x4c9732;
            if(Rows.Count>=24)
            {
                Dropped++;
                if(stop) cpu.IsHalted=true;
                return;
            }
            var sp=Reg(13);
            Rows.Add(new ulong[] {
                pc,cpu.ExecutedInstructions,(ulong)machine.ElapsedVirtualTime.TimeElapsed.Ticks,
                cpu.VectorTableOffset,sp,Reg(14),Reg(0),Reg(1),Reg(2),Reg(4),
                pc==0x4c9706 && sp==0x200489f0 ? Word(sp+0x5c) : 0,
                Word(0x20077d4c),Word(0x20077d40),Word(0x20078462)&0xff,
                Word(0x20076cbc),Word(0x20076cc0),Word(0x20076cc4),Word(0x20076cc8),
                Word(0x20076ccc),Word(0x20076cd0),Word(0x2006a4dc),Word(0x2006a85c),
                guard.GpioInterrupts.EnableWords[3],cpu.IsHalted ? 1u : 0u,
            });
            if(stop) cpu.IsHalted=true;
        }

        private ulong Reg(int index) => cpu.GetRegister(index).RawValue;
        private uint Word(ulong address) => machine.SystemBus.ReadDoubleWord(address);
        public List<ulong[]> Rows { get; } = new List<ulong[]>();
        public int Dropped { get; private set; }
        private readonly IMachine machine;
        private readonly CortexM cpu;
        private readonly BlackwallG2StartupFixture guard;
    }
}

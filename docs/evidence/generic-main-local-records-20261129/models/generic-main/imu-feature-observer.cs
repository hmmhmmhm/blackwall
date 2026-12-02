namespace Antmicro.Renode.Peripherals.Miscellaneous
{
    using Antmicro.Renode.Core;
    using Antmicro.Renode.Peripherals.CPU;
    using System;
    public sealed class BlackwallImuFeatureObserver
    {
        public BlackwallImuFeatureObserver(IMachine machine, CortexM cpu, uint pc)
        {
            cpu.AddHook(pc, (c,a) => {
                uint dest=(uint)cpu.GetRegister(1).RawValue;
                uint length=(uint)cpu.GetRegister(2).RawValue;
                uint pointer=(uint)cpu.GetRegister(3).RawValue;
                if(dest!=0x1600 || length!=375) return;
                Matches++;
                if(Data!=null) return;
                if(pointer<0x20000000 || pointer>0x20380000-375) { Error="buffer outside mapped SRAM"; return; }
                try { Address=pointer; Data=machine.SystemBus.ReadBytes(pointer,375,true); }
                catch(Exception e) { Error=e.Message; }
            });
        }
        public byte[] Data { get; private set; }
        public uint Address { get; private set; }
        public int Matches { get; private set; }
        public string Error { get; private set; } = "";
    }
}

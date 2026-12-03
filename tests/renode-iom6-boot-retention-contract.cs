namespace Antmicro.Renode.Peripherals.Miscellaneous
{
    using System;
    using System.Collections.Generic;
    using Antmicro.Renode.Core;
    using Antmicro.Renode.Peripherals.CPU;

    public sealed class BlackwallIom6BootRetentionContractTest
    {
        public void Attach(IMachine machine)
        {
            var cpu = (CortexM)machine["sysbus.cpu"];
            var iom = (BlackwallStrictIom)machine["sysbus.iom6"];
            var bus = machine.SystemBus;
            const uint pc = 0x57ab2a, baseAddress = 0x40056000, address = baseAddress + 0x234;
            const uint handle = 0x20001000;
            Action<string,int,Action> reject = (name,width,read) => {
                var accesses = iom.AccessCount;
                var reads = iom.RetentionSnapshotReads;
                var previousEpoch = iom.LastRetentionEpoch;
                try
                {
                    read();
                    throw new InvalidOperationException(name + " accepted");
                }
                catch(Exception error) when(error.Message.Contains("Blackwall unsupported IOM access"))
                {
                    if(iom.AccessCount != accesses + 1 || iom.LastWidth != width || iom.LastAddress != address
                        || iom.RetentionSnapshotReads != reads || iom.LastRetentionEpoch != previousEpoch)
                        throw new InvalidOperationException(name + " changed retention budget");
                    Checks.Add(name);
                }
            };
            Action read32 = () => bus.ReadDoubleWord(address);
            reject("powered-off", 4, read32);
            if(!iom.Power.TryWrite(0x80, true) || iom.Power.ReadStatus() != 0x80)
                throw new InvalidOperationException("Synthetic power setup failed");
            Action<uint,uint> write = (offset,value) => bus.WriteDoubleWord(baseAddress + offset, value);
            write(0x228, 2);
            write(0x238, 64);
            write(0x210, 2);
            write(0x118, 0x1201);
            write(0x280, 0);
            write(0x11c, 1);
            write(0x11c, 0x20);
            bus.WriteDoubleWord(handle + 4, 6);
            reject("host", 4, read32);
            cpu.VectorTableOffset = 0x438000;
            cpu.PC = pc;
            cpu.AddHook(pc, (c,a) => {
                try
                {
                    cpu.SetRegister(1, baseAddress);
                    cpu.SetRegister(4, handle);
                    cpu.PC = pc + 2;
                    reject("wrong-pc", 4, read32);
                    cpu.PC = pc;
                    cpu.SetRegister(4, handle + 1);
                    reject("unaligned-handle", 4, read32);
                    cpu.SetRegister(4, handle);
                    bus.WriteDoubleWord(handle + 4, 5);
                    reject("wrong-handle-module", 4, read32);
                    bus.WriteDoubleWord(handle + 4, 6);
                    write(0x118, 0x1200);
                    reject("wrong-clock", 4, read32);
                    write(0x118, 0x1201);
                    write(0x228, 0);
                    reject("wrong-cq-config", 4, read32);
                    write(0x228, 2);
                    reject("byte-width", 1, () => bus.ReadByte(address));
                    reject("halfword-width", 2, () => bus.ReadWord(address));
                    reject("quadword-width", 8, () => bus.ReadQuadWord(address));
                    var firstEpoch = iom.RetentionEpoch;
                    if(bus.ReadDoubleWord(address) != 0x8c40 || iom.RetentionSnapshotReads != 1
                        || iom.LastRetentionEpoch != firstEpoch || iom.CommandQueue.InputLevels != -1)
                        throw new InvalidOperationException("Initial retention response differs");
                    Checks.Add("first-copy");
                    reject("same-epoch", 4, read32);
                    write(0x11c, 0x20);
                    reject("duplicate-disable", 4, read32);
                    write(0x11c, 1);
                    write(0x11c, 0x20);
                    if(iom.RetentionEpoch != firstEpoch + 1 || bus.ReadDoubleWord(address) != 0x8c40
                        || iom.RetentionSnapshotReads != 2 || iom.LastRetentionEpoch != iom.RetentionEpoch
                        || iom.CommandQueue.InputLevels != -1)
                        throw new InvalidOperationException("New real disable epoch response differs");
                    Checks.Add("new-disable-epoch");
                    reject("second-epoch-exhausted", 4, read32);
                }
                catch(Exception error)
                {
                    Error = error.ToString();
                }
                finally
                {
                    cpu.IsHalted = true;
                    Finished = true;
                }
            });
        }

        public bool Finished { get; private set; }
        public string Error { get; private set; }
        public List<string> Checks { get; } = new List<string>();
    }
}

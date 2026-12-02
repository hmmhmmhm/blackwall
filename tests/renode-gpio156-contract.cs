namespace Antmicro.Renode.Peripherals.Miscellaneous
{
    using System;
    using System.Collections.Generic;
    using Antmicro.Renode.Core;
    using Antmicro.Renode.Peripherals.CPU;

    // A synthetic CPU hook drives the actual stock bus and GPIO adapter without firmware.
    public sealed class BlackwallGpio156ContractTest
    {
        public void Attach(IMachine machine)
        {
            var cpu = (CortexM)machine["sysbus.cpu"];
            var guard = (BlackwallG2StartupFixture)machine["sysbus.guard"];
            var bus = machine.SystemBus;
            var input = guard.GpioRoleInput;
            const uint pc = 0x49668c, lr = 0x465ac5, address = 0x40010414, config = 0x40010270;
            var lineage = false;
            var comparison = new BlackwallOriginalBootGpio156(pc, lr, () => lineage);
            input.RoleComparison = comparison;
            cpu.VectorTableOffset = 0x438000;
            cpu.PC = pc;
            cpu.AddHook(pc, (c, a) => {
                try
                {
                    Action<string, int, Action> reject = (name, width, read) => {
                        var count = guard.AccessCount;
                        var reads = input.Reads;
                        var samples = comparison.Samples.Count;
                        var lastPin = input.LastContextPin;
                        try
                        {
                            read();
                            throw new InvalidOperationException(name + " was accepted");
                        }
                        catch(Exception error) when (error.Message.Contains("BLACKWALL unsupported"))
                        {
                            if(guard.AccessCount != count + 1 || guard.LastWidth != width
                                || guard.LastAddress != address || input.Reads != reads
                                || comparison.Samples.Count != samples || (width != 4 && input.LastContextPin != lastPin))
                                throw new InvalidOperationException(name + " changed an unrelated observation");
                            Checks.Add(name);
                        }
                    };
                    Action read32 = () => bus.ReadDoubleWord(address);
                    cpu.SetRegister(0, 156u);
                    cpu.SetRegister(1, address);
                    cpu.SetRegister(2, 0x20000100u);
                    cpu.SetRegister(3, 4u);
                    cpu.SetRegister(14, lr);
                    guard.GpioConfig.Values[config] = 0x93;
                    reject("missing-original-boot", 4, read32);
                    lineage = true;
                    cpu.SetRegister(14, lr + 2);
                    reject("wrong-caller", 4, read32);
                    cpu.SetRegister(14, lr);
                    cpu.SetRegister(0, 155u);
                    reject("wrong-pin", 4, read32);
                    cpu.SetRegister(0, 156u);
                    guard.GpioConfig.Values[config] = 0x53;
                    reject("wrong-config", 4, read32);
                    guard.GpioConfig.Values[config] = 0x93;
                    cpu.SetRegister(0, 154u);
                    reject("byte-width", 1, () => bus.ReadByte(address));
                    reject("halfword-width", 2, () => bus.ReadWord(address));
                    reject("quadword-width", 8, () => bus.ReadQuadWord(address));
                    cpu.SetRegister(0, 156u);
                    for(var index = 1; index <= 5; index++)
                    {
                        if(bus.ReadDoubleWord(address) != 0 || input.Reads != index || comparison.Samples.Count != index)
                            throw new InvalidOperationException("Accepted GPIO156 budget differs");
                        Checks.Add("accepted-low-" + index);
                    }
                    reject("exhausted-budget", 4, read32);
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

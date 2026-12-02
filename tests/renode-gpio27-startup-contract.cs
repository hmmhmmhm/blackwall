namespace Antmicro.Renode.Peripherals.Miscellaneous
{
    using System;
    using System.Collections.Generic;
    using Antmicro.Renode.Core;
    using Antmicro.Renode.Peripherals.CPU;

    public sealed class BlackwallGpio27StartupContractTest
    {
        public void Attach(IMachine machine)
        {
            var cpu = (CortexM)machine["sysbus.cpu"];
            var guard = (BlackwallG2StartupFixture)machine["sysbus.guard"];
            var bus = machine.SystemBus;
            var input = guard.GpioRoleInput;
            var source = guard.GpioInterrupts;
            const uint pc = 0x48a7a4, lr = 0x5574d1, startupLr = 0x52f0c3;
            const uint address = 0x40010404, pad = 0x4001006c, sp = 0x20000100;
            var lineage = false;
            var comparison = new BlackwallOriginalBootGpio27(machine, () => lineage);
            cpu.VectorTableOffset = 0x438000;
            cpu.PC = pc;
            cpu.AddHook(pc, (c, a) => {
                try
                {
                    Action<string, int, Action> reject = (name, width, read) => {
                        var count = guard.AccessCount;
                        var reads = input.TouchReads;
                        var sample = comparison.Sample;
                        try
                        {
                            read();
                            throw new InvalidOperationException(name + " was accepted");
                        }
                        catch(Exception error) when (error.Message.Contains("BLACKWALL unsupported"))
                        {
                            if(guard.AccessCount != count + 1 || guard.LastAddress != address
                                || guard.LastWidth != width || input.TouchReads != reads
                                || comparison.Sample != sample || input.Reads != 0)
                                throw new InvalidOperationException(name + " changed an unrelated observation");
                            Checks.Add(name);
                        }
                    };
                    Action read32 = () => bus.ReadDoubleWord(address);
                    cpu.SetRegister(0, 27u);
                    cpu.SetRegister(1, address);
                    cpu.SetRegister(2, sp);
                    cpu.SetRegister(3, 0u);
                    cpu.SetRegister(13, sp);
                    cpu.SetRegister(14, lr);
                    bus.WriteDoubleWord(sp + 12, startupLr);
                    guard.GpioConfig.Values[pad] = 0x53;
                    reject("default", 4, read32);
                    input.StartupTouchComparison = comparison;
                    reject("missing-lineage", 4, read32);
                    lineage = true;
                    cpu.PC = pc + 2;
                    reject("wrong-pc", 4, read32);
                    cpu.PC = pc;
                    cpu.SetRegister(14, lr + 2);
                    reject("wrong-caller", 4, read32);
                    cpu.SetRegister(14, lr);
                    cpu.SetRegister(0, 26u);
                    reject("wrong-pin", 4, read32);
                    cpu.SetRegister(0, 27u);
                    cpu.SetRegister(1, address + 4);
                    reject("wrong-address-register", 4, read32);
                    cpu.SetRegister(1, address);
                    cpu.VectorTableOffset = 0x410000;
                    reject("wrong-vtor", 4, read32);
                    cpu.VectorTableOffset = 0x438000;
                    cpu.SetRegister(2, sp + 4);
                    reject("wrong-output-pointer", 4, read32);
                    cpu.SetRegister(2, sp);
                    bus.WriteDoubleWord(sp + 12, startupLr + 2);
                    reject("wrong-startup-caller", 4, read32);
                    bus.WriteDoubleWord(sp + 12, startupLr);
                    guard.GpioConfig.Values[pad] = 0x93;
                    reject("wrong-pad", 4, read32);
                    guard.GpioConfig.Values[pad] = 0x53;
                    reject("byte-width", 1, () => bus.ReadByte(address));
                    reject("halfword-width", 2, () => bus.ReadWord(address));
                    reject("quadword-width", 8, () => bus.ReadQuadWord(address));

                    if(bus.ReadDoubleWord(address) != 0x08000000 || input.TouchReads != 1
                        || input.TouchReadBudget != 2 || input.Reads != 0
                        || comparison.Sample == null || source.FallingEdges != 0)
                        throw new InvalidOperationException("Startup HIGH response differs");
                    Checks.Add("one-startup-high");
                    reject("repeat-startup", 4, read32);
                    cpu.PC = input.ReadPc;
                    if(!source.TrySetPin27(false, true) || source.FallingEdges != 1
                        || bus.ReadDoubleWord(address) != 0 || input.TouchReads != 2 || input.Reads != 0)
                        throw new InvalidOperationException("Existing runtime falling-edge behavior changed");
                    Checks.Add("existing-runtime-low");
                    reject("original-budget-exhausted", 4, read32);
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

namespace Antmicro.Renode.Peripherals.Miscellaneous
{
    using System;
    using System.Collections.Generic;
    using Antmicro.Renode.Core;
    using Antmicro.Renode.Peripherals.CPU;

    public sealed class BlackwallGpio117ResetContractTest
    {
        public void Attach(IMachine machine)
        {
            var cpu = (CortexM)machine["sysbus.cpu"];
            var guard = (BlackwallG2StartupFixture)machine["sysbus.guard"];
            var reset = (BlackwallEm9305ResetHypothesis)guard.Em9305Reset;
            var bus = machine.SystemBus;
            const uint pc = 0x54a54a, address = 0x40010410, pad = 0x400101d4, high = 1u << 21;
            cpu.VectorTableOffset = 0x438000;
            cpu.PC = pc;
            cpu.AddHook(pc, (c,a) => {
                try
                {
                    Action<string,int,Action> reject = (name,width,read) => {
                        var accesses = guard.AccessCount;
                        var samples = reset.Samples;
                        try
                        {
                            read();
                            throw new InvalidOperationException(name + " accepted");
                        }
                        catch(Exception error) when(error.Message.Contains("BLACKWALL unsupported"))
                        {
                            Check(name, guard.AccessCount == accesses + 1 && guard.LastWidth == width
                                && guard.LastAddress == address && reset.Samples == samples);
                        }
                    };
                    Action read32 = () => bus.ReadDoubleWord(address);
                    cpu.SetRegister(6, address);
                    guard.GpioConfig.Values[pad] = 0x2093;
                    reject("unreleased", 4, read32);
                    cpu.PC = pc + 2;
                    reject("wrong-pc", 4, read32);
                    cpu.PC = pc;
                    cpu.SetRegister(6, address + 4);
                    reject("wrong-r6", 4, read32);
                    cpu.SetRegister(6, address);
                    guard.GpioConfig.Values[pad] = 0x53;
                    reject("wrong-pad", 4, read32);
                    guard.GpioConfig.Values[pad] = 0x2093;
                    reject("byte", 1, () => bus.ReadByte(address));
                    reject("halfword", 2, () => bus.ReadWord(address));
                    reject("quadword", 8, () => bus.ReadQuadWord(address));

                    reset.SetReset(false, 100);
                    reset.SetReset(true, 100);
                    Check("too-short", !reset.TrySample(101, 0x2093, out _) && reset.Samples == 0);
                    reset.SetReset(false, 101);
                    reset.SetReset(true, 102);
                    Check("pullup-high", reset.TrySample(102, 0x2093, out var value) && value == high);
                    for(var repeat = 0; repeat < 8; repeat++)
                    {
                        if(!reset.TrySample(102, 0x2093, out value) || value != high)
                            throw new InvalidOperationException("Repeated reads advanced phase");
                    }
                    Check("same-timestamp-no-transition", reset.Phase == "high-impedance");
                    Check("no-pull-not-invented", !reset.TrySample(103, 0x93, out _));
                    Check("busy-low", reset.TrySample(112, 0x2093, out value) && value == 0);
                    Check("still-busy", reset.TrySample(1101, 0x93, out value) && value == 0);
                    Check("ready-high", reset.TrySample(1102, 0x93, out value) && value == high);
                    Check("nonmonotonic-rejected", !reset.TrySample(1101, 0x2093, out _));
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

        private void Check(string name, bool passed)
        {
            if(!passed) throw new InvalidOperationException(name);
            Checks.Add(name);
        }

        public bool Finished { get; private set; }
        public string Error { get; private set; }
        public List<string> Checks { get; } = new List<string>();
    }
}

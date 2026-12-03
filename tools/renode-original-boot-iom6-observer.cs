namespace Antmicro.Renode.Peripherals.Miscellaneous
{
    using System.Collections.Generic;
    using Antmicro.Renode.Core;
    using Antmicro.Renode.Peripherals.CPU;

    // Reads model state and SRAM only. Never performs the CQFLAGS system-bus read.
    public sealed class BlackwallOriginalBootIom6Observer
    {
        public BlackwallOriginalBootIom6Observer(IMachine machine, CortexM cpu, BlackwallStrictIom iom, BlackwallExecutionObserver events)
        {
            cpu.AddHook(0x57ab2a, (c, pc) => {
                if(!Matches(cpu)) return;
                ReadHits++;
                if(Before == null) Before = Capture(machine, cpu, iom, events);
            });
            cpu.AddHook(0x57ab32, (c, pc) => {
                if(!Matches(cpu)) return;
                StoreHits++;
                if(After == null) After = Capture(machine, cpu, iom, events);
            });
        }

        private static bool Matches(CortexM cpu)
        {
            return cpu.VectorTableOffset == 0x438000 && cpu.GetRegister(14).RawValue == 0x54a10f
                && cpu.GetRegister(4).RawValue == 0x2003f920;
        }

        private static Dictionary<string,long> Capture(IMachine machine, CortexM cpu, BlackwallStrictIom iom, BlackwallExecutionObserver events)
        {
            var q = iom.CommandQueue;
            var handle = (uint)cpu.GetRegister(4).RawValue;
            return new Dictionary<string,long> {
                {"sequence", (long)events.Sequence}, {"instructions", (long)cpu.ExecutedInstructions},
                {"pc", (long)cpu.PC.RawValue}, {"lr", (long)cpu.GetRegister(14).RawValue},
                {"sp", (long)cpu.GetRegister(13).RawValue}, {"vtor", cpu.VectorTableOffset},
                {"r1", (long)cpu.GetRegister(1).RawValue}, {"handle", handle},
                {"module", machine.SystemBus.ReadDoubleWord(handle + 4)},
                {"saved", machine.SystemBus.ReadDoubleWord(handle + 0x884)},
                {"reads", iom.RetentionSnapshotReads}, {"epoch", iom.RetentionEpoch},
                {"last_epoch", iom.LastRetentionEpoch}, {"flags", iom.LastRetentionFlags},
                {"global_input", q.InputLevels}, {"power_on", iom.Power.Phase == "on" ? 1 : 0},
                {"clock", iom.ClockConfiguration}, {"spi", iom.SpiConfiguration},
                {"dma_trigger", iom.DmaTrigger}, {"submodule", iom.SubmoduleControl},
                {"config", q.Configuration}, {"software", q.SoftwareFlags},
                {"pause_enable", q.PauseEnable}, {"irq_mask", q.IrqMask},
                {"current", q.CurrentIndex}, {"end", q.EndIndex},
                {"spi_quiescent", iom.SpiWordTransfer.Quiescent ? 1 : 0},
            };
        }

        public int ReadHits { get; private set; }
        public int StoreHits { get; private set; }
        public Dictionary<string,long> Before { get; private set; }
        public Dictionary<string,long> After { get; private set; }
    }
}

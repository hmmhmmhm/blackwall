namespace Antmicro.Renode.Peripherals.Miscellaneous
{
    using System;
    using System.Collections.Generic;
    using Antmicro.Renode.Core;
    using Antmicro.Renode.Peripherals.CPU;

    public sealed class BlackwallOriginalBootHciPayload
    {
        public BlackwallOriginalBootHciPayload(IMachine machine, CortexM cpu,
            BlackwallG2StartupFixture guard, BlackwallStrictIom iom, Func<bool> lineage)
        {
            this.machine=machine;
            this.cpu=cpu;
            this.iom=iom;
            reset=(BlackwallEm9305ResetHypothesis)guard.Em9305Reset;
            peer=reset.HciPeer;
            this.lineage=lineage;
            cpu.AddHook(0x54a38c,(c,pc)=> {
                if(Before!=null && After==null)After=Snapshot();
            });
        }

        public bool TryRead(ulong address,uint pad,out uint value)
        {
            value=0;
            if(Before!=null || address!=0x40010410 || pad!=0x93
                || !machine.SystemBus.TryGetCurrentCPU(out var current) || current!=cpu
                || cpu.PC.RawValue!=0x54a388 || cpu.VectorTableOffset!=0x438000
                || cpu.GetRegister(8).RawValue!=address || cpu.GetRegister(14).RawValue!=0x57b35b
                || cpu.GetRegister(13).RawValue!=0x20048918 || cpu.GetRegister(9).RawValue!=4
                || cpu.GetRegister(4).RawValue!=0 || !reset.Released || reset.Held
                || peer.State!="PayloadReady" || !peer.CsKnown || peer.CsHigh
                || !peer.PayloadReady || peer.ReadyLevel!=1 || peer.Headers!=1 || peer.Position!=2
                || peer.Payloads!=0 || peer.PayloadBytes!=0 || peer.Frames!=0 || peer.Aborts!=0
                || peer.Transmitted!="8100" || iom.SpiWordTransfer.Completed!=1
                || iom.SpiWordTransfer.BytesExchanged!=2 || !iom.SpiWordTransfer.Quiescent
                || iom.SpiWordTransfer.LastReceiveWord!=0x04c0
                || machine.SystemBus.ReadDoubleWord(0x20048918)!=0x04c0 || !lineage())
                return false;

            var before=Snapshot();
            if(!reset.TryRead(address,pad,out value))return false;
            Before=before;
            return true;
        }

        private Dictionary<string,object> Snapshot()
        {
            return new Dictionary<string,object> {
                {"pc",cpu.PC.RawValue}, {"r0",cpu.GetRegister(0).RawValue}, {"r8",cpu.GetRegister(8).RawValue},
                {"sp",cpu.GetRegister(13).RawValue}, {"lr",cpu.GetRegister(14).RawValue},
                {"r9",cpu.GetRegister(9).RawValue}, {"vtor",cpu.VectorTableOffset},
                {"ticks",machine.ElapsedVirtualTime.TimeElapsed.Ticks}, {"instructions",cpu.ExecutedInstructions},
                {"samples",reset.Samples}, {"last_read_pc",reset.LastReadPc}, {"last_us",reset.LastMicroseconds},
                {"reset_phase",reset.Phase}, {"released",reset.Released}, {"peer",peer.State},
                {"cs_known",peer.CsKnown}, {"cs_high",peer.CsHigh}, {"ready",peer.ReadyLevel},
                {"headers",peer.Headers}, {"position",peer.Position}, {"payloads",peer.Payloads},
                {"payload_bytes",peer.PayloadBytes}, {"frames",peer.Frames}, {"aborts",peer.Aborts},
                {"tx",peer.Transmitted}, {"header",machine.SystemBus.ReadDoubleWord(0x20048918)},
                {"spi_word",iom.SpiWordTransfer.LastReceiveWord}, {"spi_completed",iom.SpiWordTransfer.Completed},
                {"spi_bytes",iom.SpiWordTransfer.BytesExchanged}, {"spi_quiescent",iom.SpiWordTransfer.Quiescent},
            };
        }

        public bool IsPayloadSite => machine.SystemBus.TryGetCurrentCPU(out var current) && current==cpu
            && cpu.PC.RawValue==0x54a388;
        public Dictionary<string,object> Before { get; private set; }
        public Dictionary<string,object> After { get; private set; }
        private readonly IMachine machine;
        private readonly CortexM cpu;
        private readonly BlackwallStrictIom iom;
        private readonly BlackwallEm9305ResetHypothesis reset;
        private readonly BlackwallEm9305EventPeer peer;
        private readonly Func<bool> lineage;
    }
}

namespace Antmicro.Renode.Peripherals.Miscellaneous
{
    using System;
    using System.Collections.Generic;
    using System.Security.Cryptography;
    using Antmicro.Renode.Core;
    using Antmicro.Renode.Peripherals.CPU;

    public sealed class BlackwallOriginalBootHciVersionReply
    {
        public BlackwallOriginalBootHciVersionReply(IMachine machine, CortexM cpu, BlackwallG2StartupFixture guard,
            BlackwallStrictIom iom, BlackwallOriginalBootHciVersionWriteReady confirm, Func<int,bool> lineage,
            string commandSha)
        {
            this.machine=machine;
            this.cpu=cpu;
            this.guard=guard;
            this.iom=iom;
            this.confirm=confirm;
            this.lineage=lineage;
            this.commandSha=commandSha;
            reset=(BlackwallEm9305ResetHypothesis)guard.Em9305Reset;
            peer=reset.HciPeer;
            spi=iom.SpiWordTransfer;
            var returns=new ulong[] { 0x54a6a2,0x54a268,0x54a38c,0x54a40c };
            for(var index=0;index<returns.Length;index++)
            {
                var completed=index+1;
                cpu.AddHook(returns[index], (c,pc) => {
                    if(stage==completed && !Evidence.ContainsKey("after"+completed))
                        Evidence["after"+completed]=Snapshot();
                });
            }
            cpu.AddHook(0x54a3ee,(c,pc) => {
                if(stage==3 && !Evidence.ContainsKey("received") && Helper()
                    && Reg(0)==0 && peer.State=="AwaitReplyRelease" && Word(HelperSp+0x20)==11
                    && (Word(HelperSp+0x24)&0xff)==1 && Word(HelperSp+0x2c)==Destination)
                {
                    ReplyBytes=machine.SystemBus.ReadBytes(Destination,11,true);
                    Evidence["received"]=Snapshot();
                }
            });
            cpu.AddHook(0x549edc,(c,pc) => {
                if(stage==4 && cpu.VectorTableOffset==0x438000 && Evidence.ContainsKey("after4"))
                    Evidence["copied"]=Snapshot();
            });
            cpu.AddHook(0x549f04,(c,pc) => {
                if(stage==4 && cpu.VectorTableOffset==0x438000 && Evidence.ContainsKey("copied"))
                    Evidence["log_call"]=Snapshot();
            });
            cpu.AddHook(0x549f08,(c,pc) => {
                if(stage==4 && cpu.VectorTableOffset==0x438000 && Evidence.ContainsKey("copied"))
                {
                    Evidence["terminal"]=Snapshot();
                    cpu.IsHalted=true;
                }
            });
        }

        public bool OwnsHeaderSite => stage>0 && cpu.PC.RawValue==0x54a264;

        public bool TryRead(ulong address, uint pad, out uint value)
        {
            value=0;
            if(address!=Address || pad!=0x93 || !machine.SystemBus.TryGetCurrentCPU(out var current)
                || current!=cpu || cpu.VectorTableOffset!=0x438000 || !reset.Released || reset.Held
                || !peer.HasVersionScenario || !peer.CsKnown || peer.CommandsAccepted!=2
                || peer.Aborts!=0 || peer.RuntimeEventsConsumed!=0 || peer.RuntimeEventPending
                || guard.GpioInterrupts.Pending117 || iom.IRQ.IsSet || !spi.Quiescent)
                return false;

            switch(stage)
            {
                case 0:
                    if(cpu.PC.RawValue!=0x54a6a0 || Reg(0)!=Address || Reg(4)!=0 || Reg(5)!=Command
                        || Reg(6)!=Destination || Reg(7)!=Length || Reg(8)!=Handle || Reg(9)!=0
                        || Reg(13)!=0x20048768 || Reg(14)!=0x4dd51d
                        || Word(0x20048784)!=0x54ab05 || Word(0x20048788)!=Length || Word(VersionSlot)!=0
                        || confirm.After==null || (ulong)confirm.After["r0"]!=1u<<21
                        || (uint)confirm.After["samples"]!=reset.Samples || reset.LastReadPc!=0x549fdc
                        || !Phase("ReplyQueued",true,1,4,4,1,19))
                        return false;
                    break;
                case 1:
                    if(cpu.PC.RawValue!=0x54a264 || !Helper() || Reg(9)!=Destination || !Prior(1,1)
                        || !Phase("ReplyQueued",true,1,4,4,1,19))
                        return false;
                    break;
                case 2:
                    if(cpu.PC.RawValue!=0x54a388 || !Helper() || !Prior(2,1)
                        || !Phase("ReplyPayloadReady",false,1,5,4,1,19) || peer.Position!=2
                        || !peer.CanReceive(11) || Word(HelperSp+8)!=Destination || Reg(0)!=11 || Reg(9)!=11
                        || (Word(HelperSp)&0xffff)!=0x0bc0 || (Word(HelperSp+4)&0xffff)!=0x81
                        || Word(HelperSp+0x20)!=2 || (Word(HelperSp+0x24)&0xff)!=2
                        || Word(HelperSp+0x28)!=HelperSp+4 || Word(HelperSp+0x2c)!=HelperSp
                        || spi.LastReceiveWord!=0x0bc0)
                        return false;
                    break;
                case 3:
                    if(cpu.PC.RawValue!=0x54a408 || !Helper() || !Prior(3,1)
                        || !Phase("Consumed",true,0,5,5,2,30)
                        || !Evidence.TryGetValue("received",out var received)
                        || (string)received["reply_sha256"]!=Digest(Destination,11))
                        return false;
                    break;
                default:
                    return false;
            }
            if(!lineage(stage) || Digest(Command,9)!=commandSha)
                return false;
            var before=Snapshot();
            if(!reset.TryRead(address,pad,out value))
                return false;
            stage++;
            Evidence["before"+stage]=before;
            return true;
        }

        private bool Prior(int step, uint level)
        {
            if(!Evidence.TryGetValue("after"+step,out var after))
                return false;
            return (ulong)after["r0"]==level<<21 && (uint)after["samples"]==reset.Samples;
        }

        private bool Phase(string state, bool csHigh, int ready, int headers, int payloads, int replies, int bytes) =>
            peer.State==state && peer.CsHigh==csHigh && peer.ReadyLevel==ready
            && peer.Headers==headers && peer.Payloads==payloads && peer.Frames==payloads
            && peer.Replies==replies && peer.PayloadBytes==bytes;

        private bool Helper() => Reg(13)==HelperSp && Reg(8)==Address && Reg(5)==Handle
            && Reg(6)==Length && Reg(7)==Handle && Word(HelperSp+0x64)==0x54a6c7
            ;

        private ulong Reg(int index) => cpu.GetRegister(index).RawValue;
        private uint Word(ulong address) => machine.SystemBus.ReadDoubleWord(address);
        private string Digest(ulong address,int size)
        {
            using(var sha=SHA256.Create())
                return BitConverter.ToString(sha.ComputeHash(machine.SystemBus.ReadBytes(address,size,true)))
                    .Replace("-","").ToLowerInvariant();
        }

        private Dictionary<string,object> Snapshot() => new Dictionary<string,object> {
            {"pc",cpu.PC.RawValue}, {"r0",Reg(0)}, {"sp",Reg(13)}, {"vtor",cpu.VectorTableOffset},
            {"ticks",machine.ElapsedVirtualTime.TimeElapsed.Ticks}, {"instructions",cpu.ExecutedInstructions},
            {"samples",reset.Samples}, {"last_read_pc",reset.LastReadPc}, {"peer",peer.State},
            {"ready",peer.ReadyLevel}, {"cs_known",peer.CsKnown}, {"cs_high",peer.CsHigh},
            {"position",peer.Position}, {"headers",peer.Headers}, {"payloads",peer.Payloads},
            {"frames",peer.Frames}, {"replies",peer.Replies}, {"commands",peer.CommandsAccepted},
            {"payload_bytes",peer.PayloadBytes}, {"aborts",peer.Aborts},
            {"header",Word(HelperSp)&0xffff}, {"direction",Word(HelperSp+0x24)&0xff},
            {"length",Word(HelperSp+0x20)}, {"rx_buffer",Word(HelperSp+0x2c)}, {"guest_length",Word(Length)},
            {"spi_word",spi.LastReceiveWord}, {"spi_completed",spi.Completed}, {"spi_bytes",spi.BytesExchanged},
            {"reply_sha256",Digest(Destination,11)}, {"version",Word(VersionSlot)},
        };

        public Dictionary<string,Dictionary<string,object>> Evidence { get; } = new Dictionary<string,Dictionary<string,object>>();
        public byte[] ReplyBytes { get; private set; }
        private int stage;
        private readonly IMachine machine;
        private readonly CortexM cpu;
        private readonly BlackwallG2StartupFixture guard;
        private readonly BlackwallStrictIom iom;
        private readonly BlackwallSpiWordTransfer spi;
        private readonly BlackwallOriginalBootHciVersionWriteReady confirm;
        private readonly BlackwallEm9305ResetHypothesis reset;
        private readonly BlackwallEm9305EventPeer peer;
        private readonly Func<int,bool> lineage;
        private readonly string commandSha;
        private const uint Address=0x40010410, Handle=0x2007713c, HelperSp=0x20048700,
            Destination=0x20048790, Length=0x2004878c, Command=0x20048894, VersionSlot=0x200774ac;
    }
}

namespace Antmicro.Renode.Peripherals.Miscellaneous
{
    using System;
    using System.Collections.Generic;
    using System.Reflection;
    using System.Security.Cryptography;
    using Antmicro.Renode.Core;
    using Antmicro.Renode.Peripherals.CPU;

    public sealed class BlackwallHciReplyReadyBootContractTest
    {
        public void Attach(IMachine machine)
        {
            var cpu = (CortexM)machine["sysbus.cpu"];
            var guard = (BlackwallG2StartupFixture)machine["sysbus.guard"];
            var iom = (BlackwallStrictIom)machine["sysbus.iom6"];
            var reset = (BlackwallEm9305ResetHypothesis)guard.Em9305Reset;
            var peer = reset.HciPeer;
            var bus = machine.SystemBus;
            const uint pc = 0x54a6a0, address = 0x40010410, pad = 0x400101d4;
            var command = (byte[])typeof(BlackwallEm9305EventPeer).GetField("command",
                BindingFlags.NonPublic | BindingFlags.Static).GetValue(null);
            string digest;
            using(var sha = SHA256.Create())
                digest = BitConverter.ToString(sha.ComputeHash(command)).Replace("-", "").ToLowerInvariant();
            var lineage = true;
            var confirm = new BlackwallOriginalBootHciWriteReady(machine,cpu,guard,iom,()=>true,"",0x549fde);
            var reply = new BlackwallOriginalBootHciReplyReady(machine,cpu,guard,iom,confirm,()=>lineage,digest,pc+2);
            guard.HciReplyReadyComparison = reply;
            Check("no-current-cpu", !reply.IsReplySite && !reply.TryRead(address,0x93,out _));
            guard.GpioConfig.Values[pad] = 0x93;
            cpu.VectorTableOffset = 0x438000;
            cpu.PC = pc;
            cpu.AddHook(pc,(c,a)=>{
                try
                {
                    Action<string,int,Action> reject = (name,width,read)=>{
                        var accesses = guard.AccessCount;
                        var samples = reset.Samples;
                        var state = peer.State;
                        var position = peer.Position;
                        var frames = peer.Frames;
                        try
                        {
                            read();
                            throw new InvalidOperationException(name+" accepted");
                        }
                        catch(Exception error) when(error.Message.Contains("BLACKWALL unsupported"))
                        {
                            Check(name,guard.AccessCount==accesses+1 && guard.LastWidth==width
                                && guard.LastAddress==address && reset.Samples==samples
                                && peer.State==state && peer.Position==position && peer.Frames==frames
                                && reply.Before==null);
                        }
                    };
                    Action read32 = ()=>bus.ReadDoubleWord(address);
                    cpu.SetRegister(0,address);
                    cpu.SetRegister(5,0x20048978);
                    cpu.SetRegister(6,0x20048968);
                    cpu.SetRegister(7,0x20048964);
                    cpu.SetRegister(8,0x2007713c);
                    cpu.SetRegister(13,0x20048940);
                    reject("unreleased",4,read32);
                    reset.SetReset(false,101);
                    reset.SetReset(true,102);
                    reject("unknown-cs",4,read32);
                    guard.GpioConfig.Values[0x40010254]=0x103;
                    Check("queued-high",guard.GpioOutput.TryWrite(0x4001044c,1u<<21) && peer.ReadyLevel==1);
                    reject("queued-does-not-consume",4,read32);
                    Check("assert-low",guard.GpioOutput.TryWrite(0x40010468,1u<<21) && !peer.CsHigh);
                    reject("known-low",4,read32);
                    iom.SpiWordTransfer.Start(0x201);
                    reject("header-active",4,read32);
                    iom.SpiWordTransfer.Push(0x81);
                    iom.SpiWordTransfer.Read(0x108);
                    iom.SpiWordTransfer.Start(0x402,true);
                    iom.SpiWordTransfer.Read(0x108);
                    Check("consume-initial-event",guard.GpioOutput.TryWrite(0x4001044c,1u<<21)
                        && peer.State=="Consumed" && peer.ReadyLevel==0);
                    reject("consumed",4,read32);
                    Check("request-write",guard.GpioOutput.TryWrite(0x40010468,1u<<21)
                        && peer.State=="WriteHeaderReady" && peer.ReadyLevel==1);
                    reject("write-ready-is-not-reply-ready",4,read32);
                    Check("wrong-address",!reply.TryRead(address+4,0x93,out _));
                    cpu.PC=pc+4;
                    reject("wrong-pc",4,read32);
                    cpu.PC=pc;
                    reject("byte-width",1,()=>bus.ReadByte(address));
                    reject("halfword-width",2,()=>bus.ReadWord(address));
                    reject("quadword-width",8,()=>bus.ReadQuadWord(address));
                    // Establish the predecessor from actual model accesses, with a synthetic witness in this unit fixture.
                    cpu.PC=0x549fdc;
                    Check("model-confirm",reset.TryRead(address,0x93,out var prior) && prior==1u<<21 && reset.Samples==1);
                    cpu.PC=pc;
                    iom.SpiWordTransfer.Start(0x201);
                    iom.SpiWordTransfer.Push(0x42);
                    iom.SpiWordTransfer.Read(0x108);
                    iom.SpiWordTransfer.Start((uint)((command.Length<<8)|1));
                    for(var offset=0;offset<command.Length;offset+=4)
                    {
                        uint word=0;
                        for(var i=0;i<Math.Min(4,command.Length-offset);i++)word|=(uint)command[offset+i]<<(8*i);
                        iom.SpiWordTransfer.Push(word);
                        iom.SpiWordTransfer.Read(0x108);
                    }
                    Check("model-accepted-command",guard.GpioOutput.TryWrite(0x4001044c,1u<<21)
                        && peer.State=="ReplyQueued" && peer.CommandsAccepted==1);
                    bus.WriteBytes(command,0x20048978,true);
                    bus.WriteDoubleWord(0x2004895c,0x54b113);
                    bus.WriteDoubleWord(0x20048960,0x20048964);
                    reject("missing-confirm-witness",4,read32);
                    typeof(BlackwallOriginalBootHciWriteReady).GetProperty("Before").SetValue(confirm,
                        new Dictionary<string,object>{{"samples",0u}});
                    typeof(BlackwallOriginalBootHciWriteReady).GetProperty("After").SetValue(confirm,
                        new Dictionary<string,object>{{"samples",1u},{"r0",1ul<<21}});
                    lineage=false;
                    reject("missing-ordered-lineage",4,read32);
                    lineage=true;
                    bus.WriteDoubleWord(0x2004895c,0x54b115);
                    reject("wrong-original-caller",4,read32);
                    bus.WriteDoubleWord(0x2004895c,0x54b113);
                    cpu.SetRegister(6,0x20048969);
                    reject("wrong-reply-pointer",4,read32);
                    cpu.SetRegister(6,0x20048968);
                    guard.GpioConfig.Values[pad]=0x2093;
                    reject("wrong-pad",4,read32);
                    guard.GpioConfig.Values[pad]=0x93;
                    bus.WriteByte(0x20048978,(byte)(command[0]^1));
                    reject("wrong-guest-command",4,read32);
                    bus.WriteByte(0x20048978,command[0]);
                    Check("one-admitted-reply-high",bus.ReadDoubleWord(address)==1u<<21 && reset.Samples==2
                        && peer.State=="ReplyQueued" && peer.CommandsAccepted==1 && peer.Replies==0);
                    var accesses=guard.AccessCount;
                    try
                    {
                        read32();
                        throw new InvalidOperationException("repeat accepted");
                    }
                    catch(Exception error) when(error.Message.Contains("BLACKWALL unsupported"))
                    {
                        Check("repeated-read",guard.AccessCount==accesses+1 && reset.Samples==2
                            && peer.State=="ReplyQueued" && peer.CommandsAccepted==1 && peer.Replies==0);
                    }

                }
                catch(Exception error)
                {
                    Error=error.ToString();
                }
                finally
                {
                    cpu.IsHalted=true;
                    Finished=true;
                }
            });
        }

        private void Check(string name,bool passed)
        {
            if(!passed)throw new InvalidOperationException(name);
            Checks.Add(name);
        }

        public bool Finished { get; private set; }
        public string Error { get; private set; }
        public List<string> Checks { get; }=new List<string>();
    }
}

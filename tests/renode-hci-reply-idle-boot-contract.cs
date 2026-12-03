namespace Antmicro.Renode.Peripherals.Miscellaneous
{
    using System;
    using System.Collections.Generic;
    using System.Reflection;
    using System.Security.Cryptography;
    using Antmicro.Renode.Core;
    using Antmicro.Renode.Peripherals.CPU;

    public sealed class BlackwallHciReplyIdleBootContractTest
    {
        public void Attach(IMachine machine)
        {
            var cpu = (CortexM)machine["sysbus.cpu"];
            var guard = (BlackwallG2StartupFixture)machine["sysbus.guard"];
            var iom = (BlackwallStrictIom)machine["sysbus.iom6"];
            var spi = iom.SpiWordTransfer;
            var reset = (BlackwallEm9305ResetHypothesis)guard.Em9305Reset;
            var peer = reset.HciPeer;
            var bus = machine.SystemBus;
            const uint pc = 0x54a408, address = 0x40010410, pad = 0x400101d4, sp = 0x200488d8;
            var command = (byte[])typeof(BlackwallEm9305EventPeer).GetField("command",
                BindingFlags.NonPublic | BindingFlags.Static).GetValue(null);
            string digest;
            using(var sha = SHA256.Create())
                digest = BitConverter.ToString(sha.ComputeHash(command)).Replace("-", "").ToLowerInvariant();
            var lineage = true;
            var confirm = new BlackwallOriginalBootHciWriteReady(machine,cpu,guard,iom,()=>true,digest,0x549fde);
            var reply = new BlackwallOriginalBootHciReplyReady(machine,cpu,guard,iom,confirm,()=>true,digest,0x54a6a2);
            var payload = new BlackwallOriginalBootHciReplyPayload(machine,cpu,guard,iom,reply,()=>lineage,digest,pc+4,0x54a3ee);
            guard.HciPayloadComparison = new BlackwallOriginalBootHciPayload(machine,cpu,guard,iom,()=>false);
            guard.HciReplyPayloadComparison = payload;
            guard.HciIdleComparison = new BlackwallOriginalBootHciIdle(machine,cpu,guard,iom,()=>false,"");
            var idle = new BlackwallOriginalBootHciReplyIdle(machine,cpu,guard,iom,payload,()=>lineage,pc+4);
            guard.HciReplyIdleComparison = idle;
            Check("no-current-cpu",!idle.TryRead(address,0x93,out _));
            guard.GpioConfig.Values[pad] = 0x93;
            guard.GpioConfig.Values[0x40010254] = 0x103;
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
                                && peer.State==state && peer.Position==position && peer.Frames==frames);
                        }
                    };
                    Action read32 = ()=>bus.ReadDoubleWord(address);
                    cpu.SetRegister(0,0);
                    cpu.SetRegister(4,0);
                    cpu.SetRegister(5,0x2007713c);
                    cpu.SetRegister(6,0x20048964);
                    cpu.SetRegister(7,0x2007713c);
                    cpu.SetRegister(8,address);
                    cpu.SetRegister(9,15);
                    cpu.SetRegister(10,sp+0x10);
                    cpu.SetRegister(13,sp);
                    cpu.SetRegister(14,0x54a409);
                    reject("unreleased",4,read32);
                    reset.SetReset(false,101);
                    reset.SetReset(true,102);
                    reject("unknown-cs",4,read32);
                    Check("initial-cs-low",guard.GpioOutput.TryWrite(0x40010468,1u<<21));
                    spi.Start(0x201);
                    spi.Push(0x81);
                    spi.Read(0x108);
                    Check("initial-payload-ready",peer.State=="PayloadReady" && peer.ReadyLevel==1);
                    reject("initial-payload-rejected",4,read32);
                    spi.Start(0x402,true);
                    spi.Read(0x108);
                    guard.GpioOutput.TryWrite(0x4001044c,1u<<21);
                    guard.GpioOutput.TryWrite(0x40010468,1u<<21);
                    spi.Start(0x201);
                    spi.Push(0x42);
                    spi.Read(0x108);
                    spi.Start((uint)((command.Length<<8)|1));
                    for(var offset=0;offset<command.Length;offset+=4)
                    {
                        uint word=0;
                        for(var i=0;i<Math.Min(4,command.Length-offset);i++)word|=(uint)command[offset+i]<<(8*i);
                        spi.Push(word);
                        spi.Read(0x108);
                    }
                    guard.GpioOutput.TryWrite(0x4001044c,1u<<21);
                    Check("reply-queued-known-high",peer.State=="ReplyQueued" && peer.CsHigh && peer.ReadyLevel==1);
                    reject("reply-queued-rejected",4,read32);
                    cpu.PC=0x54a6a0;
                    cpu.SetRegister(0,address);
                    Check("reply-ready",reset.TryRead(address,0x93,out var wordValue) && wordValue==1u<<21);
                    // Test-only predecessor witness. The model advances through the real word accesses.
                    typeof(BlackwallOriginalBootHciReplyReady).GetProperty("Before").SetValue(reply,
                        new Dictionary<string,object>());
                    typeof(BlackwallOriginalBootHciReplyReady).GetProperty("After").SetValue(reply,
                        new Dictionary<string,object>{{"samples",reset.Samples},{"r0",1ul<<21}});
                    cpu.PC=0x54a264;
                    Check("header-ready",reset.TryRead(address,0x93,out wordValue) && wordValue==1u<<21);
                    cpu.PC=pc;
                    cpu.SetRegister(0,0);
                    guard.GpioOutput.TryWrite(0x40010468,1u<<21);
                    spi.Start(0x201);
                    spi.Push(0x81);
                    var header = spi.Read(0x108);
                    Check("reply-header",header==0x0fc0 && peer.State=="ReplyPayloadReady");
                    reject("reply-payload-phase",4,read32);
                    cpu.PC=0x54a388;
                    Check("payload-high",reset.TryRead(address,0x93,out wordValue) && wordValue==1u<<21);
                    cpu.PC=pc;
                    spi.Start(0xf02,true);
                    for(var offset=0;offset<15;offset+=4)
                    {
                        var word=spi.Read(0x108);
                        for(var i=0;i<Math.Min(4,15-offset);i++)
                            bus.WriteByte((ulong)(0x20048968+offset+i),(byte)(word>>(8*i)));
                    }
                    Check("reply-awaits-release",peer.State=="AwaitReplyRelease" && !peer.CsHigh);
                    reject("reply-not-released",4,read32);
                    guard.GpioOutput.TryWrite(0x4001044c,1u<<21);
                    Check("reply-consumed",peer.State=="Consumed" && peer.CsHigh && peer.Replies==1);
                    bus.WriteDoubleWord(sp+8,0x20048968);
                    bus.WriteDoubleWord(sp+0x20,15);
                    bus.WriteDoubleWord(sp+0x24,1);
                    bus.WriteDoubleWord(sp+0x2c,0x20048968);
                    bus.WriteDoubleWord(sp+0x64,0x54a6c7);
                    bus.WriteDoubleWord(0x20048964,15);
                    reject("missing-original-receive",4,read32);
                    string receivedHash;
                    using(var sha=SHA256.Create())
                        receivedHash=BitConverter.ToString(sha.ComputeHash(bus.ReadBytes(0x20048968,15,true)))
                            .Replace("-","").ToLowerInvariant();
                    // Test-only original receive witness after the real peer delivered bytes.
                    typeof(BlackwallOriginalBootHciReplyPayload).GetProperty("Received").SetValue(payload,
                        new Dictionary<string,object>{{"samples",reset.Samples},{"reply_sha256",receivedHash}});
                    lineage=false;
                    reject("wrong-edge-lineage",4,read32);
                    lineage=true;
                    cpu.PC=pc+2;
                    reject("wrong-pc",4,read32);
                    cpu.PC=pc;
                    bus.WriteDoubleWord(sp+0x64,0x54a6c9);
                    reject("wrong-caller",4,read32);
                    bus.WriteDoubleWord(sp+0x64,0x54a6c7);
                    bus.WriteDoubleWord(sp+0x2c,sp+4);
                    reject("wrong-rx-descriptor",4,read32);
                    bus.WriteDoubleWord(sp+0x2c,0x20048968);
                    guard.GpioConfig.Values[pad]=0x2093;
                    reject("wrong-pad",4,read32);
                    guard.GpioConfig.Values[pad]=0x93;
                    var savedByte=bus.ReadByte(0x20048968);
                    bus.WriteByte(0x20048968,(byte)(savedByte^1));
                    reject("wrong-delivered-hash",4,read32);
                    bus.WriteByte(0x20048968,savedByte);
                    cpu.SetRegister(9,4);
                    reject("wrong-length",4,read32);
                    cpu.SetRegister(9,15);
                    reject("byte-width",1,()=>bus.ReadByte(address));
                    reject("halfword-width",2,()=>bus.ReadWord(address));
                    reject("quadword-width",8,()=>bus.ReadQuadWord(address));
                    Check("one-low-read",bus.ReadDoubleWord(address)==0 && reset.Samples==4
                        && peer.State=="Consumed" && peer.PayloadBytes==19 && peer.Replies==1);
                    reject("repeated-read",4,read32);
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

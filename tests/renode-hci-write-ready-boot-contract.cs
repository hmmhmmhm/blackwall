namespace Antmicro.Renode.Peripherals.Miscellaneous
{
    using System;
    using System.Collections.Generic;
    using Antmicro.Renode.Core;
    using Antmicro.Renode.Peripherals.CPU;

    public sealed class BlackwallHciWriteReadyBootContractTest
    {
        public void Attach(IMachine machine)
        {
            var cpu=(CortexM)machine["sysbus.cpu"];
            var guard=(BlackwallG2StartupFixture)machine["sysbus.guard"];
            var iom=(BlackwallStrictIom)machine["sysbus.iom6"];
            var reset=(BlackwallEm9305ResetHypothesis)guard.Em9305Reset;
            var peer=reset.HciPeer;
            var bus=machine.SystemBus;
            const uint pc=0x549fce,address=0x40010410,pad=0x400101d4,sp=0x20048790,lr=0x549fb7;
            const uint destination=0x20048978;
            var lineage=true;
            var comparison=new BlackwallOriginalBootHciWriteReady(machine,cpu,guard,iom,()=>lineage,
                "a536aa3cede6ea3c1f3e0357c3c60e0f216a8c89b853df13b29daa8f85065dfb",0x549fd0);
            guard.HciWriteReadyComparison=comparison;
            guard.GpioConfig.Values[pad]=0x93;
            Check("no-current-cpu",!comparison.IsWriteReadySite && !comparison.TryRead(address,0x93,out _));
            cpu.VectorTableOffset=0x438000;
            cpu.PC=pc;
            cpu.AddHook(pc,(c,a)=>{
                try
                {
                    Action<string,int,Action> reject=(name,width,read)=>{
                        var accesses=guard.AccessCount;
                        var samples=reset.Samples;
                        var state=peer.State;
                        var position=peer.Position;
                        var frames=peer.Frames;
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
                    Action read32=()=>bus.ReadDoubleWord(address);
                    cpu.SetRegister(0,address);
                    cpu.SetRegister(5,0);
                    cpu.SetRegister(8,9);
                    cpu.SetRegister(10,destination);
                    cpu.SetRegister(13,sp);
                    cpu.SetRegister(14,lr);
                    reject("unreleased",4,read32);
                    reset.SetReset(false,100);
                    reset.SetReset(true,100);
                    reject("short-reset",4,read32);
                    reset.SetReset(false,101);
                    reset.SetReset(true,102);
                    reject("unknown-cs",4,read32);
                    guard.GpioConfig.Values[0x40010254]=0x103;
                    Check("queued-high",guard.GpioOutput.TryWrite(0x4001044c,1u<<21) && peer.ReadyLevel==1);
                    reject("queued-rejected",4,read32);
                    Check("configured-cs-low",guard.GpioOutput.TryWrite(0x40010468,1u<<21) && !peer.CsHigh);
                    iom.SpiWordTransfer.Start(0x201);
                    iom.SpiWordTransfer.Push(0x81);
                    Check("header-shape",iom.SpiWordTransfer.Read(0x108)==0x04c0);
                    reject("payload-ready-rejected",4,read32);
                    iom.SpiWordTransfer.Start(0x402,true);
                    iom.SpiWordTransfer.Read(0x108);
                    reject("frame-awaits-cs-release",4,read32);
                    Check("consumed-high",guard.GpioOutput.TryWrite(0x4001044c,1u<<21)
                        && peer.State=="Consumed" && peer.ReadyLevel==0);
                    reject("consumed-cs-high",4,read32);
                    Check("assert-write-cs",guard.GpioOutput.TryWrite(0x40010468,1u<<21)
                        && peer.State=="WriteHeaderReady" && peer.ReadyLevel==1);
                    reject("wrong-command-hash",4,read32);
                    bus.WriteByte(destination,1);
                    Check("wrong-address",!comparison.TryRead(address+4,0x93,out _));
                    cpu.SetRegister(10,destination+1);
                    reject("wrong-pointer",4,read32);
                    cpu.SetRegister(10,destination);
                    cpu.SetRegister(5,1);
                    reject("later-iteration",4,read32);
                    cpu.SetRegister(5,0);
                    lineage=false;
                    reject("missing-lineage",4,read32);
                    lineage=true;
                    cpu.SetRegister(14,lr+2);
                    reject("wrong-caller",4,read32);
                    cpu.SetRegister(14,lr);
                    cpu.PC=pc+4;
                    reject("wrong-pc",4,read32);
                    cpu.PC=pc;
                    cpu.SetRegister(0,address+4);
                    reject("wrong-r0",4,read32);
                    cpu.SetRegister(0,address);
                    cpu.SetRegister(8,8);
                    reject("wrong-length",4,read32);
                    cpu.SetRegister(8,9);
                    cpu.VectorTableOffset=0x410000;
                    reject("wrong-vtor",4,read32);
                    cpu.VectorTableOffset=0x438000;
                    guard.GpioConfig.Values[pad]=0x2093;
                    reject("wrong-pad",4,read32);
                    guard.GpioConfig.Values[pad]=0x93;
                    Check("mark-pending-irq",guard.GpioInterrupts.TrySetPin117(true,true) && guard.GpioInterrupts.Pending117);
                    reject("pending-irq",4,read32);
                    Check("clear-pending-irq",guard.GpioInterrupts.TryWrite(0x40010568,1u<<21)
                        && !guard.GpioInterrupts.Pending117);
                    reject("byte-width",1,()=>bus.ReadByte(address));
                    reject("halfword-width",2,()=>bus.ReadWord(address));
                    reject("quadword-width",8,()=>bus.ReadQuadWord(address));
                    Check("one-write-ready-high-read",bus.ReadDoubleWord(address)==1u<<21 && reset.Samples==1
                        && peer.State=="WriteHeaderReady" && peer.Headers==1 && peer.PayloadBytes==4
                        && peer.Frames==1 && peer.CommandsAccepted==0 && peer.WriteHeaders==0);
                    reject("repeat-write-ready-read",4,read32);
                    guard.HciWriteReadyComparison=new BlackwallOriginalBootHciWriteReady(machine,cpu,guard,iom,
                        ()=>lineage,"a536aa3cede6ea3c1f3e0357c3c60e0f216a8c89b853df13b29daa8f85065dfb",0x549fd0);
                    iom.SpiWordTransfer.Start(0x201);
                    Check("write-header-active",peer.State=="WriteHeaderActive" && peer.ReadyLevel==1);
                    reject("write-header-active-rejected",4,read32);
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

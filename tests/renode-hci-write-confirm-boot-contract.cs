namespace Antmicro.Renode.Peripherals.Miscellaneous
{
    using System;
    using System.Collections.Generic;
    using Antmicro.Renode.Core;
    using Antmicro.Renode.Peripherals.CPU;

    public sealed class BlackwallHciWriteConfirmBootContractTest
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
            const uint confirmPc=0x549fdc;
            const string digest="a536aa3cede6ea3c1f3e0357c3c60e0f216a8c89b853df13b29daa8f85065dfb";
            var confirm=new BlackwallOriginalBootHciWriteReady(machine,cpu,guard,iom,()=>lineage,digest,0x549fde,confirmPc,comparison);
            guard.HciWriteReadyComparison=comparison;
            guard.HciWriteConfirmComparison=confirm;
            guard.GpioConfig.Values[pad]=0x93;
            Check("no-current-cpu",!comparison.IsWriteReadySite && !comparison.TryRead(address,0x93,out _));
            cpu.VectorTableOffset=0x438000;
            cpu.PC=pc;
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
            cpu.AddHook(pc,(c,a)=>{
                try
                {
                    cpu.SetRegister(0,address);
                    cpu.SetRegister(5,0);
                    cpu.SetRegister(8,9);
                    cpu.SetRegister(10,destination);
                    cpu.SetRegister(13,sp);
                    cpu.SetRegister(14,lr);
                    cpu.PC=confirmPc;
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
                    bus.WriteByte(destination,1);
                    cpu.PC=confirmPc;
                    reject("missing-initial-high",4,read32);
                    cpu.PC=pc;
                }
                catch(Exception error)
                {
                    Error=error.ToString();
                    cpu.IsHalted=true;
                    Finished=true;
                }
            });
            cpu.AddHook(confirmPc,(c,a)=>{
                try
                {
                    Check("first-original-high",comparison.After!=null && reset.Samples==1);
                    lineage=false;
                    reject("missing-lineage",4,read32);
                    lineage=true;
                    cpu.SetRegister(14,lr+2);
                    reject("wrong-caller",4,read32);
                    cpu.SetRegister(14,lr);
                    cpu.PC=confirmPc+4;
                    reject("wrong-pc",4,read32);
                    cpu.PC=confirmPc;
                    cpu.SetRegister(0,address+4);
                    reject("wrong-r0",4,read32);
                    cpu.SetRegister(0,address);
                    cpu.VectorTableOffset=0x410000;
                    reject("wrong-vtor",4,read32);
                    cpu.VectorTableOffset=0x438000;
                    guard.GpioConfig.Values[pad]=0x2093;
                    reject("wrong-pad",4,read32);
                    guard.GpioConfig.Values[pad]=0x93;
                    bus.WriteByte(destination,0);
                    reject("wrong-command-hash",4,read32);
                    bus.WriteByte(destination,1);
                    Check("wrong-address",!confirm.TryRead(address+4,0x93,out _));
                    reject("byte-width",1,()=>bus.ReadByte(address));
                    reject("halfword-width",2,()=>bus.ReadWord(address));
                    reject("quadword-width",8,()=>bus.ReadQuadWord(address));
                    Check("one-confirm-high",bus.ReadDoubleWord(address)==1u<<21 && reset.Samples==2
                        && peer.State=="WriteHeaderReady" && peer.Frames==1 && peer.CommandsAccepted==0 && peer.WriteHeaders==0);
                    reject("repeat-confirm",4,read32);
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

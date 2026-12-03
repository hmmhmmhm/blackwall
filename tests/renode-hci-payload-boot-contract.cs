namespace Antmicro.Renode.Peripherals.Miscellaneous
{
    using System;
    using System.Collections.Generic;
    using Antmicro.Renode.Core;
    using Antmicro.Renode.Peripherals.CPU;

    public sealed class BlackwallHciPayloadBootContractTest
    {
        public void Attach(IMachine machine)
        {
            var cpu=(CortexM)machine["sysbus.cpu"];
            var guard=(BlackwallG2StartupFixture)machine["sysbus.guard"];
            var iom=(BlackwallStrictIom)machine["sysbus.iom6"];
            var reset=(BlackwallEm9305ResetHypothesis)guard.Em9305Reset;
            var peer=reset.HciPeer;
            var bus=machine.SystemBus;
            const uint pc=0x54a388,address=0x40010410,pad=0x400101d4,sp=0x20048918,lr=0x57b35b;
            var lineage=false;
            var comparison=new BlackwallOriginalBootHciPayload(machine,cpu,guard,iom,()=>lineage);
            guard.HciPayloadComparison=comparison;
            guard.GpioConfig.Values[pad]=0x93;
            Check("no-current-cpu",!comparison.IsPayloadSite && !comparison.TryRead(address,0x93,out _));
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
                        try
                        {
                            read();
                            throw new InvalidOperationException(name+" accepted");
                        }
                        catch(Exception error) when(error.Message.Contains("BLACKWALL unsupported"))
                        {
                            Check(name,guard.AccessCount==accesses+1 && guard.LastWidth==width
                                && guard.LastAddress==address && reset.Samples==samples
                                && peer.State==state && peer.Position==position && peer.PayloadBytes==0);
                        }
                    };
                    Action read32=()=>bus.ReadDoubleWord(address);
                    cpu.SetRegister(8,address);
                    cpu.SetRegister(9,4u);
                    cpu.SetRegister(4,0u);
                    cpu.SetRegister(13,sp);
                    cpu.SetRegister(14,lr);
                    guard.GpioConfig.Values[pad]=0x93;
                    lineage=true;
                    bus.WriteDoubleWord(sp,0x04c0);
                    reject("unreleased",4,read32);
                    reset.SetReset(false,100);
                    reset.SetReset(true,100);
                    reject("short-reset",4,read32);
                    reset.SetReset(false,101);
                    reset.SetReset(true,102);
                    reject("unknown-cs",4,read32);
                    guard.GpioConfig.Values[0x40010254]=0x103;
                    Check("configured-cs-high",guard.GpioOutput.TryWrite(0x4001044c,1u<<21) && peer.CsHigh);
                    reject("wrong-cs-high",4,read32);
                    Check("configured-cs-low",guard.GpioOutput.TryWrite(0x40010468,1u<<21) && !peer.CsHigh);
                    Check("queued-model-would-return-high",peer.State=="Queued" && peer.ReadyLevel==1);
                    reject("queued",4,read32);
                    iom.SpiWordTransfer.Start(0x201);
                    Check("active-model-would-return-high",peer.State=="HeaderActive" && peer.ReadyLevel==1);
                    reject("header-active",4,read32);
                    iom.SpiWordTransfer.Push(0x81);
                    reject("header-fifo-not-drained",4,read32);
                    Check("original-header-shape",iom.SpiWordTransfer.Read(0x108)==0x04c0 && peer.State=="PayloadReady");
                    bus.WriteDoubleWord(sp,0);
                    lineage=true;
                    reject("wrong-stack-header",4,read32);
                    bus.WriteDoubleWord(sp,0x04c0);
                    lineage=false;
                    reject("missing-lineage",4,read32);
                    lineage=true;
                    cpu.SetRegister(14,lr+2);
                    reject("wrong-caller",4,read32);
                    cpu.SetRegister(14,lr);
                    cpu.PC=pc+4;
                    reject("wrong-pc",4,read32);
                    cpu.PC=pc;
                    cpu.SetRegister(8,address+4);
                    reject("wrong-r8",4,read32);
                    cpu.SetRegister(8,address);
                    cpu.VectorTableOffset=0x410000;
                    reject("wrong-vtor",4,read32);
                    cpu.VectorTableOffset=0x438000;
                    guard.GpioConfig.Values[pad]=0x2093;
                    reject("wrong-pad",4,read32);
                    guard.GpioConfig.Values[pad]=0x93;
                    reject("byte-width",1,()=>bus.ReadByte(address));
                    reject("halfword-width",2,()=>bus.ReadWord(address));
                    reject("quadword-width",8,()=>bus.ReadQuadWord(address));
                    Check("one-payload-ready-read",bus.ReadDoubleWord(address)==1u<<21 && reset.Samples==1
                        && peer.State=="PayloadReady" && peer.Headers==1 && peer.Position==2 && peer.PayloadBytes==0);
                    reject("repeat-ready-read",4,read32);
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

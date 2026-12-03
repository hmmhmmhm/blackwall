namespace Antmicro.Renode.Peripherals.Miscellaneous
{
    using System;
    using System.Collections.Generic;
    using Antmicro.Renode.Core;
    using Antmicro.Renode.Peripherals.CPU;

    public sealed class BlackwallHciHeaderBootContractTest
    {
        public void Attach(IMachine machine)
        {
            var cpu=(CortexM)machine["sysbus.cpu"];
            var guard=(BlackwallG2StartupFixture)machine["sysbus.guard"];
            var reset=(BlackwallEm9305ResetHypothesis)guard.Em9305Reset;
            var peer=reset.HciPeer;
            var bus=machine.SystemBus;
            const uint pc=0x54a264, address=0x40010410, pad=0x400101d4;
            cpu.VectorTableOffset=0x438000;
            cpu.PC=pc;
            cpu.AddHook(pc,(c,a)=>{
                try
                {
                    Action<string,int,Action> reject=(name,width,read)=>{
                        var accesses=guard.AccessCount;
                        var samples=reset.Samples;
                        var state=peer.State;
                        try
                        {
                            read();
                            throw new InvalidOperationException(name+" accepted");
                        }
                        catch(Exception error) when(error.Message.Contains("BLACKWALL unsupported"))
                        {
                            Check(name,guard.AccessCount==accesses+1 && guard.LastWidth==width && guard.LastAddress==address
                                && reset.Samples==samples && peer.State==state && peer.Headers==0 && peer.Payloads==0);
                        }
                    };
                    Action read32=()=>bus.ReadDoubleWord(address);
                    cpu.SetRegister(8,address);
                    guard.GpioConfig.Values[pad]=0x93;
                    reject("unreleased",4,read32);
                    reset.SetReset(false,100);
                    reset.SetReset(true,100);
                    reject("short-reset",4,read32);
                    reset.SetReset(false,101);
                    reset.SetReset(true,102);
                    Check("queued-unknown-cs",peer.State=="Queued" && !peer.CsKnown && peer.ReadyLevel==-1);
                    reject("unknown-cs",4,read32);
                    guard.GpioConfig.Values[0x40010254]=0x103;
                    Check("committed-chip-select",guard.GpioOutput.TryWrite(0x4001044c,1u<<21)
                        && peer.CsKnown && peer.CsHigh && peer.ReadyLevel==1);

                    cpu.PC=pc+4;
                    reject("wrong-pc",4,read32);
                    cpu.PC=pc;
                    cpu.SetRegister(8,address+4);
                    reject("wrong-r8",4,read32);
                    cpu.SetRegister(8,address);
                    Check("wrong-address",!reset.TryRead(address+4,0x93,out _) && reset.Samples==0);
                    guard.GpioConfig.Values[pad]=0x2093;
                    reject("wrong-pad",4,read32);
                    guard.GpioConfig.Values[pad]=0x93;
                    reject("byte-width",1,()=>bus.ReadByte(address));
                    reject("halfword-width",2,()=>bus.ReadWord(address));
                    reject("quadword-width",8,()=>bus.ReadQuadWord(address));

                    Check("queued-read-only",bus.ReadDoubleWord(address)==1u<<21 && reset.Samples==1
                        && peer.State=="Queued" && peer.Headers==0 && peer.Payloads==0 && peer.Position==0);
                    peer.HoldReset();
                    Check("known-cs-invalid-phase",peer.CsKnown && peer.ReadyLevel==-1);
                    reject("unreleased-peer-phase",4,read32);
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
            if(!passed) throw new InvalidOperationException(name);
            Checks.Add(name);
        }

        public bool Finished { get; private set; }
        public string Error { get; private set; }
        public List<string> Checks { get; }=new List<string>();
    }
}

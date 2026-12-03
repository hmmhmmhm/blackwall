"""Verify generated HCI header and strict readiness context on the bus."""

import os
from pathlib import Path
import sys
import tempfile
import unittest

sys.path.insert(0, str(Path(__file__).resolve().parents[1] / 'tools'))
import compare_original_boot_hci_version_reply as hci
from test_renode_gpio156_contract import DRIVER


@unittest.skipUnless(os.getenv('BLACKWALL_RENODE_HCI_VERSION_REPLY_UNIT') == '1', 'requires pinned Renode Docker image')
class RenodeHciVersionReplyBootContract(unittest.TestCase):
    def test_version_reply_guard_and_predecessor_on_real_bus(self):
        profile, stock = hci.original.inputs()
        files = hci.derive(profile, stock, 'faceclaw38')
        driver = DRIVER.replace('BlackwallGpio156ContractTest', 'BlackwallHciVersionWriteConfirmBootContractTest')
        driver = driver.replace('GPIO156_CONTRACT_TEST ', 'HCI_VERSION_REPLY_BOOT_CONTRACT_TEST ')
        with tempfile.TemporaryDirectory(prefix='blackwall-hci-version-write-confirm-unit-') as directory:
            work = Path(directory).resolve()
            fixture = Path(__file__).with_name('renode-hci-version-write-confirm-boot-contract.cs')
            fixture_source=fixture.read_text()
            anchor='            Check("no-current-cpu",!confirmation.TryRead(address,0x93,out _));'
            fixture_source=fixture_source.replace(anchor,anchor+'''
            var secondReply = new BlackwallOriginalBootHciVersionReply(machine,cpu,guard,iom,confirmation,stage=>lineage,versionDigest);
            guard.HciVersionReplyComparison=secondReply;
            Check("second-reply-no-cpu",!secondReply.TryRead(address,0x93,out _) && secondReply.Evidence.Count==0);
''')
            anchor='                    reject("repeated-read",4,read32);'
            fixture_source=fixture_source.replace(anchor,anchor+'''
                    cpu.PC=0x54a6a0;
                    guard.HciReplyReadyComparison=reply;
                    var samples=reset.Samples;
                    var accesses=guard.AccessCount;
                    reject("second-reply-rejects-write-phase",4,read32);
                    Check("second-reply-no-advance",reset.Samples==samples && peer.State=="WriteHeaderReady"
                        && secondReply.Evidence.Count==0 && guard.AccessCount==accesses+1);
                    spi.Start(0x201);
                    spi.Push(0x42);
                    spi.Read(0x108);
                    spi.Start((uint)((versionCommand.Length<<8)|1));
                    for(var offset=0;offset<versionCommand.Length;offset+=4)
                    {
                        uint word=0;
                        for(var i=0;i<Math.Min(4,versionCommand.Length-offset);i++)word|=(uint)versionCommand[offset+i]<<(8*i);
                        spi.Push(word);
                        spi.Read(0x108);
                    }
                    guard.GpioOutput.TryWrite(0x4001044c,1u<<21);
                    Check("second-command-reply-queued",peer.State=="ReplyQueued" && peer.CsHigh
                        && peer.CommandsAccepted==2 && peer.Headers==4 && peer.Frames==4);
                    cpu.SetRegister(0,address);
                    cpu.SetRegister(4,0);
                    cpu.SetRegister(5,0x20048894);
                    cpu.SetRegister(6,0x20048790);
                    cpu.SetRegister(7,0x2004878c);
                    cpu.SetRegister(8,0x2007713c);
                    cpu.SetRegister(9,0);
                    cpu.SetRegister(13,0x20048768);
                    cpu.SetRegister(14,0x4dd51d);
                    bus.WriteDoubleWord(0x20048784,0x54ab05);
                    bus.WriteDoubleWord(0x20048788,0x2004878c);
                    bus.WriteDoubleWord(0x200774ac,0);
                    reject("second-reply-missing-confirm-witness",4,read32);
                    typeof(BlackwallOriginalBootHciVersionWriteReady).GetProperty("After").SetValue(confirmation,
                        new Dictionary<string,object>{{"samples",reset.Samples},{"r0",1ul<<21}});
                    lineage=false;
                    reject("second-reply-wrong-cs-lineage",4,read32);
                    lineage=true;
                    cpu.SetRegister(13,0x20048770);
                    reject("second-reply-wrong-sp",4,read32);
                    cpu.SetRegister(13,0x20048768);
                    bus.WriteDoubleWord(0x20048784,0x54b113);
                    reject("second-reply-first-command-caller",4,read32);
                    bus.WriteDoubleWord(0x20048784,0x54ab05);
                    guard.GpioConfig.Values[pad]=0x2093;
                    reject("second-reply-wrong-pad",4,read32);
                    guard.GpioConfig.Values[pad]=0x93;
                    bus.WriteByte(0x20048894,(byte)(versionCommand[0]^1));
                    reject("second-reply-wrong-command",4,read32);
                    bus.WriteByte(0x20048894,versionCommand[0]);
                    reject("second-reply-byte-width",1,()=>bus.ReadByte(address));
                    reject("second-reply-halfword-width",2,()=>bus.ReadWord(address));
                    reject("second-reply-quadword-width",8,()=>bus.ReadQuadWord(address));
                    Check("second-reply-exact-one-high",bus.ReadDoubleWord(address)==1u<<21
                        && reset.Samples==samples+1 && peer.State=="ReplyQueued" && secondReply.Evidence.Count==1);
                    reject("second-reply-replay",4,read32);
''')
            (work / 'strict.cs').write_bytes(files['strict.cs'] + b'\n' + fixture_source.encode())
            (work / 'board.repl').write_bytes(files['board.repl'])
            (work / 'run.py').write_text(driver)
            (work / 'nop.bin').write_bytes(b'\x00\xbf'*5+b'\xfe\xe7')
            (work / 'probe.resc').write_text(
                'include @/work/strict.cs\nmach create "hci-version-write-confirm-boot-contract"\n'
                'machine LoadPlatformDescription @/work/board.repl\n'
                'sysbus LoadBinary @/work/nop.bin 0x549fd4\n'
                'include @/work/run.py\nquit\n')
            command = ['docker', 'run', '--rm', '--network', 'none', '--memory', '512m',
                       '--cpus', '1', '--pids-limit', '128', '--cap-drop', 'ALL',
                       '--security-opt', 'no-new-privileges',
                       '--mount', f'type=bind,source={work},target=/work,readonly',
                       profile['image_id'], '--disable-gui', '--console', '-p', '-e', 'quit',
                       '/work/probe.resc']
            log = hci.original.execute(command, work, 'renode')
            self.assertIn('HCI_VERSION_REPLY_BOOT_CONTRACT_TEST ', log)
            record = hci.boot.logged_json(log, 'HCI_VERSION_REPLY_BOOT_CONTRACT_TEST ')
            self.assertTrue(record['finished'])
            self.assertIsNone(record['error'], record['checks'])
            self.assertEqual([
                'no-current-cpu','second-reply-no-cpu','unreleased','unknown-cs','initial-cs-low','initial-payload-ready',
                'initial-payload-rejected','reply-queued-known-high','reply-queued-rejected','reply-ready','header-ready',
                'reply-header','reply-payload-phase','payload-high','reply-awaits-release','reply-not-released',
                'reply-consumed','release-high-is-not-write-ready','actual-idle-low','version-write-header-ready',
                'missing-version-predecessor','actual-version-ready-high','preceding-low',
                'wrong-edge-lineage','wrong-pc','wrong-saved-caller','first-command-pointer','wrong-pad',
                'wrong-version-command-hash','byte-width','halfword-width','quadword-width','one-version-confirm-high','repeated-read','second-reply-rejects-write-phase','second-reply-no-advance','second-command-reply-queued',
                'second-reply-missing-confirm-witness','second-reply-wrong-cs-lineage','second-reply-wrong-sp',
                'second-reply-first-command-caller','second-reply-wrong-pad','second-reply-wrong-command',
                'second-reply-byte-width','second-reply-halfword-width','second-reply-quadword-width',
                'second-reply-exact-one-high','second-reply-replay',
            ], record['checks'])


if __name__ == '__main__':
    unittest.main()

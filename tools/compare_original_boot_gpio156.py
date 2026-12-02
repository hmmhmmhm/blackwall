"""Compare exact original boot lanes under matched GPIO156 LOW, budget five."""

from functools import partial
import hashlib
from pathlib import Path

import compare_original_boot_candidate as original

ANCHORS = {
    'stock24': (0x49668c, 0x465ac4, 0x465bc0, 0x2034f09c),
    'faceclaw38': (0x48a7a4, 0x465db4, 0x465eb0, 0x2036d6f4),
}
WINDOW_SHA = 'c957352ea17e9ec903a24b670bbcb7067d5a79d050d85eb994566e900c21b8d6'
RECORD = 'BLACKWALL_GPIO156_COMPARISON '
GUARD_SOURCE = Path(__file__).with_name('renode-original-boot-gpio156.cs')


def replace_once(source, anchor, replacement):
    if source.count(anchor) != 1:
        raise ValueError('Expected one reviewed GPIO156 generation anchor')
    return source.replace(anchor, replacement, 1)


def check_window(main, lane, pin):
    original.verify_bytes(main, pin, lane)
    start = ANCHORS[lane][0] - pin['address']
    if hashlib.sha256(main[start:start + 18]).hexdigest() != WINDOW_SHA:
        raise ValueError('Original GPIO156 consumer instructions differ from their pin')


def derive(profile, components, lane):
    files = original.lane_components(profile, components, lane)
    pc, sample, role, output = ANCHORS[lane]
    model = files['strict.cs'].decode()
    # This replacement runs only in the experiment. RD0 still uses ReadPc.
    original_read = 'return TrySample(LastContextPin,LastContextPc,configured,out value);'
    model = replace_once(model, original_read, '''if(RoleComparison == null)
                return TrySample(LastContextPin,LastContextPc,configured,out value);
            if(!RoleComparison.TryRead(cpu, configured, Reads, out value))return false;
            Reads++;
            return true;''')
    member = '        public bool TrySample(uint pin,uint pc,bool configured,out uint value)'
    model = replace_once(model, member, '        public BlackwallOriginalBootGpio156 RoleComparison { get; set; }\n' + member)
    files['strict.cs'] = (model + '\n' + GUARD_SOURCE.read_text()).encode()
    runtime = files['run.py'].decode()
    anchor = 'start=int(m.ElapsedVirtualTime.TimeElapsed.Ticks)'
    runtime = replace_once(runtime, anchor, f"""from Antmicro.Renode.Peripherals.Miscellaneous import BlackwallOriginalBootGpio156
from System import Func
def role_lineage():
 points=dict((str(p.Label),int(p.Hits)) for p in observer.Points)
 return all(points[label]==1 for label in ('boot-reset','stock-handoff','main-reset'))
role_input=m['sysbus.guard'].GpioRoleInput
role_test=BlackwallOriginalBootGpio156({pc}, {sample | 1}, Func[bool](role_lineage))
role_input.RoleComparison=role_test
observer.AddPoint('gpio156-sample-return',{sample})
observer.AddPoint('gpio156-role-return',{role})
observer.CaptureSram(m,'gpio156-sample-return',{output},1)
""" + anchor)
    end = "Console.WriteLine('BLACKWALL_BOOT_RESET '+json.dumps(result))"
    runtime = replace_once(runtime, end, end + f"""
role_snapshot=next(p.Snapshot for p in observer.Points if str(p.Label)=='gpio156-sample-return')
role_result=dict(level=int(role_input.Level),budget=int(role_input.ReadBudget),accepted=int(role_input.Reads),samples=[[int(x) for x in row] for row in role_test.Samples],snapshot=None if role_snapshot is None else dict(address=int(role_snapshot.Address),sequence=int(role_snapshot.Sequence),words=[int(x) for x in role_snapshot.Words]))
File.WriteAllText('/work-output/gpio156-comparison.json',json.dumps(role_result))
Console.WriteLine({RECORD!r}+json.dumps(role_result))
""")
    original.boot.validate_runtime(runtime)
    files['run.py'] = runtime.encode()
    return files


def prepare(root, lane, profile, components, original_boot, main, *, derive=derive):
    check_window(main, lane, original.main_pin(profile, lane))
    return original.prepare(root, lane, profile, components, original_boot, main, derive=derive)


def verify_role(result, native, pc, sample, role, output, contexts):
    if result['level'] != 0 or result['budget'] != 5:
        raise ValueError('GPIO156 fixture differs from matched LOW/budget-five contract')
    rows = result['samples']
    if result['accepted'] != 5 or len(rows) != 5:
        raise ValueError('Five accepted GPIO156 reads were not observed')
    # Test each actual CPU context and supplied RD4 word, independently of counts.
    if any(row != [pc, sample | 1, 156, 0x40010414, 4, 0x438000, output, 0x93, 0] for row in rows):
        raise ValueError('GPIO156 sample context differs from the original reader')
    events = [row for row in native['events'] if row['label'] in ('gpio156-sample-return', 'gpio156-role-return')]
    expected = [('gpio156-sample-return', sample, 0)] * 5 + [('gpio156-role-return', role, 1)]
    if [(row['label'], row['pc'], row['r0']) for row in events] != expected:
        raise ValueError('Five original GPIO helper returns and LOW role return were not observed')
    if (len(contexts) != 3 or contexts[-1]['sequence'] >= events[0]['sequence']
            or any(a['sequence'] >= b['sequence'] for a, b in zip(events, events[1:]))):
        raise ValueError('GPIO156 observations lack original boot lineage')
    if result['snapshot'] != {'address': output, 'sequence': events[0]['sequence'], 'words': [0]}:
        raise ValueError('Original GPIO output value was not witnessed in guest SRAM')


def audit(folder, profile, components, lane, *, derive=derive):
    report = original.audit(folder, profile, components, lane, derive=derive)
    exports = folder / 'exports'
    pin = original.main_pin(profile, lane)
    for name in ('initial-guest-main.bin', 'guest-main.bin'):
        check_window((exports / name).read_bytes(), lane, pin)
    native = original.boot.read_json(exports / 'boot-reset.json')
    role = original.boot.read_json(exports / 'gpio156-comparison.json')
    if not original.boot.same(role, original.boot.logged_json((folder / 'renode.log').read_text(), RECORD)):
        raise ValueError('GPIO156 evidence differs from the native log')
    try:
        verify_role(role, native, *ANCHORS[lane], report['contexts'])
    except ValueError as error:
        report.update(outcome='evidence-incomplete', gpio156_error=str(error))
    report['gpio156'] = role
    return report


if __name__ == '__main__':
    run_compare = partial(original.compare, prepare_lane=prepare, audit_lane=audit, stream=False)
    raise SystemExit(original.cli(run_compare=run_compare, audit_lane=audit))

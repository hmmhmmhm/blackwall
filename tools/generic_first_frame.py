"""Instrument modeled GPU completions without firmware-specific PC hooks."""
import hashlib
from pathlib import Path

def compose(source):
    text = source
    marker = '                    CompleteScreenHasDetail=min!=max;CompleteScreenAddress=consumer.LastPackingSource;CompleteScreenCaptures++;'
    hook = marker + "\n                    if(FirstDetailedFrame==null){if(InitialPackingBatchCounts.Count<1024)InitialPackingBatchCounts.Add((uint)(consumer.PackingSubmits-packs));else InitialPackingOverflow=true;}\n                    if(FirstPackedFrame==null){FirstPackedFrame=(byte[])CompleteScreenFrameBytes.Clone();FirstPackedGuest=machine.SystemBus.ReadBytes(consumer.LastPackingSource,576*288);FirstPackedBatches=(uint)(consumer.PackingSubmits-packs);FirstPackedIndex=CompleteScreenCaptures;}\n                    if(CompleteScreenHasDetail && FirstDetailedFrame==null){FirstDetailedFrame=(byte[])CompleteScreenFrameBytes.Clone();FirstDetailedGuest=machine.SystemBus.ReadBytes(consumer.LastPackingSource,576*288);FirstDetailedBatches=(uint)(consumer.PackingSubmits-packs);FirstDetailedIndex=CompleteScreenCaptures;}"
    field = '        public byte[] CompleteScreenFrameBytes {get;private set;}=new byte[0];'
    fields = field + "\n        public System.Collections.Generic.List<uint> InitialPackingBatchCounts {get;private set;}=new System.Collections.Generic.List<uint>();\n        public bool InitialPackingOverflow {get;private set;}\n        public byte[] FirstPackedFrame {get;private set;}\n        public byte[] FirstPackedGuest {get;private set;}\n        public uint FirstPackedIndex {get;private set;}\n        public uint FirstPackedBatches {get;private set;}\n        public byte[] FirstDetailedFrame {get;private set;}\n        public byte[] FirstDetailedGuest {get;private set;}\n        public uint FirstDetailedIndex {get;private set;}\n        public uint FirstDetailedBatches {get;private set;}"
    if text.count(marker)!=1 or text.count(field)!=1:raise ValueError('First-frame model anchors do not match')
    return text.replace(marker,hook).replace(field,fields)


def validate(exports, display):
    """Verify the first recorded completions and their same-event guest reads."""
    exports = Path(exports)
    if not isinstance(display, dict):
        raise ValueError('First-frame completion metadata is invalid')
    batches = display.get('initial_packing_batch_counts')
    first = display.get('FirstPacked') or {}
    detailed = display.get('FirstDetailed') or {}
    if not isinstance(first, dict) or not isinstance(detailed, dict):
        raise ValueError('First-frame completion metadata is invalid')
    index = detailed.get('index')
    captures = display.get('captures')
    if (display.get('initial_packing_overflow') is not False or not isinstance(batches, list)
            or type(index) is not int or index < 1 or len(batches) != index
            or type(captures) is not int or captures < index
            or any(type(value) is not int or value != 1 for value in batches)
            or type(first.get('index')) is not int or first['index'] != 1
            or type(first.get('packing_submits_in_batch')) is not int or first['packing_submits_in_batch'] != 1
            or type(detailed.get('packing_submits_in_batch')) is not int or detailed['packing_submits_in_batch'] != 1):
        raise ValueError('First-frame completion sequence is unavailable or ambiguous')
    records = {}
    for label in ('FirstPacked', 'FirstDetailed'):
        frame = (exports / (label + '-frame.bin')).read_bytes()
        guest = (exports / (label + '-guest.bin')).read_bytes()
        if len(frame) != 576 * 288 or frame != guest:
            raise ValueError('First-frame buffer does not match the same-event guest read')
        records[label] = {'index': display[label]['index'], 'sha256': hashlib.sha256(frame).hexdigest(),
                          'size': len(frame), 'minimum': min(frame), 'maximum': max(frame),
                          'same_event_guest_match': True}
    if records['FirstDetailed']['minimum'] == records['FirstDetailed']['maximum']:
        raise ValueError('First detailed frame is uniform')
    return records

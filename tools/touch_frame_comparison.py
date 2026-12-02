"""Strict raw-tick frame selection and byte comparison for touch reports."""

FRAME_BYTES = 576 * 288
MAX_MANUAL_FRAME_CHOICES = 3


def select_pre_post(history, touch_tick):
    """Return nearest strictly earlier/later frames, using recorded sequence for ties."""
    if type(touch_tick) is not int or touch_tick < 0:
        raise ValueError('Touch tick must be a non-negative integer')
    frames = []
    for frame in history:
        ticks, sequence = frame.get('ticks'), frame.get('sequence')
        if type(ticks) is not int or ticks < 0 or type(sequence) is not int or sequence < 0:
            raise ValueError('Invalid frame tick or sequence')
        frames.append(frame)
    before = [f for f in frames if f['ticks'] < touch_tick]
    after = [f for f in frames if f['ticks'] > touch_tick]
    return (max(before, key=lambda f: (f['ticks'], f['sequence'])) if before else None,
            min(after, key=lambda f: (f['ticks'], f['sequence'])) if after else None)


def compare_raw_frames(before, after):
    """Compare two packed 8-bit 576×288 framebuffer byte strings."""
    if before is None or after is None:
        return None
    if len(before) != FRAME_BYTES or len(after) != FRAME_BYTES:
        raise ValueError('Raw frames must each be exactly 576×288 (165,888) bytes')
    return sum(a != b for a, b in zip(before, after))

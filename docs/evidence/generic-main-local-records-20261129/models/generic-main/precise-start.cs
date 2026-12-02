namespace Antmicro.Renode.Peripherals.Miscellaneous
{
    using System;
    using Antmicro.Renode.Core;
    using Antmicro.Renode.Time;
    using Antmicro.Renode.Peripherals.Timers;

    public sealed class BlackwallPreciseStart : Antmicro.Renode.Peripherals.IPeripheral
    {
        public BlackwallPreciseStart(IMachine machine, uint milliseconds)
        {
            if(milliseconds == 0 || milliseconds > 120000)
                throw new ArgumentException("Virtual start must be 1..120000 milliseconds");
            timer = new LimitTimer(machine.ClockSource, 1000000, this, "precise-input-start",
                milliseconds * 1000u, Direction.Ascending, enabled: false,
                workMode: WorkMode.OneShot, eventEnabled: true);
            timer.LimitReached += () => {
                FiredAt = machine.ElapsedVirtualTime.TimeElapsed.Ticks;
                Fired = true;
                machine.Pause();
            };
            timer.Enabled = true;
        }

        public void Cancel() { timer.Enabled = false; }
        public void Reset() { Cancel(); Fired = false; FiredAt = 0; }
        public bool Fired { get; private set; }
        public ulong FiredAt { get; private set; }
        private readonly LimitTimer timer;
    }
}

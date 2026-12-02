namespace Antmicro.Renode.Peripherals.Miscellaneous
{
    using Antmicro.Renode.Core;
    using Antmicro.Renode.Peripherals.Timers;
    using Antmicro.Renode.Time;

    public sealed class BlackwallCandidateInitialStop : IPeripheral
    {
        public BlackwallCandidateInitialStop(IMachine machine, ulong microseconds)
        {
            timer = new LimitTimer(machine.ClockSource, 1000000, this, "candidate-initial-stop",
                microseconds, Direction.Ascending, enabled: false, workMode: WorkMode.OneShot,
                eventEnabled: true);
            timer.LimitReached += () =>
            {
                Fired = true;
                machine.Pause();
            };
            timer.Enabled = true;
        }

        public bool Fired { get; private set; }

        public void Cancel() => timer.Enabled = false;

        public void Reset()
        {
            Cancel();
            Fired = false;
        }

        private readonly LimitTimer timer;
    }
}

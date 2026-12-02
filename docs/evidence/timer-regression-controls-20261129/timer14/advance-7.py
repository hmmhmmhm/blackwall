from Antmicro.Renode.Core import EmulationManager
from Antmicro.Renode.Time import TimeInterval
EmulationManager.Instance.CurrentEmulation.RunFor(TimeInterval.FromMicroseconds(10001))

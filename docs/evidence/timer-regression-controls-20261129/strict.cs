using Antmicro.Renode.Peripherals;
using Antmicro.Renode.Core;
using Antmicro.Renode.Peripherals.Timers;
using Antmicro.Renode.Time;
using Antmicro.Renode.Peripherals.Bus;
using Antmicro.Renode.Peripherals.CPU;
using System.Linq;

namespace Antmicro.Renode.Peripherals.Miscellaneous
{
    public interface IBlackwallMspi1Config : IPeripheral
    {
        bool Owns(ulong address);
        bool TryRead(ulong address, bool ready, out uint value);
        bool TryWrite(ulong address, uint value, bool ready);
        uint Reads { get; }
        uint Writes { get; }
        System.Collections.Generic.IReadOnlyDictionary<uint,uint> Values { get; }
    }
    public interface IBlackwallMspi1Clock : IPeripheral
    {
        uint Read();
        bool TryWrite(uint value);
        uint Value { get; }
        uint Reads { get; }
        uint Writes { get; }
        bool Enabled { get; }
        uint Selection { get; }
    }
    public interface IBlackwallTimer14 : IPeripheral
    {
        bool Owns(ulong address);
        bool TryRead(ulong address,out uint value);
        bool TryWrite(ulong address,uint value);
    }
    public interface IBlackwallStimer : IPeripheral
    {
        bool Owns(ulong address);
        bool TryRead(ulong address,out uint value);
        bool TryWrite(ulong address,uint value);
    }
    // Optional mapped clock model; the startup fixture does not depend on its engine implementation.
    public interface IBlackwallRtc : IPeripheral, IDoubleWordPeripheral
    {
        bool Owns(ulong address);
    }
    public class BlackwallStrictMMIO : IBytePeripheral, IWordPeripheral,
        IDoubleWordPeripheral, IQuadWordPeripheral, IKnownSize
    {
        public BlackwallStrictMMIO(long size, ulong baseAddress)
        {
            Size = size;
            this.baseAddress = baseAddress;
            ClearAccess();
        }

        public virtual void Reset() { ClearAccess(); }

        private void ClearAccess()
        {
            AccessCount = 0;
            LastAddress = 0;
            LastWidth = 0;
            LastValue = 0;
            LastOperation = "none";
        }

        private void Stop(long offset, int width, string operation, ulong value = 0)
        {
            AccessCount++;
            LastAddress = baseAddress + (ulong)offset;
            LastWidth = width;
            LastOperation = operation;
            LastValue = value;
            throw new CpuAbortException($"BLACKWALL unsupported {operation} at 0x{LastAddress:x}, width {width}");
        }

        public byte ReadByte(long offset) { Stop(offset, 1, "read"); return 0; }
        public ushort ReadWord(long offset) { Stop(offset, 2, "read"); return 0; }
        public virtual uint ReadDoubleWord(long offset) { Stop(offset, 4, "read"); return 0; }
        public ulong ReadQuadWord(long offset) { Stop(offset, 8, "read"); return 0; }
        public void WriteByte(long offset, byte value) { Stop(offset, 1, "write", value); }
        public void WriteWord(long offset, ushort value) { Stop(offset, 2, "write", value); }
        public virtual void WriteDoubleWord(long offset, uint value) { Stop(offset, 4, "write", value); }
        public void WriteQuadWord(long offset, ulong value) { Stop(offset, 8, "write", value); }

        public long Size { get; }
        public int AccessCount { get; private set; }
        public ulong LastAddress { get; private set; }
        public int LastWidth { get; private set; }
        public ulong LastValue { get; private set; }
        public string LastOperation { get; private set; }
        protected readonly ulong baseAddress;
    }

    public sealed class BlackwallG2StartupFixture : BlackwallStrictMMIO
    {
        public BlackwallG2StartupFixture(long size, ulong baseAddress, string powerMode = "none", int resetLatch = -1, bool startupControls = false, string shadowInfo1 = "none", string info1Metadata = "none", int chipRevision = -1, bool spotStorage = false, bool memoryStartup = false, bool halStorage = false, bool mramControlStorage = false, bool buckOverrideStorage = false, bool buckStartStorage = false, bool coreLdoReduction = false, bool memLdoSetup = false, int buckStatusFixture = -1, bool prefetchStorage = false, int buckResponse = -1, bool vddfTempcoStorage = false, int mcuClockResponse = -1, bool gfxPowerStorage = false, bool hfrcForceControl = false, bool gpuPowerPreparation = false, int gpuPowerResponse = -1, bool gpuInterruptClear = false, BlackwallG2StartupFixture gpuControlOwner = null, bool gpuIdInitialization = false, bool gpuRingConfiguration = false, int gpuIdentityResponse = -1, bool gpuInitialResets = false, bool gpuRasterInitStorage = false, bool gpuConfigLowResponse = false, int gpuConfigHighHypothesis = -1, int gpuInitialStatusHypothesis = -1, int gpuPowerOffResponse = -1, bool gpuOffSequenceStorage = false, bool gpioConfigStorage = false, bool gpioInterruptIdle = false, bool gpioOutputLatch = false, bool adcInfoZeroFixture = false, bool adcCalibrationControl = false, int adcPowerResponse = -1, bool adcTriggerConfigStorage = false, bool adcDisabledConfigStorage = false, bool adcEnableLatch = false, BlackwallAdcInternalTrigger adcInternalTrigger = null, int adcConstantChannel3 = -1, int adcPowerOffResponse = -1, BlackwallUartAdapter uart1 = null, int uart1PowerResponse = -1, int uart1OffResponse = -1, BlackwallUartAdapter uart0 = null, int uart0PowerResponse = -1, int uart0OffResponse = -1, BlackwallUartAdapter uart2 = null, int uart2PowerResponse = -1, int uart2OffResponse = -1, BlackwallUartAdapter uart3 = null, int uart3PowerResponse = -1, int uart3OffResponse = -1, BlackwallPeripheralPower iom2Power = null, BlackwallPeripheralPower iom4Power = null, BlackwallPeripheralPower iom5Power = null, BlackwallPeripheralPower iom7Power = null, int rtcOselInitial = -1, IBlackwallRtc rtc = null, bool chipInfo = false, int jedecMockPart = -1, long jedecMockCid = -1, BlackwallG2StartupFixture chipInfoOwner = null, IBlackwallStimer stimer = null, BlackwallPeripheralPower mspi1Power = null, IBlackwallMspi1Clock mspi1Clock = null, IBlackwallMspi1Config mspi1Config = null, IBlackwallTimer14 timer14 = null, BlackwallPeripheralPower otpPower = null, BlackwallPeripheralPower cryptoPower = null, int cryptoNvmIdle = -1, BlackwallOtpReadReadiness otpReadReadiness = null, BlackwallOtpSerialSlots otpSerialSlots = null, BlackwallCryptoOtpPowerLifecycle cryptoOtpPowerLifecycle = null, BlackwallGpioRoleInput gpioRoleInput = null, bool uartHcpaStatus = false, bool uartHcpaGate = false)
            : base(size, baseAddress)
        {
            if(prefetchStorage && !startupControls)
                throw new System.ArgumentException("Prefetch storage requires startup controls");
            PrefetchStorage = prefetchStorage;
            if(gpuInterruptClear && gpuPowerResponse==-1)
                throw new System.ArgumentException("GPU IRQ clear requires explicit power response");
            if(gpuIdInitialization && !gpuInterruptClear)
                throw new System.ArgumentException("GPU ID initialization requires IRQ clear");
            if(gpuRingConfiguration && !gpuIdInitialization)
                throw new System.ArgumentException("GPU ring configuration requires ID initialization");
            if(gpuIdentityResponse < -1 || gpuIdentityResponse > 1 || (gpuIdentityResponse!=-1 && !gpuRingConfiguration))
                throw new System.ArgumentException("GPU identity response requires ring configuration and known profile");
            if(gpuInitialResets && gpuIdentityResponse!=1)
                throw new System.ArgumentException("Initial GPU resets require explicit source identity");
            if(gpuRasterInitStorage && !gpuInitialResets)
                throw new System.ArgumentException("Raster init storage requires initial reset controls");
            if(gpuConfigLowResponse && !gpuRasterInitStorage)
                throw new System.ArgumentException("GPU CONFIG observation requires raster trace storage");
            if((gpuConfigHighHypothesis!=-1 && gpuConfigHighHypothesis!=0 && gpuConfigHighHypothesis!=512)
                || (gpuConfigHighHypothesis!=-1 && !gpuConfigLowResponse))
                throw new System.ArgumentException("CONFIGH requires known explicit hypothesis and low response");
            if(gpuInitialStatusHypothesis < -1 || gpuInitialStatusHypothesis > 1
                || (gpuInitialStatusHypothesis!=-1 && gpuConfigHighHypothesis==-1))
                throw new System.ArgumentException("Initial STATUS requires explicit high CONFIG hypothesis");
            if(gpuPowerOffResponse < -1 || gpuPowerOffResponse > 1 || (gpuPowerOffResponse!=-1 && gpuPowerResponse!=1))
                throw new System.ArgumentException("GPU off response requires active power profile");
            if(gpuOffSequenceStorage && gpuPowerOffResponse==-1)
                throw new System.ArgumentException("GPU off sequence requires explicit off response");
            GpuInitialStatusHypothesis=gpuInitialStatusHypothesis;
            GpuConfigLowResponse = gpuConfigLowResponse; GpuConfigHighHypothesis = gpuConfigHighHypothesis;
            GpuRasterInitStorage = gpuRasterInitStorage;
            GpuReset = gpuInitialResets ? new BlackwallGpuInitialReset() : null;
            GpuIdentityProfile = gpuIdentityResponse;
            GpuRing = gpuRingConfiguration ? new BlackwallGpuRingConfiguration() : null;
            GpuIdInitialization = gpuIdInitialization;
            GpuInterruptClear = gpuInterruptClear;
            this.gpuControlOwner = gpuControlOwner;
            if(gpuPowerResponse < -1 || gpuPowerResponse > 1 || (gpuPowerResponse!=-1 && !gpuPowerPreparation))
                throw new System.ArgumentException("GPU response requires preparation and known profile");
            if(gpuPowerPreparation && (!gfxPowerStorage || !hfrcForceControl || mcuClockResponse!=0))
                throw new System.ArgumentException("GPU preparation requires GFX selection and nominal HFRC controls");
            if(hfrcForceControl && mcuClockResponse==-1)
                throw new System.ArgumentException("HFRC force control requires explicit clock response");
            if(gfxPowerStorage && !startupControls)
                throw new System.ArgumentException("GFX power storage requires peripherals-off startup controls");
            GfxPower = gfxPowerStorage ? new BlackwallGfxPowerStorage() : null;
            if(powerMode != "none" && powerMode != "lp" && powerMode != "hp")
                throw new System.ArgumentException("Unknown stable power scenario");
            if(resetLatch < -1 || resetLatch > 0x1fff)
                throw new System.ArgumentException("Reset shadow fixture must fit thirteen bits");
            if(shadowInfo1 != "none" && shadowInfo1 != "mram" && shadowInfo1 != "otp")
                throw new System.ArgumentException("Unknown hypothetical Info1 source");
            if(info1Metadata != "none" && info1Metadata != "zero" && info1Metadata != "erased")
                throw new System.ArgumentException("Only sparse invalid Info1 metadata is supported");
            if(chipRevision != -1 && (chipRevision < 0x21 || chipRevision > 0x24))
                throw new System.ArgumentException("Unsupported synthetic chip revision");
            if(buckOverrideStorage && !spotStorage)
                throw new System.ArgumentException("Ordered buck storage requires SPOT storage");
            if(buckStartStorage && !buckOverrideStorage)
                throw new System.ArgumentException("Buck start storage requires ordered override storage");
            if(buckStatusFixture != -1 && buckStatusFixture != 0 && buckStatusFixture != 2 && buckStatusFixture != 3)
                throw new System.ArgumentException("Unknown buck status fixture");
            if(buckStatusFixture != -1 && !memLdoSetup)
                throw new System.ArgumentException("Buck status fixture requires memory LDO setup");
            BuckStatusFixture = buckStatusFixture;
            if(buckResponse != -1 && buckResponse != 0 && buckResponse != 3)
                throw new System.ArgumentException("Unknown buck response profile");
            if(buckResponse != -1 && (!memLdoSetup || buckStatusFixture != -1))
                throw new System.ArgumentException("Buck response requires setup and excludes single samples");
            if(vddfTempcoStorage && buckResponse == -1)
                throw new System.ArgumentException("VDDF storage requires buck response");
            BuckResponse = buckResponse;
            if(mcuClockResponse < -1 || mcuClockResponse > 3 || (mcuClockResponse!=-1
                && (powerMode=="none" || !halStorage || buckResponse!=3 || !vddfTempcoStorage)))
                throw new System.ArgumentException("MCU clock response requires active buck, VDDF storage and explicit mode");
            if(memLdoSetup && !coreLdoReduction)
                throw new System.ArgumentException("Memory LDO setup requires core LDO reduction storage");
            if(coreLdoReduction && (!buckStartStorage || !halStorage))
                throw new System.ArgumentException("Core LDO reduction requires buck start and HAL fixtures");
            BuckStart = buckStartStorage ? new BlackwallBuckStart() : null;
            BuckOverrideStorage = buckOverrideStorage;
            MramControlStorage = mramControlStorage;
            HalStorage = halStorage ? new BlackwallHalStorage() : null;
            CoreLdo = coreLdoReduction ? new BlackwallCoreLdoReduction(HalStorage,BuckStart) : null;
            MemLdo = memLdoSetup ? new BlackwallMemLdoSetup(HalStorage,BuckStart,CoreLdo) : null;
            VddfTempco = vddfTempcoStorage ? new BlackwallVddfTempco(HalStorage,MemLdo) : null;
            if(rtcOselInitial < -1 || rtcOselInitial > 1)
                throw new System.ArgumentException("RTC OSEL storage requires explicit XT0 or LFRC1 initial request");
            Rtc = rtc;
            Stimer = stimer;
            RtcOsel = rtcOselInitial!=-1 ? new BlackwallMemoryRegister((uint)rtcOselInitial << 7) : null;
            McuClock = mcuClockResponse!=-1 ? new BlackwallMcuClock(HalStorage,powerMode,mcuClockResponse,hfrcForceControl) : null;
            GpuPreparation = gpuPowerPreparation ? new BlackwallGpuPreparation(HalStorage) : null;
            GpuPower = gpuPowerResponse!=-1 ? new BlackwallGpuPower(gpuPowerResponse,gpuPowerOffResponse) : null;
            GpuOffSequence = gpuOffSequenceStorage ? new BlackwallGpuOffSequence(HalStorage) : null;
            if(gpioInterruptIdle && !gpioConfigStorage)
                throw new System.ArgumentException("GPIO interrupt idle requires GPIO config storage");
            GpioConfig = gpioConfigStorage ? new BlackwallGpioConfig() : null;
            GpioInterrupts = gpioInterruptIdle ? new BlackwallGpioInterruptIdle() : null;
            if(gpioOutputLatch && !gpioConfigStorage)
                throw new System.ArgumentException("GPIO output latch requires GPIO config storage");
            GpioOutput = gpioOutputLatch ? new BlackwallGpioOutputLatch(GpioConfig) : null;
            if(gpioRoleInput!=null && GpioConfig==null)
                throw new System.ArgumentException("GPIO role input requires GPIO configuration storage");
            GpioRoleInput=gpioRoleInput;
            MemoryStartup = memoryStartup ? new BlackwallMemoryStartup() : null;
            ChipRevision = chipRevision;
            if(chipInfo && chipRevision==-1) throw new System.ArgumentException("Chip info requires explicit revision hypothesis");
            if((jedecMockPart!=-1 || jedecMockCid!=-1) && !chipInfo) throw new System.ArgumentException("JEDEC mock requires chip info");
            if(chipInfoOwner!=null && (chipInfo || jedecMockPart!=-1 || jedecMockCid!=-1 || chipInfoOwner.ChipInfo==null)) throw new System.ArgumentException("Conflicting or absent chip info owner");
            ChipInfoOwner=chipInfoOwner;
            ChipInfo = chipInfo ? new BlackwallChipIdentity((uint)chipRevision,jedecMockPart,jedecMockCid) : null;
            SpotStorage = spotStorage;
            ShadowInfo1 = shadowInfo1;
            Info1Metadata = info1Metadata;
            if(adcInfoZeroFixture && info1Metadata!="zero")
                throw new System.ArgumentException("ADC info zero fixture requires zero metadata");
            AdcInfo = adcInfoZeroFixture ? new BlackwallAdcInfoZeroFixture() : null;
            AdcCalibrationControl = adcCalibrationControl ? new BlackwallMemoryRegister(1) : null;
            if(adcPowerResponse < -1 || adcPowerResponse > 1 || (adcPowerResponse!=-1 && (gpuPowerResponse==-1 || !adcCalibrationControl)))
                throw new System.ArgumentException("ADC power response requires GPU power and calibration control");
            AdcPower = adcPowerResponse!=-1 ? new BlackwallAdcPower(adcPowerResponse,adcPowerOffResponse) : null;
            if(adcTriggerConfigStorage && adcPowerResponse==-1)
                throw new System.ArgumentException("ADC trigger config requires ADC power response");
            AdcTriggerConfig = adcTriggerConfigStorage ? new BlackwallMemoryRegister(0) : null;
            if(adcDisabledConfigStorage && adcPowerResponse==-1)
                throw new System.ArgumentException("ADC disabled config requires ADC power response");
            if(adcEnableLatch && (!adcDisabledConfigStorage || !adcTriggerConfigStorage))
                throw new System.ArgumentException("ADC enable latch requires disabled config bank and timer config storage");
            AdcDisabledConfig = adcDisabledConfigStorage ? new BlackwallAdcDisabledConfig(adcEnableLatch) : null;
            if(adcInternalTrigger != null && !adcEnableLatch)
                throw new System.ArgumentException("ADC internal trigger requires enable latch");
            AdcInternalTrigger=adcInternalTrigger;
            if(adcConstantChannel3 < -1 || adcConstantChannel3>4095 || (adcConstantChannel3!=-1 && adcInternalTrigger==null))
                throw new System.ArgumentException("ADC constant channel3 requires trigger and code0..4095");
            if(adcPowerOffResponse!=-1 && adcConstantChannel3==-1) throw new System.ArgumentException("ADC power off requires constant scan profile");
            AdcScan=adcConstantChannel3!=-1 ? new BlackwallAdcConstantScan(AdcDisabledConfig,(uint)adcConstantChannel3) : null;
            if(AdcScan!=null) { AdcDisabledConfig.SourceReset=true; AdcInternalTrigger.Scan=AdcScan; }
            AddIomPower(2,iom2Power);
            AddIomPower(4,iom4Power);
            AddIomPower(5,iom5Power);
            AddIomPower(7,iom7Power);
            if(mspi1Power!=null && (AdcPower==null || mspi1Power.Mask!=0x8000u))
                throw new System.ArgumentException("MSPI1 requires matching mask and shared ADC/GPU bank");
            Mspi1Power=mspi1Power;
            if(otpPower!=null && (AdcPower==null || otpPower.Mask!=0x08000000u || (otpPower.OffProfile!=-1 && cryptoOtpPowerLifecycle==null)))
                throw new System.ArgumentException("OTP requires matching mask, shared ADC/GPU bank and no off support");
            OtpPower=otpPower;
            if(cryptoNvmIdle < -1 || cryptoNvmIdle > 1 || (cryptoNvmIdle!=-1 && cryptoPower==null)
                || (cryptoPower!=null && (OtpPower==null || cryptoPower.Mask!=0x200000u || (cryptoPower.OffProfile!=-1 && cryptoOtpPowerLifecycle==null))))
                throw new System.ArgumentException("CRYPTO requires matching power mask, OTP owner, no off support and explicit NVM idle -1/0/1");
            CryptoPower=cryptoPower;CryptoNvmIdle=cryptoNvmIdle;
            if(otpReadReadiness!=null && (!System.Object.ReferenceEquals(otpReadReadiness.OtpPower,OtpPower)
                || !System.Object.ReferenceEquals(otpReadReadiness.CryptoPower,CryptoPower)))
                throw new System.ArgumentException("OTP read readiness requires identical power owners");
            OtpReadReadiness=otpReadReadiness;
            if(cryptoOtpPowerLifecycle!=null && (OtpReadReadiness==null
                || !System.Object.ReferenceEquals(cryptoOtpPowerLifecycle.Readiness,OtpReadReadiness)))
                throw new System.ArgumentException("CRYPTO OTP lifecycle requires identical readiness owner");
            CryptoOtpPowerLifecycle=cryptoOtpPowerLifecycle;
            if(otpSerialSlots!=null && !System.Object.ReferenceEquals(otpSerialSlots.Readiness,OtpReadReadiness))
                throw new System.ArgumentException("OTP serial slots require identical readiness owner");
            OtpSerialSlots=otpSerialSlots;
            Mspi1Clock=mspi1Clock;
            if(mspi1Config!=null && Mspi1Power==null) throw new System.ArgumentException("MSPI1 config requires explicit power owner");
            Mspi1Config=mspi1Config;
            Timer14=timer14;
            AddUart(0,uart0,uart0PowerResponse,uart0OffResponse);
            AddUart(1,uart1,uart1PowerResponse,uart1OffResponse);
            AddUart(2,uart2,uart2PowerResponse,uart2OffResponse);
            AddUart(3,uart3,uart3PowerResponse,uart3OffResponse);
            if(uartHcpaStatus && Uarts.Count!=4)throw new System.ArgumentException("HCPA status requires four explicit UART adapters");
            UartHcpaStatus=uartHcpaStatus;
            if(uartHcpaGate && !uartHcpaStatus)throw new System.ArgumentException("HCPA gate requires shared HCPA status");
            UartHcpaGate=uartHcpaGate;
            PowerMode = powerMode;
            initialLatch = resetLatch;
            StartupControls = startupControls;
            Reset();
        }

        private void AddIomPower(int module,BlackwallPeripheralPower power)
        {
            if(power==null) return;
            if(AdcPower==null || power.Mask!=(1u<<(module+1))) throw new System.ArgumentException("IOM requires matching module mask and shared ADC/GPU bank");
            IomPowers.Add(module,power);
        }

        private void AddUart(int module,BlackwallUartAdapter adapter,int power,int off)
        {
            if((adapter==null)!=(power==-1) || (adapter!=null && (AdcPower==null || adapter.Module!=module)))
                throw new System.ArgumentException("UART adapter requires matching module and ADC/GPU bank");
            if(off < -1 || off > 1 || (off!=-1 && (adapter==null || !adapter.InterruptsEnabled)))
                throw new System.ArgumentException("UART off response requires interrupt model");
            if(adapter==null) return;
            Uarts.Add(module,adapter); UartPowers.Add(module,new BlackwallUartPower(power,off,module));
        }

        public override void Reset()
        {
            base.Reset();
            PowerReads = LatchReads = LatchWrites = 0;
            LatchValue = initialLatch;
            DevicePowerReads = DevicePowerWrites = DebugReads = DebugWrites = 0;
            CorePowerReads = CorePowerWrites = WicReads = WicWrites = 0;
            WicValue = 0;
            ShadowReads = TrackerReads = TrimRevisionReads = Ft1Reads = 0;
            ChipRevisionReads = AcrgReads = AcrgWrites = VrctrlReads = VrctrlWrites = 0;
            if(ChipInfo != null) ChipInfo.Reset();
            AcrgValue = 0x78;
            VrctrlValue = 0;
            if(MemoryStartup != null) MemoryStartup.Reset();
            if(HalStorage != null) HalStorage.Reset();
            MramValue = 2; MramReads = MramWrites = 0;
            BuckOverrideStep = 0;
            BuckStatusReads = 0;
            BuckResponsePhase = "off"; BuckResponseReads = BuckResponseTransitions = 0;
            PrefetchInitialized = false; PrefetchValue = 0; PrefetchReads = PrefetchWrites = 0;
            if(BuckStart != null) BuckStart.Reset();
            if(CoreLdo != null) CoreLdo.Reset();
            if(MemLdo != null) MemLdo.Reset();
            if(VddfTempco != null) VddfTempco.Reset();
            if(McuClock != null) McuClock.Reset();
            if(Rtc != null) Rtc.Reset();
            if(Stimer != null) Stimer.Reset();
            if(RtcOsel != null) { RtcOsel.Value=RtcOsel.InitialValue; RtcOsel.Reads=RtcOsel.Writes=0; }
            if(GpuPreparation != null) GpuPreparation.Reset();
            if(GpuPower != null) GpuPower.Reset();
            if(GpuOffSequence != null) GpuOffSequence.Reset();
            if(GpioConfig != null) GpioConfig.Reset();
            if(GpioInterrupts != null) GpioInterrupts.Reset();
            if(GpioOutput != null) GpioOutput.Reset();
            if(GpioRoleInput != null) GpioRoleInput.Reset();
            if(AdcInfo != null) AdcInfo.Reset();
            if(AdcPower != null) AdcPower.Reset();
            if(AdcCalibrationControl != null) { AdcCalibrationControl.Value=AdcCalibrationControl.InitialValue; AdcCalibrationControl.Reads=AdcCalibrationControl.Writes=0; }
            if(AdcDisabledConfig != null) AdcDisabledConfig.Reset();
            if(AdcInternalTrigger != null) AdcInternalTrigger.Reset();
            if(AdcScan != null) AdcScan.Reset();
            foreach(var pair in Uarts) { pair.Value.Reset(); UartPowers[pair.Key].Reset(); }
            foreach(var power in IomPowers.Values) power.Reset();
            if(Mspi1Power!=null)Mspi1Power.Reset();
            if(OtpPower!=null)OtpPower.Reset();
            if(CryptoPower!=null)CryptoPower.Reset();
            CryptoNvmReads=0;
            if(OtpReadReadiness!=null)OtpReadReadiness.Reset();
            if(OtpSerialSlots!=null)OtpSerialSlots.Reset();
            if(Mspi1Clock!=null)Mspi1Clock.Reset();
            if(Mspi1Config!=null)Mspi1Config.Reset();
            if(Timer14!=null)Timer14.Reset();
            AdcTriggerConfigured=false; AdcTriggerPowerBlocks=0;
            if(AdcTriggerConfig != null) { AdcTriggerConfig.Value=0; AdcTriggerConfig.Reads=AdcTriggerConfig.Writes=0; }
            GpuInterruptClears = 0;
            GpuIdInitialized = false;
            GpuIdentityReads = 0;
            GpuRasterInitStored = false;
            GpuConfigLowReads = GpuConfigHighReads = GpuInitialStatusReads = 0;
            if(GpuReset != null) GpuReset.Reset();
            if(GpuRing != null) GpuRing.Reset();
            if(GfxPower != null) GfxPower.Reset();
        }

        public override uint ReadDoubleWord(long offset)
        {
            var address = baseAddress + (ulong)offset;
            if(Timer14!=null && Timer14.Owns(address))
            {
                if(Timer14.TryRead(address,out var timer14Value))return timer14Value;
                return base.ReadDoubleWord(offset);
            }
            if(Stimer!=null && Stimer.Owns(address))
            {
                if(Stimer.TryRead(address,out var stimerValue))return stimerValue;
                return base.ReadDoubleWord(offset);
            }
            if(Rtc != null && Rtc.Owns(address)) return Rtc.ReadDoubleWord((long)(address-0x40004800));
            if(GpioRoleInput!=null && GpioRoleInput.Owns(address))
            {
                uint cfg;
                if(GpioRoleInput.TryRead(address,GpioConfig.Values.TryGetValue(0x40010270,out cfg) && cfg==0x93,out var inputValue))return inputValue;
                return base.ReadDoubleWord(offset);
            }
            if(GpioOutput != null && GpioOutput.Owns(address))
            {
                if(GpioOutput.TryRead(address,out var outputValue)) return outputValue;
                return base.ReadDoubleWord(offset);
            }
            if(GpioInterrupts != null && GpioInterrupts.Owns(address))
            {
                if(GpioInterrupts.TryRead(address,out var irqValue)) return irqValue;
                return base.ReadDoubleWord(offset);
            }
            if(GpioConfig != null && GpioConfig.Owns(address))
            {
                if(GpioConfig.TryRead(address,out var pinValue)) return pinValue;
                return base.ReadDoubleWord(offset);
            }
            if(AdcCalibrationControl != null && address==0x4002010c)
            { AdcCalibrationControl.Reads++; return AdcCalibrationControl.Value; }
            var gpuControl = gpuControlOwner ?? this;
            if(gpuControl.Mspi1Config!=null && gpuControl.Mspi1Config.Owns(address))
            {
                if(gpuControl.Mspi1Config.TryRead(address,gpuControl.Mspi1Power.Phase=="on",out var mspiValue))return mspiValue;
                return base.ReadDoubleWord(offset);
            }
            foreach(var pair in gpuControl.Uarts)
            {
                if(!pair.Value.Owns(address)) continue;
                if(pair.Value.TryRead(address,gpuControl.UartPowers[pair.Key].Phase=="on",out var uartValue)) return uartValue;
                return base.ReadDoubleWord(offset);
            }
            if(gpuControl.AdcScan!=null && gpuControl.AdcScan.Owns(address))
            {
                if(gpuControl.AdcPower.Phase=="on" && gpuControl.AdcScan.TryRead(address,out var scanValue)) return scanValue;
                return base.ReadDoubleWord(offset);
            }
            if(gpuControl.AdcDisabledConfig != null && gpuControl.AdcDisabledConfig.Owns(address))
            {
                if(gpuControl.AdcDisabledConfig.TryRead(address,gpuControl.AdcPower.Phase=="on",out var adcConfig)) return adcConfig;
                return base.ReadDoubleWord(offset);
            }
            if(gpuControl.AdcTriggerConfig != null && address==0x40038040)
            {
                if(gpuControl.AdcPower.Phase!="on") { gpuControl.AdcTriggerPowerBlocks++; return base.ReadDoubleWord(offset); }
                if(!gpuControl.AdcTriggerConfigured) return base.ReadDoubleWord(offset);
                gpuControl.AdcTriggerConfig.Reads++; return gpuControl.AdcTriggerConfig.Value;
            }
            if(gpuControl.GpuConfigLowResponse && gpuControl.GpuRasterInitStored && gpuControl.GpuPower.Phase=="on")
            {
                if(address==0x400901f0) { gpuControl.GpuConfigLowReads++; return 0xf4030105u; }
                if(address==0x400900fc && gpuControl.GpuInitialStatusHypothesis!=-1
                    && gpuControl.GpuRing.StepsCompleted==3 && gpuControl.GpuReset.StepsCompleted==2)
                { gpuControl.GpuInitialStatusReads++; return (uint)gpuControl.GpuInitialStatusHypothesis; }
                if(address==0x400901f4 && gpuControl.GpuConfigHighHypothesis!=-1)
                { gpuControl.GpuConfigHighReads++; return (uint)gpuControl.GpuConfigHighHypothesis; }
            }
            if(gpuControl.GpuIdentityProfile!=-1 && address==0x400901ec && gpuControl.GpuPower.Phase=="on"
                && gpuControl.GpuRing.StepsCompleted==3)
            { gpuControl.GpuIdentityReads++; return gpuControl.GpuIdentityProfile==1 ? 0x86362000u : 0u; }
            if(address==0x400c1f10 && gpuControl.CryptoPower!=null && gpuControl.CryptoNvmIdle!=-1
                && gpuControl.CryptoPower.Phase=="on" && gpuControl.OtpPower.Phase=="on")
            { gpuControl.CryptoNvmReads++;return (uint)gpuControl.CryptoNvmIdle; }
            if(gpuControl.OtpReadReadiness!=null && gpuControl.OtpReadReadiness.Owns(address))
            {
                if(gpuControl.OtpReadReadiness.TryRead(address,out var readyValue))return readyValue;
                return base.ReadDoubleWord(offset);
            }
            if(gpuControl.OtpSerialSlots!=null && gpuControl.OtpSerialSlots.Owns(address))
            {
                if(gpuControl.OtpSerialSlots.TryRead(address,out var slotValue))return slotValue;
                return base.ReadDoubleWord(offset);
            }
            if(RtcOsel != null && address==0x4000400c) { RtcOsel.Reads++; return RtcOsel.Value; }
            if(Mspi1Clock!=null && address==0x40004110) return Mspi1Clock.Read();
            if(McuClock != null)
            {
                if(address==0x40004030) return McuClock.ReadClock();
                if(address==0x40021000) { PowerReads++; return McuClock.ReadMode(); }
            }
            if(GfxPower != null && GfxPower.TryRead(address,out var gfxValue)) return gfxValue;
            if((Uarts.Count!=0 || IomPowers.Count!=0 || Mspi1Power!=null || OtpPower!=null || CryptoPower!=null) && (address==0x40021004 || address==0x40021008))
            {
                uint uartWord=0;
                if(address==0x40021004)
                {
                    foreach(var power in UartPowers.Values) uartWord|=power.RequestWord;
                    foreach(var power in IomPowers.Values) uartWord|=power.RequestWord;
                    if(Mspi1Power!=null)uartWord|=Mspi1Power.RequestWord;
                    if(OtpPower!=null)uartWord|=OtpPower.RequestWord;
                    if(CryptoPower!=null)uartWord|=CryptoPower.RequestWord;
                    DevicePowerReads++; return GpuPower.ReadEnable()|AdcPower.RequestWord|uartWord;
                }
                if(!AdcPower.TryReadStatus(AdcCalibrationControl.Value==0,out var adcStatus3)) return base.ReadDoubleWord(offset);
                foreach(var pair in UartPowers)
                {
                    var previous=pair.Value.Phase; uartWord|=pair.Value.ReadStatus();
                    if(previous=="off-requested" && pair.Value.Phase=="powered-off")
                    {
                        Uarts[pair.Key].PowerDown();
                        if(UartHcpaGate && !UartPowers.Values.Any(p => p.RequestWord!=0))
                            foreach(var gated in UartPowers)
                                if(gated.Value.CompleteSharedPowerOff())Uarts[gated.Key].PowerDown();
                    }
                }
                if(UartHcpaStatus && uartWord!=0)uartWord=0x1e00;
                foreach(var power in IomPowers.Values) uartWord|=power.ReadStatus();
                if(Mspi1Power!=null)uartWord|=Mspi1Power.ReadStatus();
                if(OtpPower!=null)uartWord|=OtpPower.ReadStatus();
                if(CryptoPower!=null)uartWord|=CryptoPower.ReadStatus();
                DevicePowerReads++; return GpuPower.ReadStatus()|adcStatus3|uartWord;
            }
            if(AdcPower != null && (address==0x40021004 || address==0x40021008))
            {
                if(address==0x40021004) { DevicePowerReads++; return GpuPower.ReadEnable()|AdcPower.RequestWord; }
                if(!AdcPower.TryReadStatus(AdcCalibrationControl.Value==0,out var adcStatus)) return base.ReadDoubleWord(offset);
                DevicePowerReads++; return GpuPower.ReadStatus()|adcStatus;
            }
            if(GpuPower != null && (address==0x40021004 || address==0x40021008))
            { DevicePowerReads++; return address==0x40021004 ? GpuPower.ReadEnable() : GpuPower.ReadStatus(); }
            if(PrefetchStorage && address == 0xe001e004)
            {
                if(!PrefetchInitialized) return base.ReadDoubleWord(offset);
                PrefetchReads++; return PrefetchValue;
            }
            if(BuckStart != null)
            {
                if(BuckStart.EnableRequested && address == 0x40021108)
                {
                    if(BuckResponse != -1 && MemLdo != null && MemLdo.StepsCompleted == 2)
                    {
                        if(BuckResponsePhase == "requested")
                        { BuckResponsePhase = BuckResponse == 3 ? "active" : "stuck-off"; BuckResponseTransitions++; }
                        BuckResponseReads++; return (uint)BuckResponse << 4;
                    }
                    if(BuckStatusFixture != -1 && MemLdo != null && MemLdo.StepsCompleted == 2 && BuckStatusReads == 0)
                    { BuckStatusReads++; return (uint)BuckStatusFixture << 4; }
                    return base.ReadDoubleWord(offset);
                }
                if(BuckStart.TryRead(address,out var startValue)) return startValue;
            }
            if(MramControlStorage && address == 0x400211c8) { MramReads++; return MramValue; }
            if(HalStorage != null && HalStorage.TryRead(address,out var halValue)) return halValue;
            if(MemoryStartup != null && MemoryStartup.TryRead(address,out var memoryValue)) return memoryValue;
            var chipSource=ChipInfoOwner ?? this;
            if(chipSource.ChipInfo != null && chipSource.ChipInfo.TryRead(address,out var chipWord))
            { if(address==0x4002000c) chipSource.ChipRevisionReads++; return chipWord; }
            if(address == 0x4002000c && ChipRevision != -1) { ChipRevisionReads++; return (uint)ChipRevision; }
            if(SpotStorage)
            {
                if(address == 0x40020028) { AcrgReads++; return AcrgValue; }
                if(address == 0x40020060) { VrctrlReads++; return VrctrlValue; }
            }
            if(address == 0x400201bc && ShadowInfo1 != "none")
            {
                ShadowReads++;
                return ShadowInfo1 == "otp" ? 9u : 1u;
            }
            if(AdcInfo != null && AdcInfo.TryRead(address,out var adcInfoValue)) return adcInfoValue;
            if(Info1Metadata != "none")
            {
                if(address == 0x42003240) { TrackerReads++; return MetadataValue; }
                if(address == 0x42003310) { TrimRevisionReads++; return MetadataValue; }
                if(address == 0x42003314) { Ft1Reads++; return MetadataValue; }
            }
            if(StartupControls)
            {
                if(address == 0x40021004 || address == 0x40021008) { DevicePowerReads++; return 0; }
                if(address == 0x40020250) { DebugReads++; return 0; }
                if(address == 0xe001e300) { CorePowerReads++; return 0; }
                if(address == 0x4002021c) { WicReads++; return WicValue; }
            }
            if(address == 0x40021000 && PowerMode != "none")
            {
                PowerReads++;
                return PowerMode == "lp" ? 0xdu : 0x16u;
            }
            if(address == 0x4000885c && initialLatch >= 0)
            {
                LatchReads++;
                return (uint)LatchValue;
            }
            return base.ReadDoubleWord(offset);
        }

        public override void WriteDoubleWord(long offset, uint value)
        {
            var address = baseAddress + (ulong)offset;
            if(Timer14!=null && Timer14.Owns(address))
            {
                if(!Timer14.TryWrite(address,value))base.WriteDoubleWord(offset,value);
                return;
            }
            if(Stimer!=null && Stimer.Owns(address))
            {
                if(!Stimer.TryWrite(address,value))base.WriteDoubleWord(offset,value);
                return;
            }
            if(Rtc != null && Rtc.Owns(address)) { Rtc.WriteDoubleWord((long)(address-0x40004800),value); return; }
            var chipSource=ChipInfoOwner ?? this;
            if(chipSource.ChipInfo != null && chipSource.ChipInfo.Owns(address)) { base.WriteDoubleWord(offset,value); return; }
            if(GpioOutput != null && GpioOutput.Owns(address))
            {
                if(!GpioOutput.TryWrite(address,value)) base.WriteDoubleWord(offset,value);
                return;
            }
            if(GpioInterrupts != null && GpioInterrupts.Owns(address))
            {
                if(!GpioInterrupts.TryWrite(address,value)) base.WriteDoubleWord(offset,value);
                return;
            }
            if(GpioConfig != null && GpioConfig.Owns(address))
            {
                if(!GpioConfig.TryWrite(address,value)) base.WriteDoubleWord(offset,value);
                return;
            }
            if(AdcCalibrationControl != null && address==0x4002010c)
            {
                if((value&~1u)!=0) base.WriteDoubleWord(offset,value);
                else { AdcCalibrationControl.Value=value; AdcCalibrationControl.Writes++; }
                return;
            }
            var gpuControl = gpuControlOwner ?? this;
            if(gpuControl.Mspi1Config!=null && gpuControl.Mspi1Config.Owns(address))
            {
                if(!gpuControl.Mspi1Config.TryWrite(address,value,gpuControl.Mspi1Power.Phase=="on"))base.WriteDoubleWord(offset,value);
                return;
            }
            foreach(var pair in gpuControl.Uarts)
            {
                if(!pair.Value.Owns(address)) continue;
                if(!pair.Value.TryWrite(address,value,gpuControl.UartPowers[pair.Key].Phase=="on")) base.WriteDoubleWord(offset,value);
                return;
            }
            if(gpuControl.AdcScan!=null && gpuControl.AdcScan.Owns(address))
            {
                if(gpuControl.AdcPower.Phase!="on" || !gpuControl.AdcScan.TryWrite(address,value)) base.WriteDoubleWord(offset,value);
                return;
            }
            if(gpuControl.AdcDisabledConfig != null && gpuControl.AdcDisabledConfig.Owns(address))
            {
                if(!gpuControl.AdcDisabledConfig.TryWrite(address,value,gpuControl.AdcPower.Phase=="on",gpuControl.AdcTriggerConfigured)) base.WriteDoubleWord(offset,value);
                return;
            }
            if(gpuControl.AdcTriggerConfig != null && address==0x40038040)
            {
                if(gpuControl.AdcPower.Phase!="on") { gpuControl.AdcTriggerPowerBlocks++; base.WriteDoubleWord(offset,value); }
                else if((value&0x80000000u)!=0 && gpuControl.AdcInternalTrigger != null)
                {
                    if(!gpuControl.AdcTriggerConfigured || gpuControl.AdcDisabledConfig==null || !gpuControl.AdcDisabledConfig.Enabled
                        || !gpuControl.AdcInternalTrigger.TryStart(value,gpuControl.AdcTriggerConfig.Value,gpuControl.AdcDisabledConfig.Values[0x40038000])) base.WriteDoubleWord(offset,value);
                    else { gpuControl.AdcTriggerConfig.Value=value; gpuControl.AdcTriggerConfig.Writes++; }
                }
                else if(gpuControl.AdcScan!=null && gpuControl.AdcTriggerConfigured && value==(gpuControl.AdcTriggerConfig.Value&~0x80000000u)
                    && gpuControl.AdcInternalTrigger.TryStop())
                { gpuControl.AdcTriggerConfig.Value=value; gpuControl.AdcTriggerConfig.Writes++; gpuControl.AdcDisabledConfig.StopAllowed=true; }
                else if(gpuControl.AdcDisabledConfig != null && gpuControl.AdcDisabledConfig.Enabled) base.WriteDoubleWord(offset,value);
                else if((value&~0x703ffu)!=0) base.WriteDoubleWord(offset,value);
                else { gpuControl.AdcTriggerConfig.Value=value; gpuControl.AdcTriggerConfig.Writes++; gpuControl.AdcTriggerConfigured=true; }
                return;
            }
            if(gpuControl.GpuRing != null && (address==0x400900ec || address==0x400900f0 || address==0x400900f4))
            {
                if(!gpuControl.GpuRing.TryWrite(address,value,gpuControl.GpuPower.Phase=="on" && gpuControl.GpuIdInitialized))
                    base.WriteDoubleWord(offset,value);
                return;
            }
            if(gpuControl.GpuRasterInitStorage && address==0x40090388 && value==1
                && gpuControl.GpuPower.Phase=="on" && gpuControl.GpuReset.StepsCompleted==2 && !gpuControl.GpuRasterInitStored)
            { gpuControl.GpuRasterInitStored=true; return; }
            if(gpuControl.GpuReset != null && (address==0x400900e8 || address==0x400900fc))
            {
                if(!gpuControl.GpuReset.TryWrite(address,value,gpuControl.GpuPower.Phase=="on"
                    && gpuControl.GpuIdentityReads>0 && gpuControl.GpuRing.StepsCompleted==3))
                    base.WriteDoubleWord(offset,value);
                return;
            }
            if(gpuControl.GpuIdInitialization && address==0x40090148 && value==0
                && gpuControl.GpuPower.Phase=="on" && gpuControl.GpuInterruptClears>0 && !gpuControl.GpuIdInitialized)
            { gpuControl.GpuIdInitialized = true; return; }
            if(gpuControl.GpuInterruptClear && address==0x400900f8 && value==0 && gpuControl.GpuPower.Phase=="on")
            { gpuControl.GpuInterruptClears++; return; }
            if((Uarts.Count!=0 || IomPowers.Count!=0 || Mspi1Power!=null || OtpPower!=null || CryptoPower!=null) && address==0x40021004)
            {
                var gx=value&0x40000u; var ad=value&0x2000u;
                var gc=gx!=GpuPower.RequestWord; var ac=ad!=AdcPower.RequestWord;
                var mc=Mspi1Power!=null && (value&Mspi1Power.Mask)!=Mspi1Power.RequestWord;
                var oc=OtpPower!=null && (value&OtpPower.Mask)!=OtpPower.RequestWord;
                var cc=CryptoPower!=null && (value&CryptoPower.Mask)!=CryptoPower.RequestWord;
                uint allowed=0x42000; int changes=System.Convert.ToInt32(gc)+System.Convert.ToInt32(ac)+System.Convert.ToInt32(mc)+System.Convert.ToInt32(oc)+System.Convert.ToInt32(cc); int changedUart=-1; int changedIom=-1;
                if(Mspi1Power!=null)allowed|=Mspi1Power.Mask;
                if(OtpPower!=null)allowed|=OtpPower.Mask;
                if(CryptoPower!=null)allowed|=CryptoPower.Mask;
                foreach(var pair in UartPowers)
                {
                    allowed|=pair.Value.Mask;
                    if((value&pair.Value.Mask)!=pair.Value.RequestWord) { changes++; changedUart=pair.Key; }
                }
                foreach(var pair in IomPowers)
                {
                    allowed|=pair.Value.Mask;
                    if((value&pair.Value.Mask)!=pair.Value.RequestWord) { changes++; changedIom=pair.Key; }
                }
                var accepted=(value&~allowed)==0 && changes<=1;
                if(accepted && gc) accepted=GpuPower.TryWrite(gx,GpuPreparation.Complete);
                else if(accepted && ac) accepted=AdcPower.TryWrite(ad,AdcCalibrationControl.Value==0 && BuckResponsePhase=="active",AdcScan!=null && !AdcDisabledConfig.Enabled && AdcScan.Count==0 && AdcInternalTrigger.Phase=="stopped");
                else if(accepted && changedUart!=-1)
                {
                    var power=UartPowers[changedUart];
                    var held=UartPowers.Any(p => p.Key!=changedUart && p.Value.Phase=="on" && p.Value.RequestWord==p.Value.Mask && p.Value.StatusWord==p.Value.Mask);
                    accepted=UartHcpaGate
                        ? power.TryWriteShared(value&power.Mask,BuckResponsePhase=="active",Uarts[changedUart].Quiescent,held)
                        : power.TryWrite(value&power.Mask,BuckResponsePhase=="active",Uarts[changedUart].Quiescent);
                }
                else if(accepted && changedIom!=-1) accepted=IomPowers[changedIom].TryWrite(value&IomPowers[changedIom].Mask,BuckResponsePhase=="active",IomPowers[changedIom].CanShutdown());
                else if(accepted && mc) accepted=Mspi1Power.TryWrite(value&Mspi1Power.Mask,BuckResponsePhase=="active",Mspi1Power.CanShutdown());
                else if(accepted && oc) accepted=OtpPower.TryWrite(value&OtpPower.Mask,BuckResponsePhase=="active",CryptoOtpPowerLifecycle!=null && CryptoOtpPowerLifecycle.CanShutdownOtp());
                else if(accepted && cc) accepted=CryptoPower.TryWrite(value&CryptoPower.Mask,BuckResponsePhase=="active" && OtpPower.Phase=="on",CryptoOtpPowerLifecycle!=null && CryptoOtpPowerLifecycle.CanShutdownCrypto());
                if(accepted) DevicePowerWrites++; else base.WriteDoubleWord(offset,value);
                return;
            }
            if(AdcPower != null && address==0x40021004)
            {
                var gpuNext=value&0x40000u; var adcNext=value&0x2000u;
                var gpuChanged=gpuNext!=GpuPower.RequestWord;var adcChanged=adcNext!=AdcPower.RequestWord;
                var accepted=(value&~0x42000u)==0 && !(gpuChanged && adcChanged);
                if(accepted && gpuChanged) accepted=GpuPower.TryWrite(gpuNext,GpuPreparation.Complete);
                else if(accepted && adcChanged) accepted=AdcPower.TryWrite(adcNext,AdcCalibrationControl.Value==0 && BuckResponsePhase=="active",AdcScan!=null && !AdcDisabledConfig.Enabled && AdcScan.Count==0 && AdcInternalTrigger.Phase=="stopped");
                if(accepted) DevicePowerWrites++; else base.WriteDoubleWord(offset,value);
                return;
            }
            if(GpuPower != null && address==0x40021004)
            {
                if(GpuPower.TryWrite(value,GpuPreparation.Complete)) DevicePowerWrites++;
                else base.WriteDoubleWord(offset,value);
                return;
            }
            if(GpuOffSequence != null && GpuPower.EpochRetired && GpuOffSequence.Owns(address))
            {
                if(!GpuOffSequence.TryWrite(address,value,GpuPower.Phase=="powered-off"
                    && GpuPreparation.Complete && BuckResponsePhase=="active"))
                    base.WriteDoubleWord(offset,value);
                return;
            }
            if(GpuPreparation != null)
            {
                var ready=BuckResponsePhase=="active" && VddfTempco.Applied && GfxPower.Selection==1
                    && GfxPower.Request==3 && McuClock.ModeWord==22 && McuClock.HfrcForced && (McuClock.MiscWord&32)!=0;
                if(GpuPreparation.TryWrite(address,value,ready)) return;
                if(GpuPreparation.StepsCompleted>0 && GpuPreparation.Owns(address))
                { base.WriteDoubleWord(offset,value); return; }
            }
            if(RtcOsel != null && address==0x4000400c)
            {
                if((value&~0x80u)!=0) base.WriteDoubleWord(offset,value);
                else { RtcOsel.Value=value; RtcOsel.Writes++; }
                return;
            }
            if(Mspi1Clock!=null && address==0x40004110)
            {
                if(!Mspi1Clock.TryWrite(value)) base.WriteDoubleWord(offset,value);
                return;
            }
            if(GfxPower != null && GfxPower.TryWrite(address,value,BuckResponsePhase=="active")) return;
            if(McuClock != null && McuClock.TryWrite(address,value,BuckResponsePhase=="active")) return;
            if(VddfTempco != null && VddfTempco.TryWrite(address,value,BuckResponsePhase == "active")) return;
            if(PrefetchStorage && address == 0xe001e004 && (value & ~0x3ffu) == 0)
            { PrefetchValue=value; PrefetchInitialized=true; PrefetchWrites++; return; }
            if(MemLdo != null && MemLdo.TryWrite(address,value)) return;
            if(CoreLdo != null && CoreLdo.TryWrite(address,value)) return;
            if(BuckStart != null && BuckStart.TryWrite(address,value,BuckOverrideComplete))
            {
                if(BuckStart.EnableRequested && BuckResponse != -1)
                { BuckResponsePhase = "requested"; BuckResponseTransitions++; }
                return;
            }
            if(MramControlStorage && address == 0x400211c8 && (value == 6 || value == MramValue))
            { MramValue = value; MramWrites++; return; }
            if(Uarts.Count!=0 && address==0x400201b0 && HalStorage!=null)
            {
                BlackwallUartAdapter target=null; int candidates=0;
                foreach(var pair in Uarts)
                {
                    var ready=UartPowers[pair.Key].Phase=="on" && MemLdo!=null && MemLdo.StepsCompleted==2;
                    if(pair.Value.CanClockSpare(HalStorage.Registers[address],value,ready)) { target=pair.Value; candidates++; }
                }
                if(candidates==1 && target.TryClockSpare(HalStorage.Registers[address],value,true)) return;
            }
            if(HalStorage != null && HalStorage.TryWrite(address,value)) return;
            if(MemoryStartup != null && MemoryStartup.TryWrite(address,value)) return;
            if(SpotStorage)
            {
                if(address == 0x40020028 && (value == 0x78 || value == 0x79))
                { AcrgValue = value; AcrgWrites++; return; }
                if(address == 0x40020060 && BuckOverrideStorage)
                {
                    var legacy = BuckOverrideStep == 0 && (value == 0 || value == 0x8000 || value == 0xc000 || value == 0xe000);
                    var ordered = BuckOverrideStep < BuckSteps.Length && value == BuckSteps[BuckOverrideStep]
                        && (BuckOverrideStep > 0 || VrctrlValue == 0xe000);
                    if(legacy || ordered)
                    {
                        VrctrlValue = value; VrctrlWrites++;
                        if(ordered) BuckOverrideStep++;
                        return;
                    }
                    base.WriteDoubleWord(offset,value);
                    return;
                }
                if(address == 0x40020060 && (value == 0 || value == 0x8000 || value == 0xc000 || value == 0xe000))
                { VrctrlValue = value; VrctrlWrites++; return; }
            }
            if(StartupControls)
            {
                if(address == 0x40021004 && value == 0) { DevicePowerWrites++; return; }
                if(address == 0x40020250 && value == 0) { DebugWrites++; return; }
                if(address == 0xe001e300 && value == 0) { CorePowerWrites++; return; }
                if(address == 0x4002021c && value <= 1) { WicWrites++; WicValue = value; return; }
            }
            if(baseAddress + (ulong)offset == 0x4000885c && initialLatch >= 0
                && (LatchValue & 2) != 0 && value == ((uint)LatchValue & ~4u))
            {
                LatchValue = (int)value;
                LatchWrites++;
                return;
            }
            base.WriteDoubleWord(offset, value);
        }

        public BlackwallCoreLdoReduction CoreLdo { get; }
        public BlackwallMemLdoSetup MemLdo { get; }
        public bool PrefetchStorage { get; }
        public bool PrefetchInitialized { get; private set; }
        public uint PrefetchValue { get; private set; }
        public int PrefetchReads { get; private set; }
        public int PrefetchWrites { get; private set; }
        public int BuckStatusFixture { get; }
        public int BuckResponse { get; }
        public string BuckResponsePhase { get; private set; }
        public int BuckResponseReads { get; private set; }
        public int BuckResponseTransitions { get; private set; }
        public BlackwallVddfTempco VddfTempco { get; }
        public BlackwallMcuClock McuClock { get; }
        // Request latch only: actual oscillator/silicon effects are deliberately unknown.
        public BlackwallMemoryRegister RtcOsel { get; }
        public IBlackwallRtc Rtc { get; }
        public IBlackwallStimer Stimer { get; }
        public BlackwallGfxPowerStorage GfxPower { get; }
        public BlackwallGpuPreparation GpuPreparation { get; }
        public BlackwallGpuOffSequence GpuOffSequence { get; }
        public BlackwallGpioConfig GpioConfig { get; }
        public BlackwallGpioInterruptIdle GpioInterrupts { get; }
        public BlackwallGpioOutputLatch GpioOutput { get; }
        public BlackwallGpioRoleInput GpioRoleInput { get; }
        public BlackwallAdcInfoZeroFixture AdcInfo { get; }
        public BlackwallMemoryRegister AdcCalibrationControl { get; }
        public BlackwallAdcPower AdcPower { get; }
        public System.Collections.Generic.SortedDictionary<int,BlackwallUartAdapter> Uarts { get; } = new System.Collections.Generic.SortedDictionary<int,BlackwallUartAdapter>();
        public bool UartHcpaStatus { get; }
        public bool UartHcpaGate { get; }
        public System.Collections.Generic.SortedDictionary<int,BlackwallUartPower> UartPowers { get; } = new System.Collections.Generic.SortedDictionary<int,BlackwallUartPower>();
        public System.Collections.Generic.SortedDictionary<int,BlackwallPeripheralPower> IomPowers { get; } = new System.Collections.Generic.SortedDictionary<int,BlackwallPeripheralPower>();
        public BlackwallPeripheralPower Mspi1Power { get; }
        public BlackwallPeripheralPower OtpPower { get; }
        public BlackwallPeripheralPower CryptoPower { get; }
        public int CryptoNvmIdle { get; }
        public int CryptoNvmReads { get; private set; }
        public BlackwallOtpReadReadiness OtpReadReadiness { get; }
        public BlackwallOtpSerialSlots OtpSerialSlots { get; }
        public BlackwallCryptoOtpPowerLifecycle CryptoOtpPowerLifecycle { get; }
        public IBlackwallMspi1Clock Mspi1Clock { get; }
        public IBlackwallMspi1Config Mspi1Config { get; }
        public IBlackwallTimer14 Timer14 { get; }
        public BlackwallAdcInternalTrigger AdcInternalTrigger { get; }
        public BlackwallAdcConstantScan AdcScan { get; }
        public BlackwallAdcDisabledConfig AdcDisabledConfig { get; }
        public BlackwallMemoryRegister AdcTriggerConfig { get; }
        public bool AdcTriggerConfigured { get; private set; }
        public int AdcTriggerPowerBlocks { get; private set; }
        private readonly BlackwallG2StartupFixture gpuControlOwner;
        public int GpuInitialStatusHypothesis { get; }
        public int GpuInitialStatusReads { get; private set; }
        public bool GpuConfigLowResponse { get; }
        public int GpuConfigHighHypothesis { get; }
        public int GpuConfigLowReads { get; private set; }
        public int GpuConfigHighReads { get; private set; }
        public bool GpuRasterInitStorage { get; }
        public bool GpuRasterInitStored { get; private set; }
        public BlackwallGpuInitialReset GpuReset { get; }
        public int GpuIdentityProfile { get; }
        public int GpuIdentityReads { get; private set; }
        public BlackwallGpuRingConfiguration GpuRing { get; }
        public bool GpuIdInitialization { get; }
        public bool GpuIdInitialized { get; private set; }
        public bool GpuInterruptClear { get; }
        public int GpuInterruptClears { get; private set; }
        public BlackwallGpuPower GpuPower { get; }
        public int BuckStatusReads { get; private set; }
        public BlackwallBuckStart BuckStart { get; }
        public bool BuckOverrideStorage { get; }
        public int BuckOverrideStep { get; private set; }
        public bool BuckOverrideComplete => BuckOverrideStep == BuckSteps.Length;
        private static readonly uint[] BuckSteps = {0x2e000,0x6e000,0xee000,0xfe000,0xfe000,0xfe00e,0xfe00f,0xfe00f,0xfe1cf,0xfe1ef};
        public bool MramControlStorage { get; }
        public uint MramValue { get; private set; }
        public int MramReads { get; private set; }
        public int MramWrites { get; private set; }
        public BlackwallHalStorage HalStorage { get; }
        public BlackwallMemoryStartup MemoryStartup { get; }
        public int ChipRevision { get; }
        public BlackwallChipIdentity ChipInfo { get; }
        public BlackwallG2StartupFixture ChipInfoOwner { get; }
        public int ChipRevisionReads { get; private set; }
        public bool SpotStorage { get; }
        public uint AcrgValue { get; private set; }
        public int AcrgReads { get; private set; }
        public int AcrgWrites { get; private set; }
        public uint VrctrlValue { get; private set; }
        public int VrctrlReads { get; private set; }
        public int VrctrlWrites { get; private set; }
        public string AnalogPower => "not-modeled";
        public string ShadowInfo1 { get; }
        public string Info1Metadata { get; }
        public int ShadowReads { get; private set; }
        public int TrackerReads { get; private set; }
        public int TrimRevisionReads { get; private set; }
        public int Ft1Reads { get; private set; }
        public bool ValidCalibration => false;
        private uint MetadataValue => Info1Metadata == "erased" ? 0xffffffffu : 0u;
        public string PowerMode { get; }
        public int PowerReads { get; private set; }
        public int LatchReads { get; private set; }
        public int LatchWrites { get; private set; }
        public int LatchValue { get; private set; }
        public bool StartupControls { get; }
        public int DevicePowerReads { get; private set; }
        public int DevicePowerWrites { get; private set; }
        public int DebugReads { get; private set; }
        public int DebugWrites { get; private set; }
        public int CorePowerReads { get; private set; }
        public int CorePowerWrites { get; private set; }
        public int WicReads { get; private set; }
        public int WicWrites { get; private set; }
        public uint WicValue { get; private set; }
        public bool HardwareVerified => false;
        public string PowerTransitions => "not-modeled";
        public string LatchMeaning => "hypothesized-reset-status-shadow";
        private readonly int initialLatch;
    }
}

namespace Antmicro.Renode.Peripherals.Miscellaneous
{
    public sealed class BlackwallMemoryRegister
    {
        public BlackwallMemoryRegister(uint value) { InitialValue = Value = value; }
        public uint InitialValue { get; }
        public uint Value { get; internal set; }
        public int Reads { get; internal set; }
        public int Writes { get; internal set; }
    }

    public sealed class BlackwallMemoryStartup
    {
        public BlackwallMemoryStartup()
        {
            registers = new System.Collections.Generic.Dictionary<ulong,BlackwallMemoryRegister>
            {
                {0x40021014,new BlackwallMemoryRegister(0x3f)},
                {0x40021018,new BlackwallMemoryRegister(0xcf)},
                {0x4002101c,new BlackwallMemoryRegister(2)},
                {0x40021024,new BlackwallMemoryRegister(7)},
                {0x40021028,new BlackwallMemoryRegister(7)},
                {0x4002102c,new BlackwallMemoryRegister(0x7e38)},
                {0x40021040,new BlackwallMemoryRegister(0x1b0c)},
            };
        }

        public void Reset()
        {
            RomDisables = 0;
            foreach(var register in registers.Values)
            { register.Value = register.InitialValue; register.Reads = register.Writes = 0; }
        }

        public bool TryRead(ulong address,out uint value)
        {
            value = 0;
            if(!registers.TryGetValue(address,out var register)) return false;
            register.Reads++;
            value = register.Value;
            return true;
        }

        public bool TryWrite(ulong address,uint value)
        {
            if(!registers.TryGetValue(address,out var register)) return false;
            if(address == 0x40021014)
            {
                if(value != register.Value)
                {
                    if(value != 0x1f || register.Value != 0x3f) return false;
                    registers[0x40021018].Value = 0x4f;
                    RomDisables++;
                }
            }
            else if(address == 0x4002101c) { if(value > 3) return false; }
            else if(address == 0x40021024) { if(value != 7) return false; }
            else if(address == 0x4002102c) { if((value & ~0x7e3fu) != 0) return false; }
            else if(address == 0x40021040) { if(value != 0x1b0c && value != 0x30c && value != 0xc) return false; }
            else return false;
            register.Writes++;
            register.Value = value;
            return true;
        }

        public System.Collections.Generic.IReadOnlyDictionary<ulong,BlackwallMemoryRegister> Registers => registers;
        public int RomDisables { get; private set; }
        private readonly System.Collections.Generic.Dictionary<ulong,BlackwallMemoryRegister> registers;
    }
}

namespace Antmicro.Renode.Peripherals.Miscellaneous
{
    public sealed class BlackwallHalStorage
    {
        public BlackwallHalStorage()
        {
            Add(0x4002036c,0x0);
            Add(0x40020088,0x207c0774);
            Add(0x40020044,0xffc0);
            Add(0x4002004c,0x1fefc0);
            Add(0x40020374,0x0);
            Add(0x40020080,0x6d3d4);
            Add(0x40021108,0x0);
            Add(0x400201b0,0x0);
            Add(0x40020344,0x0);
            Add(0x4002034c,0x0);
            Add(0x40020358,0x0);
            Add(0x40020354,0x0);
            Add(0x40004044,0x0,0x0,0xfbbfc0);
            Add(0x40004120,0x0,0x0);
            Add(0x40020448,0x200,0x200,0x400);
            Add(0x4002037c,0x80,0x80,0x40000080);
            Add(0x40020380,0x0,0x0,0x10000,0x11000);
            Add(0x400211a0,0x0,0x0,0x3e80000);
            Add(0x400211a4,0x0,0x0,0x320);
            Add(0x400211a8,0x0,0x0);
            Add(0x400211ac,0x0,0x0,0x1c2);
            Add(0x400211b4,0x0,0x0,0x258);
            Add(0x400211bc,0x0,0x0,0xfa);
            Add(0x40008858,0x0,0x0,0x5af00000);
        }

        private void Add(ulong address,uint initial,params uint[] observedWrites)
        {
            registers.Add(address,new BlackwallMemoryRegister(initial));
            allowed.Add(address,observedWrites);
        }

        public void Reset()
        {
            foreach(var register in registers.Values)
            { register.Value = register.InitialValue; register.Reads = register.Writes = 0; }
        }

        public bool TryRead(ulong address,out uint value)
        {
            value = 0;
            if(!registers.TryGetValue(address,out var register)) return false;
            register.Reads++;
            value = register.Value;
            return true;
        }

        public bool TryWrite(ulong address,uint value)
        {
            if(!registers.TryGetValue(address,out var register) || System.Array.IndexOf(allowed[address],value) < 0)
                return false;
            register.Writes++;
            register.Value = value;
            return true;
        }

        public bool TrimReadsObserved
        {
            get { foreach(var pair in allowed) if(pair.Value.Length == 0 && registers[pair.Key].Reads == 0) return false; return true; }
        }
        public string TrimCatalogSha256 => "0be186eab9db2c72cdc2fb8b82d72b2498aab90b5817843538d583c231ee9366";
        public System.Collections.Generic.IReadOnlyDictionary<ulong,BlackwallMemoryRegister> Registers => registers;
        private readonly System.Collections.Generic.Dictionary<ulong,BlackwallMemoryRegister> registers =
            new System.Collections.Generic.Dictionary<ulong,BlackwallMemoryRegister>();
        private readonly System.Collections.Generic.Dictionary<ulong,uint[]> allowed =
            new System.Collections.Generic.Dictionary<ulong,uint[]>();
    }
}

namespace Antmicro.Renode.Peripherals.Miscellaneous
{
    public sealed class BlackwallBuckStart
    {
        public BlackwallBuckStart()
        {
            registers = new System.Collections.Generic.Dictionary<ulong,BlackwallMemoryRegister>();
            foreach(var address in Addresses) registers.Add(address,new BlackwallMemoryRegister(0));
        }
        public void Reset()
        {
            StepsCompleted = 0;
            foreach(var r in registers.Values) { r.Value = 0; r.Reads = r.Writes = 0; }
        }
        public bool TryRead(ulong address,out uint value)
        {
            value = 0;
            if(!registers.TryGetValue(address,out var r)) return false;
            value = r.Value; r.Reads++; return true;
        }
        public bool TryWrite(ulong address,uint value,bool overrideComplete)
        {
            if(!overrideComplete || StepsCompleted >= Addresses.Length || address != Addresses[StepsCompleted]
                || value != Values[StepsCompleted]) return false;
            var r = registers[address]; r.Value = value; r.Writes++; StepsCompleted++; return true;
        }
        public bool EnableRequested => StepsCompleted == Addresses.Length;
        public int StepsCompleted { get; private set; }
        public System.Collections.Generic.IReadOnlyDictionary<ulong,BlackwallMemoryRegister> Registers => registers;
        private static readonly ulong[] Addresses = {0x40020378,0x4002033c,0x40021100};
        private static readonly uint[] Values = {0x80000000,0xf,1};
        private readonly System.Collections.Generic.Dictionary<ulong,BlackwallMemoryRegister> registers;
    }
}

namespace Antmicro.Renode.Peripherals.Miscellaneous
{
    public sealed class BlackwallCoreLdoReduction
    {
        public BlackwallCoreLdoReduction(BlackwallHalStorage hal,BlackwallBuckStart start)
        { this.hal = hal; this.start = start; OriginalWord = hal.Registers[Address].InitialValue; }
        public void Reset() { Applied = false; }
        public bool TryWrite(ulong address,uint value)
        {
            if(address != Address || Applied || start.StepsCompleted != 2 || !hal.TrimReadsObserved) return false;
            var r = hal.Registers[Address];
            if(value != ((r.Value & ~0x3ffu) | ReducedTrim)) return false;
            r.Value = value; r.Writes++; Applied = true; return true;
        }
        public uint OriginalWord { get; }
        public uint ReducedTrim => (OriginalWord & 0x3ff) > 7 ? (OriginalWord & 0x3ff)-7 : 0;
        public bool Applied { get; private set; }
        public bool CacheWitness => hal.TrimReadsObserved;
        private const ulong Address = 0x40020080;
        private readonly BlackwallHalStorage hal;
        private readonly BlackwallBuckStart start;
    }
}

namespace Antmicro.Renode.Peripherals.Miscellaneous
{
    public sealed class BlackwallMemLdoSetup
    {
        public BlackwallMemLdoSetup(BlackwallHalStorage hal,BlackwallBuckStart start,BlackwallCoreLdoReduction core)
        { this.hal = hal; this.start = start; this.core = core; }
        public void Reset() { StepsCompleted = 0; }
        public bool TryWrite(ulong address,uint value)
        {
            if(StepsCompleted >= Addresses.Length || start.StepsCompleted != 3 || !core.Applied) return false;
            if(address != Addresses[StepsCompleted]) return false;
            var r = hal.Registers[address];
            if(value != ((r.Value & ~Masks[StepsCompleted]) | Fields[StepsCompleted])) return false;
            r.Value = value; r.Writes++; StepsCompleted++; return true;
        }
        public int StepsCompleted { get; private set; }
        private static readonly ulong[] Addresses = {0x40020088,0x400201b0};
        private static readonly uint[] Masks = {0x3f,0x18000};
        private static readonly uint[] Fields = {1,0x10000};
        private readonly BlackwallHalStorage hal;
        private readonly BlackwallBuckStart start;
        private readonly BlackwallCoreLdoReduction core;
    }

    public sealed class BlackwallVddfTempco
    {
        public BlackwallVddfTempco(BlackwallHalStorage hal,BlackwallMemLdoSetup setup)
        { this.hal=hal; this.setup=setup; OriginalWord=hal.Registers[Address].InitialValue; }
        public void Reset() { Applied=false; }
        public bool TryWrite(ulong address,uint value,bool active)
        {
            if(address!=Address || Applied || !active || setup.StepsCompleted!=2) return false;
            var r=hal.Registers[Address];
            var expected=(OriginalWord & ~127u) | ReducedTrim;
            if(r.Reads<2 || r.Value!=OriginalWord || value!=expected) return false;
            r.Value=value; r.Writes++; Applied=true; return true;
        }
        public bool Applied { get; private set; }
        public uint OriginalWord { get; }
        public uint ReducedTrim => (OriginalWord & 127)>10 ? (OriginalWord & 127)-10 : 0;
        private const ulong Address=0x4002004c;
        private readonly BlackwallHalStorage hal;
        private readonly BlackwallMemLdoSetup setup;
    }

    public sealed class BlackwallGpuInitialReset
    {
        public void Reset() { StepsCompleted=0; }
        public bool TryWrite(ulong address,uint value,bool ready)
        {
            if(!ready || value!=0) return false;
            if((StepsCompleted==0 && address==0x400900e8) || (StepsCompleted==1 && address==0x400900fc))
            { StepsCompleted++; return true; }
            return false;
        }
        public int StepsCompleted { get; private set; }
        public int CommandProcessorResets => StepsCompleted>0 ? 1 : 0;
        public int GpuResets => StepsCompleted==2 ? 1 : 0;
        public bool RingRequiresRevalidation => StepsCompleted>0;
    }

    public sealed class BlackwallGpuRingConfiguration
    {
        public void Reset() { StepsCompleted=0; RequestWord=BaseAddress=ByteLength=0; }
        public bool TryWrite(ulong address,uint value,bool ready)
        {
            if(!ready) return false;
            if(StepsCompleted==0 && address==0x400900ec && (value&7)==6)
            {
                var start=value&~7u;
                if(start<0x20000000 || start>0x20380000-16) return false;
                RequestWord=value; BaseAddress=start; StepsCompleted++; return true;
            }
            if(StepsCompleted==1 && address==0x400900f0 && value==BaseAddress)
            { StepsCompleted++; return true; }
            if(StepsCompleted==2 && address==0x400900f4 && value>=16 && value<=65536
                && value%16==0 && (ulong)BaseAddress+value<=0x20380000)
            { ByteLength=value; StepsCompleted++; return true; }
            return false;
        }
        public int StepsCompleted { get; private set; }
        public uint RequestWord { get; private set; }
        public uint BaseAddress { get; private set; }
        public uint ByteLength { get; private set; }
    }

    public sealed class BlackwallGpuPower
    {
        public BlackwallGpuPower(int profile,int offProfile=-1) { Profile=profile; OffProfile=offProfile; Reset(); }
        public void Reset()
        { Phase="off"; RequestWord=StatusWord=0; EnableReads=StatusReads=EnableWrites=Transitions=0; EpochRetired=false; OffRequests=0; }
        public uint ReadEnable() { EnableReads++; return RequestWord; }
        public uint ReadStatus()
        {
            StatusReads++;
            if(Phase=="requested")
            { Phase=Profile==1 ? "on" : "stuck-off"; StatusWord=Profile==1 ? Mask : 0; Transitions++; }
            if(Phase=="off-requested")
            { Phase=OffProfile==1 ? "powered-off" : "stuck-on"; StatusWord=OffProfile==1 ? 0 : Mask; Transitions++; }
            return StatusWord;
        }
        public bool TryWrite(uint value,bool preparationComplete)
        {
            if(value==Mask && preparationComplete && Phase!="cancelled" && !EpochRetired)
            {
                if(RequestWord==0) { Phase="requested"; RequestWord=Mask; Transitions++; }
                EnableWrites++; return true;
            }
            if(value==0 && Phase=="on" && OffProfile!=-1)
            { RequestWord=0; Phase="off-requested"; EpochRetired=true; OffRequests++; EnableWrites++; Transitions++; return true; }
            if(value==0 && Phase!="on" && !EpochRetired)
            {
                if(RequestWord!=0) { Phase="cancelled"; RequestWord=StatusWord=0; Transitions++; }
                EnableWrites++; return true;
            }
            return false;
        }
        public int Profile { get; }
        public int OffProfile { get; }
        public bool EpochRetired { get; private set; }
        public int OffRequests { get; private set; }
        public string Phase { get; private set; }
        public uint RequestWord { get; private set; }
        public uint StatusWord { get; private set; }
        public int EnableReads { get; private set; }
        public int StatusReads { get; private set; }
        public int EnableWrites { get; private set; }
        public int Transitions { get; private set; }
        private const uint Mask=0x40000;
    }

    public sealed class BlackwallAdcInternalTrigger : IPeripheral
    {
        public BlackwallAdcInternalTrigger(IMachine machine,long sourceHz)
        {
            if(sourceHz<1 || sourceHz>48000000) throw new System.ArgumentException("ADC trigger source Hz must be 1..48000000");
            this.machine=machine; SourceHz=(ulong)sourceHz;
            timer=new LimitTimer(machine.ClockSource,1,this,"FirstTrigger",1,Direction.Ascending,enabled:false,workMode:WorkMode.Periodic,eventEnabled:true);
            timer.LimitReached += () =>
            {
                TriggerEvents++;
                if(Scan!=null)
                {
                    if(!Scan.Primed || Scan.TryScan()) return;
                    timer.Enabled=false; Phase="scan-required"; machine.PauseAndRequestEmulationPause(); return;
                }
                timer.Enabled=false; Phase="trigger-consumption-required";
                machine.PauseAndRequestEmulationPause();
            };
            Reset();
        }
        public void Reset() { timer.Reset(); timer.Enabled=false; Phase="idle"; Word=0; StartRequests=TriggerEvents=0; Divider=TickLimit=0; }
        private void SyncTime() { if(machine.SystemBus.TryGetCurrentCPU(out var cpu)) cpu.SyncTime(); }
        public bool TryStart(uint word,uint previous,uint cfg)
        {
            if(Phase=="armed") { SyncTime(); return Phase=="armed" && word==Word; }
            if(Phase!="idle" || (previous&0x80000000u)!=0 || word!=(previous|0x80000000u) || (cfg&0x100005u)!=0x100005u) return false;
            var code=(word>>16)&7; var count=word&0x3ffu;
            if((code!=0 && code!=1 && code!=2 && code!=4) || count==0) return false;
            var divider=1ul<<(int)code;
            if(SourceHz%divider!=0 || SourceHz/divider==0) return false;
            SyncTime(); Word=word; Divider=divider; TickLimit=count; StartRequests++; Phase="armed";
            timer.Frequency=SourceHz/divider; timer.Limit=count; timer.ResetValue(); timer.Enabled=true; return true;
        }
        public BlackwallAdcConstantScan Scan { get; set; }
        public bool TryStop()
        {
            if(Scan==null || Phase!="armed") return false;
            timer.Enabled=false; Phase="stopped"; return true;
        }
        public ulong SourceHz { get; }
        public string Phase { get; private set; }
        public uint Word { get; private set; }
        public ulong Divider { get; private set; }
        public uint TickLimit { get; private set; }
        public int StartRequests { get; private set; }
        public int TriggerEvents { get; private set; }
        private readonly IMachine machine;
        private readonly LimitTimer timer;
    }

    public sealed class BlackwallAdcConstantScan
    {
        public BlackwallAdcConstantScan(BlackwallAdcDisabledConfig bank,uint rawCode) { if(bank==null || rawCode>4095) throw new System.ArgumentException("ADC constant input requires bank/code0..4095"); this.bank=bank; RawCode=rawCode; }
        public uint RawCode { get; }
        public bool Primed { get; private set; }
        public int Scans { get; private set; }
        public int Samples { get; private set; }
        public int Pops { get; private set; }
        public int Peeks { get; private set; }
        public int SoftwareTriggers { get; private set; }
        public uint Pending { get; private set; }
        public string Blocked { get; private set; }
        public int Count { get { lock(sync) return fifo.Count; } }
        public void Reset() { lock(sync) { fifo.Clear(); Primed=false; Scans=Samples=Pops=Peeks=SoftwareTriggers=0; Pending=0; Blocked="none"; } }
        public bool Owns(ulong a) { return a==0x40038008 || a==0x40038038 || a==0x4003803c || (a>=0x40038200 && a<=0x4003820c); }
        public bool TryScan()
        {
            lock(sync)
            {
                var values=new System.Collections.Generic.List<uint>();
                if(!bank.Enabled) { Blocked="adc-disabled"; return false; }
                for(uint i=0;i<8;i++)
                {
                    var v=bank.Values[0x4003800c+i*4]; if((v&1)==0) continue;
                    if(((v>>8)&15)!=3 || ((v>>16)&3)>1 || (v&2)!=0) { Blocked="unsupported-slot"; return false; }
                    values.Add((i<<28)|(RawCode<<6));
                }
                if(values.Count==0 || fifo.Count+values.Count>16) { Blocked="empty-scan-or-capacity"; return false; }
                foreach(var v in values) fifo.Enqueue(v);
                Scans++; Samples+=values.Count; Pending|=3;
                if(fifo.Count>=12) Pending|=4; if(fifo.Count==16) Pending|=8;
                return true;
            }
        }
        public bool TryRead(ulong address,out uint value)
        {
            lock(sync)
            {
                value=0;
                if(address==0x40038200) return true;
                if(address==0x40038204) { value=Pending; return true; }
                if(address!=0x40038038 && address!=0x4003803c) return false;
                var pop=address==0x4003803c && (bank.Values[0x40038000]&0x1000)!=0;
                if(fifo.Count==0) { if(pop) return false; Peeks++; return true; }
                var entry=fifo.Peek(); if(pop) { fifo.Dequeue(); Pops++; } else Peeks++;
                value=entry|((uint)fifo.Count<<20); return true;
            }
        }
        public bool TryWrite(ulong address,uint value)
        {
            lock(sync)
            {
                if(address==0x40038008)
                {
                    if(value!=0x37 || (bank.Values[0x40038000]&0x70001)!=0x70001 || !TryScan()) return false;
                    SoftwareTriggers++; Primed=true; return true;
                }
                if(address==0x40038038) { if(fifo.Count!=0) { fifo.Dequeue(); Pops++; } return true; }
                if(address==0x40038200 && value==0) return true;
                if(address==0x40038208 && (value&~0xfffu)==0) { Pending&=~value; return true; }
                return false;
            }
        }
        private readonly BlackwallAdcDisabledConfig bank;
        private readonly object sync=new object();
        private readonly System.Collections.Generic.Queue<uint> fifo=new System.Collections.Generic.Queue<uint>();
    }

    public sealed class BlackwallAdcDisabledConfig
    {
        public BlackwallAdcDisabledConfig(bool enableLatch=false) { EnableLatch=enableLatch; }
        public bool EnableLatch { get; }
        public bool SourceReset { get; set; }
        public bool StopAllowed { get; set; }
        public int EnableRequests { get; private set; }
        public bool Enabled { get { return Values.TryGetValue(0x40038000,out var cfg) && (cfg&1)!=0; } }
        public readonly System.Collections.Generic.Dictionary<ulong,uint> Values = new System.Collections.Generic.Dictionary<ulong,uint>();
        public int Reads { get; private set; }
        public int Writes { get; private set; }
        public int PowerBlocks { get; private set; }
        public void Reset()
        {
            Values.Clear(); Reads=Writes=PowerBlocks=EnableRequests=0; StopAllowed=false;
            if(SourceReset) { Values[0x40038000]=0; for(ulong a=0x4003800c;a<=0x40038028;a+=4) Values[a]=0; }
        }
        public bool Owns(ulong address) { return address==0x40038000 || (address>=0x4003800c && address<=0x40038028 && (address&3)==0); }
        public bool TryRead(ulong address,bool powered,out uint value)
        {
            value=0;
            if(!powered) { PowerBlocks++; return false; }
            if(!Values.TryGetValue(address,out value)) return false;
            Reads++; return true;
        }
        public bool TryWrite(ulong address,uint value,bool powered,bool timerConfigured=false)
        {
            if(!powered) { PowerBlocks++; return false; }
            if(Enabled)
            {
                if(address!=0x40038000) return false;
                var old=Values[address];
                if(SourceReset && StopAllowed && ((value==(old&~4u)) || ((old&4)==0 && value==(old&~1u))))
                { Values[address]=value; Writes++; return true; }
                if(value!=old) return false;
                Writes++; return true;
            }
            if(address==0x40038000 && (value&1)!=0)
            {
                if(!EnableLatch || !timerConfigured || !Values.TryGetValue(address,out var previous) || value!=(previous|1u)) return false;
                Values[address]=value; Writes++; EnableRequests++; return true;
            }
            if(address==0x40038000)
            {
                var trigger=(value>>16)&7;
                if((value&~0x71f101cu)!=0 || ((value>>24)&7)!=2 || (trigger>4 && trigger!=7)) return false;
            }
            else
            {
                if(!Values.ContainsKey(0x40038000) || (value&~0x7ff0f03u)!=0 || ((value>>18)&63)<32 || ((value>>8)&15)>11) return false;
            }
            Values[address]=value; Writes++; return true;
        }
    }

    public class BlackwallPeripheralPower : IPeripheral
    {
        public BlackwallPeripheralPower(uint mask,int profile,int offProfile=-1)
        {
            if(mask==0 || (mask&(mask-1))!=0 || profile<0 || profile>1 || offProfile < -1 || offProfile > 1) throw new System.ArgumentException("Power domain requires one mask bit and known profiles");
            Mask=mask; Profile=profile; OffProfile=offProfile; Reset();
        }
        public System.Func<bool> ShutdownReady { get; set; }
        public event System.Action PoweredOff;
        public bool CanShutdown() => ShutdownReady!=null && ShutdownReady();
        public void Reset() { Generation++; Phase="off"; RequestWord=StatusWord=0; Requests=Responses=OffRequests=PowerCycles=0; }
        public bool TryWrite(uint value,bool ready,bool quiescent=false)
        {
            if(value==0 && Phase=="on" && OffProfile!=-1 && quiescent) { Generation++; RequestWord=0; Phase="off-requested"; OffRequests++; return true; }
            if(value==Mask && ready && (Phase=="off" || (Phase=="powered-off" && OffProfile==0))) { Generation++; RequestWord=value; Phase="requested"; Requests++; return true; }
            if(value==0 && (Phase=="requested" || Phase=="stuck-off")) { Generation++; RequestWord=StatusWord=0; Phase="cancelled"; return true; }
            return false;
        }
        public uint ReadStatus()
        {
            if(Phase=="requested") { Phase=Profile==1 ? "on" : "stuck-off"; StatusWord=Profile==1 ? Mask : 0; Responses++; }
            else if(Phase=="off-requested") { Phase=OffProfile==0 ? "powered-off" : "stuck-on"; StatusWord=OffProfile==0 ? 0 : Mask; Responses++; if(OffProfile==0) { PowerCycles++; PoweredOff?.Invoke(); } }
            return StatusWord;
        }
        public uint Mask { get; }
        public ulong Generation { get; protected set; }
        public int OffProfile { get; }
        public int OffRequests { get; protected set; }
        public int PowerCycles { get; private set; }
        public int Profile { get; }
        public string Phase { get; protected set; }
        public uint RequestWord { get; protected set; }
        public uint StatusWord { get; protected set; }
        public int Requests { get; protected set; }
        public int Responses { get; protected set; }
    }
}

namespace Antmicro.Renode.Peripherals.Miscellaneous
{
    public sealed class BlackwallUartPower : BlackwallPeripheralPower
    {
        public BlackwallUartPower(int profile,int offProfile=-1,int module=1):base(ModuleMask(module),profile,offProfile) { Module=module; }
        public bool TryWriteShared(uint value,bool ready,bool quiescent,bool domainHeld)
        {
            if(domainHeld && value==0 && Phase=="on" && OffProfile==0 && quiescent)
            {
                Generation++; RequestWord=StatusWord=0; Phase="gated"; OffRequests++; return true;
            }
            if(domainHeld && value==Mask && Phase=="gated" && ready)
            {
                Generation++; RequestWord=StatusWord=Mask; Phase="on"; Requests++; Responses++; return true;
            }
            return TryWrite(value,ready,quiescent);
        }
        public bool CompleteSharedPowerOff()
        {
            if(Phase!="gated" || OffProfile!=0)return false;
            Phase="off-requested"; ReadStatus(); return true;
        }
        private static uint ModuleMask(int module) { if(module<0 || module>3) throw new System.ArgumentException("UART module must be0..3"); return 0x200u<<module; }
        public int Module { get; }
    }
}

namespace Antmicro.Renode.Peripherals.Miscellaneous
{
    public interface IBlackwallUartDmaTx : IPeripheral
    {
        void Bind(BlackwallUartAdapter adapter);
        bool Owns(long offset);
        bool TryRead(long offset,out uint value);
        bool TryWrite(long offset,uint value);
        void ClearInterrupts(uint mask);
        void PowerDown();
        uint RawInterrupts { get; }
        uint Control { get; }
        bool Busy { get; }
    }

    public sealed class BlackwallUartAdapter : IPeripheral
    {
        public BlackwallUartAdapter(IMachine machine,bool interrupts=false,int module=1,bool idleDmaInterrupts=false,IBlackwallUartDmaTx dmaTx=null,bool txInterruptQuirks=true)
        {
            if(module<0 || module>3) throw new System.ArgumentException("UART module must be0..3");
            if(idleDmaInterrupts && (module!=0 || !interrupts)) throw new System.ArgumentException("idle DMA masks require interrupt-enabled UART0");
            IdleDmaInterrupts=idleDmaInterrupts;
            if(dmaTx!=null && (module!=0 || !interrupts || !idleDmaInterrupts)) throw new System.ArgumentException("DMA TX requires interrupt-enabled UART0 with DMA masks");
            DmaTx=dmaTx;
            TxInterruptQuirks=txInterruptQuirks;
            Module=module; InterruptsEnabled=interrupts; IRQ=new GPIO();
            engine=new Antmicro.Renode.Peripherals.UART.PL011(machine,32,24000000,false);
            engine.CharReceived += b => { TxBytes.Add(b); if(InterruptsEnabled) { TxComplete=true; TxCompletions++; } };
            DmaTx?.Bind(this);
            Reset();
        }
        public void Reset()
        {
            engine.Reset(); TxBytes.Clear(); Reads=Writes=PowerBlocks=ClockSpareClears=PowerDowns=0; ClockSpareEpoch=false;
            if(!TxInterruptQuirks)engine.WriteDoubleWord(0x44,0x7fe);
            TxEnableQuirkSuppressions=0;
            IrqHandlerEntries=IrqExceptionEntries=0; LastActiveVector=0;
            InterruptMask=0; TxComplete=false; TxCompletions=InterruptClears=InterruptMaskWrites=IRQAssertions=IRQTransitions=0; IRQ.Unset();
            DmaTx?.Reset();
        }
        private void UpdateIrq()
        {
            var level=InterruptsEnabled && MaskedInterrupts!=0;
            if(level!=IRQ.IsSet) { IRQTransitions++; if(level) IRQAssertions++; }
            IRQ.Set(level);
        }
        public void AttachIrqProbe(CortexM cpu,uint address,IMachine machine)
        {
            if(!InterruptsEnabled || IrqHandlerAddress!=0) throw new System.ArgumentException("IRQ probe requires enabled model and one attachment");
            IrqHandlerAddress=address;
            cpu.AddHook(address,(c,a) => {
                IrqHandlerEntries++;
                LastActiveVector=machine.SystemBus.ReadDoubleWord(0xe000ed04)&0x1ffu;
                if(LastActiveVector==31+Module) IrqExceptionEntries++;
            });
        }
        public bool Quiescent => Control==0 && RawInterrupts==0 && !IRQ.IsSet && (DmaTx==null ? engine.ReadDoubleWord(0x48)==0 : DmaTx.Control==0 && !DmaTx.Busy);
        public void PowerDown()
        {
            engine.Reset(); InterruptMask=0; TxComplete=false; IRQ.Unset(); ClockSpareEpoch=false; PowerDowns++;
            if(!TxInterruptQuirks)engine.WriteDoubleWord(0x44,0x7fe);
            DmaTx?.PowerDown();
        }
        public int PowerDowns { get; private set; }
        private bool ClockSpareEpoch;
        public bool CanClockSpare(BlackwallMemoryRegister register,uint value,bool ready) => ready && Control==8 && !ClockSpareEpoch && value==(register.Value&~(0x400000u<<Module));
        public bool TryClockSpare(BlackwallMemoryRegister register,uint value,bool ready)
        {
            if(!CanClockSpare(register,value,ready)) return false;
            register.Value=value; register.Writes++; ClockSpareClears++; ClockSpareEpoch=true; return true;
        }
        public bool Owns(ulong address) { return address>=BaseAddress && address<BaseAddress+0x1000; }
        public bool TryRead(ulong address,bool powered,out uint value)
        {
            value=0; if(!powered) { PowerBlocks++; return false; }
            var offset=(long)(address-BaseAddress);
            if(DmaTx!=null && DmaTx.Owns(offset))
            {
                if(!DmaTx.TryRead(offset,out value))return false;
                Reads++;return true;
            }
            switch(offset)
            {
            case 4: value=0; break;
            case 0x18: case 0x20: case 0x24: case 0x28: case 0x2c: case 0x30: case 0x34: case 0x48:
                value=engine.ReadDoubleWord(offset); break;
            case 0x38: value=InterruptMask; break;
            case 0x3c: value=RawInterrupts; break;
            case 0x40: value=MaskedInterrupts; break;
            default: return false;
            }
            Reads++; return true;
        }
        public bool TryWrite(ulong address,uint value,bool powered)
        {
            if(!powered) { PowerBlocks++; return false; }
            var offset=(long)(address-BaseAddress);
            if(DmaTx!=null && DmaTx.Owns(offset))
            {
                if(!DmaTx.TryWrite(offset,value))return false;
                Writes++;UpdateIrq();return true;
            }
            switch(offset)
            {
            case 0:
                var cr=engine.ReadDoubleWord(0x30); var lc=engine.ReadDoubleWord(0x2c);
                if(value>255 || (cr&0x109)!=0x109 || ((cr>>4)&7)!=1 || ((lc>>5)&3)!=3 || TxBytes.Count>=4096) return false;
                break;
            case 4: if((value&~0x3fu)!=0) return false; break;
            case 0x20: if(value!=0) return false; break;
            case 0x24: if(value>0xffff) return false; break;
            case 0x28: if(value>63) return false; break;
            case 0x2c: if(value>255 || (value&1)!=0) return false; break;
            case 0x30: if(value>0xffff || (value&0xc086)!=0 || ((value>>4)&7)>6) return false; break;
            case 0x34: if(value>63 || (value&7)>4 || ((value>>3)&7)>4) return false; break;
            case 0x38:
                if((value&~(IdleDmaInterrupts ? 0x1fffu : 0x7ffu))!=0 || (!InterruptsEnabled && value!=0)) return false;
                if((value&0x1800u)!=0 && engine.ReadDoubleWord(0x48)!=0) return false;
                InterruptMask=value; if(InterruptsEnabled) InterruptMaskWrites++;
                engine.WriteDoubleWord(offset,value&0x7feu); Writes++; UpdateIrq(); return true;
            case 0x48: if(value!=0) return false; break;
            case 0x44:
                if(InterruptsEnabled && value==0xffffffffu) value=0x1fff;
                if((value&~0x1fffu)!=0) return false;
                if(InterruptsEnabled) { if((value&1)!=0) TxComplete=false; InterruptClears++; }
                DmaTx?.ClearInterrupts(value);
                value&=0x7feu; break;
            default: return false;
            }
            var clearEnableTx=!TxInterruptQuirks && offset==0x30 && (value&1)!=0 && (Control&1)==0 && (engine.ReadDoubleWord(0x3c)&0x20)==0;
            engine.WriteDoubleWord(offset,value);
            if(clearEnableTx && (engine.ReadDoubleWord(0x3c)&0x20)!=0) { engine.WriteDoubleWord(0x44,0x20);TxEnableQuirkSuppressions++; }
            Writes++; UpdateIrq(); return true;
        }
        public int Module { get; }
        public ulong BaseAddress => 0x40039000u+(uint)Module*0x1000u;
        public int IrqNumber => 15+Module;
        public GPIO IRQ { get; }
        public bool InterruptsEnabled { get; }
        public bool IdleDmaInterrupts { get; }
        public IBlackwallUartDmaTx DmaTx { get; }
        public bool TxInterruptQuirks { get; }
        public int TxEnableQuirkSuppressions { get; private set; }
        public uint InterruptMask { get; private set; }
        public uint RawInterrupts => (engine.ReadDoubleWord(0x3c)&0x7feu) | (TxComplete ? 1u : 0) | (DmaTx==null ? 0u : DmaTx.RawInterrupts);
        public uint MaskedInterrupts => RawInterrupts & InterruptMask;
        public bool TxComplete { get; private set; }
        public int TxCompletions { get; private set; }
        public int InterruptClears { get; private set; }
        public int InterruptMaskWrites { get; private set; }
        public int IRQAssertions { get; private set; }
        public int IRQTransitions { get; private set; }
        public uint IrqHandlerAddress { get; private set; }
        public int IrqHandlerEntries { get; private set; }
        public int IrqExceptionEntries { get; private set; }
        public uint LastActiveVector { get; private set; }
        public uint Control { get { return engine.ReadDoubleWord(0x30); } }
        public uint VirtualBaud
        {
            get
            {
                if(((Control>>4)&7)!=1) return 0;
                var divisor=64u*engine.ReadDoubleWord(0x24)+engine.ReadDoubleWord(0x28);
                return divisor==0 ? 0 : 96000000u/divisor;
            }
        }
        public System.Collections.Generic.List<byte> TxBytes { get; } = new System.Collections.Generic.List<byte>();
        public int Reads { get; private set; }
        public int Writes { get; private set; }
        public int PowerBlocks { get; private set; }
        public int ClockSpareClears { get; private set; }
        internal bool CanDmaTransmit(uint count)
        {
            return count>0 && count<=4095 && TxBytes.Count+count<=4096 && (Control&0x109)==0x109
                && ((Control>>4)&7)==1 && ((engine.ReadDoubleWord(0x2c)>>5)&3)==3;
        }
        internal bool TransmitDma(byte[] data)
        {
            if(!CanDmaTransmit((uint)data.Length))return false;
            foreach(var value in data)engine.WriteDoubleWord(0,value);
            return true;
        }
        private readonly Antmicro.Renode.Peripherals.UART.PL011 engine;
    }

    public sealed class BlackwallAdcPower
    {
        public BlackwallAdcPower(int profile,int offProfile=-1) { if(profile<0 || profile>1 || offProfile < -1 || offProfile>1) throw new System.ArgumentException("ADC power profile invalid"); Profile=profile; OffProfile=offProfile; Reset(); }
        public void Reset() { Phase="off"; RequestWord=StatusWord=0; Requests=Cancellations=Transitions=Responses=OffRequests=0; EpochRetired=false; }
        public bool TryWrite(uint value,bool ready,bool quiescent=false)
        {
            if(value==Mask && ready && Phase=="off")
            { Phase="requested";RequestWord=Mask;Requests++;Transitions++;return true; }
            if(value==0 && Phase=="on" && OffProfile!=-1 && quiescent)
            { RequestWord=0; Phase="off-requested"; EpochRetired=true; OffRequests++; Transitions++; return true; }
            if(value==0 && RequestWord!=0 && Phase!="on")
            { Phase="cancelled";RequestWord=StatusWord=0;Cancellations++;Transitions++;return true; }
            return false;
        }
        public bool TryReadStatus(bool automaticCalibrationDisabled,out uint value)
        {
            value=StatusWord;
            if(Phase=="requested")
            {
                if(!automaticCalibrationDisabled) return false;
                Phase=Profile==1 ? "on" : "stuck-off"; StatusWord=Profile==1 ? Mask : 0;
                Responses++;Transitions++;value=StatusWord;
            }
            if(Phase=="off-requested")
            { Phase=OffProfile==1 ? "powered-off" : "stuck-on"; StatusWord=OffProfile==1 ? 0u : Mask; Responses++; Transitions++; value=StatusWord; }
            return true;
        }
        public bool EpochRetired { get; private set; }
        public int OffProfile { get; }
        public int OffRequests { get; private set; }
        public int Profile { get; }
        public string Phase { get; private set; }
        public uint RequestWord { get; private set; }
        public uint StatusWord { get; private set; }
        public int Requests { get; private set; }
        public int Cancellations { get; private set; }
        public int Transitions { get; private set; }
        public int Responses { get; private set; }
        private const uint Mask=0x2000;
    }

    public sealed class BlackwallAdcInfoZeroFixture
    {
        public void Reset() { System.Array.Clear(Reads,0,5); }
        public bool TryRead(ulong address,out uint value)
        {
            value=0;var index=System.Array.IndexOf(Addresses,address);
            if(index<0) return false; Reads[index]++; return true;
        }
        public uint[] Reads { get; } = new uint[5];
        private static readonly ulong[] Addresses={0x42003300,0x42003304,0x42003308,0x42003328,0x4200332c};
    }

    // Narrow original-consumer adapter: zero padding is not a claim about other GPIOs.
    public sealed class BlackwallGpioRoleInput : IPeripheral
    {
        public BlackwallGpioRoleInput(IMachine machine,int level,uint readPc,int readBudget=5)
        {
            if(machine==null || level<0 || level>1 || (readPc&1)!=0 || readPc<0x438000 || readPc>=0x800000 || readBudget<1 || readBudget>64)
                throw new System.ArgumentException("GPIO role input requires explicit level, original read PC and finite budget");
            this.machine=machine;Level=level;ReadPc=readPc;ReadBudget=readBudget;
        }
        public bool Owns(ulong address) => address==0x40010414;
        public bool TryRead(ulong address,bool configured,out uint value)
        {
            value=0;
            if(!Owns(address) || !machine.SystemBus.TryGetCurrentCPU(out var current))return false;
            var cpu=current as CortexM;if(cpu==null)return false;
            LastContextPc=(uint)cpu.PC.RawValue;LastContextPin=(uint)cpu.GetRegister(0).RawValue;
            return TrySample(LastContextPin,LastContextPc,configured,out value);
        }
        public bool TrySample(uint pin,uint pc,bool configured,out uint value)
        {
            value=0;if(!configured || pin!=156 || pc!=ReadPc || Reads>=ReadBudget)return false;
            value=(uint)Level<<28;Reads++;return true;
        }
        public void Reset() { Reads=0;LastContextPc=LastContextPin=0; }
        public int Level { get; }
        public uint ReadPc { get; }
        public int ReadBudget { get; }
        public int Reads { get; private set; }
        public uint LastContextPc { get; private set; }
        public uint LastContextPin { get; private set; }
        private readonly IMachine machine;
    }

    public sealed class BlackwallGpioOutputLatch
    {
        public BlackwallGpioOutputLatch(BlackwallGpioConfig config) { this.config=config; Reset(); }
        public void Reset() { System.Array.Clear(Words,0,7); Reads=DirectWrites=SetWrites=ClearWrites=0; }
        public bool Owns(ulong address) { return address>=0x40010420 && address<=0x40010470; }
        private bool Supports(uint mask,int group)
        {
            for(var bit=0;bit<32;bit++)
            {
                if((mask&(1u<<bit))==0) continue;
                var pin=group*32+bit; uint cfg;
                if(System.Array.IndexOf(ReservedPins,pin)>=0
                    || !config.Values.TryGetValue(0x40010000u+(ulong)pin*4,out cfg)
                    || (cfg&0x30f)!=0x103 || (cfg&0x0c000000)!=0) return false;
            }
            return true;
        }
        public bool TryRead(ulong address,out uint value)
        {
            value=0;
            if(!Owns(address) || (address&3)!=0 || address>=0x4001043c) return false;
            Reads++; value=Words[(int)(address-0x40010420)/4]; return true;
        }
        public bool TryWrite(ulong address,uint value)
        {
            if(!Owns(address) || (address&3)!=0) return false;
            var relative=(int)(address-0x40010420);var kind=relative/28;var group=(relative%28)/4;
            if(!Supports(kind==0 ? 0xffffffffu : value,group)) return false;
            if(kind==0) { Words[group]=value; DirectWrites++; }
            else if(kind==1) { Words[group]|=value; SetWrites++; }
            else { Words[group]&=~value; ClearWrites++; }
            return true;
        }
        public uint[] Words { get; } = new uint[7];
        public int Reads { get; private set; }
        public int DirectWrites { get; private set; }
        public int SetWrites { get; private set; }
        public int ClearWrites { get; private set; }
        private readonly BlackwallGpioConfig config;
        private static readonly int[] ReservedPins={135,137,163,164,166,167,168,169,170,171,172,174,176,177,178,179,180,181,182,183,184,185,190,193,194,196,197,198,202,203,204,205,206,207};
    }

    public sealed class BlackwallGpioInterruptIdle
    {
        public BlackwallGpioInterruptIdle() { Reset(); }
        public void Reset()
        {
            System.Array.Clear(EnableWords,0,14); System.Array.Clear(ClearRequests,0,14);
            EnableReads=EnableWrites=StatusReads=ClearWrites=0;
        }
        public bool Owns(ulong address) { return address>=0x40010530 && address<=0x4001060c; }
        public bool TryRead(ulong address,out uint value)
        {
            value=0; if(!Owns(address) || (address&3)!=0) return false;
            var relative=(int)(address-0x40010530);var index=relative/16;
            if(relative%16==0) { EnableReads++; value=EnableWords[index]; return true; }
            if(relative%16==4) { StatusReads++; return true; }
            return false;
        }
        public bool TryWrite(ulong address,uint value)
        {
            if(!Owns(address) || (address&3)!=0) return false;
            var relative=(int)(address-0x40010530);var index=relative/16;
            if(relative%16==0) { EnableWrites++; EnableWords[index]=value; return true; }
            if(relative%16==8) { ClearWrites++; ClearRequests[index]|=value; return true; }
            return false;
        }
        public uint[] EnableWords { get; } = new uint[14];
        public uint[] ClearRequests { get; } = new uint[14];
        public int EnableReads { get; private set; }
        public int EnableWrites { get; private set; }
        public int StatusReads { get; private set; }
        public int ClearWrites { get; private set; }
    }

    public sealed class BlackwallGpioConfig
    {
        public BlackwallGpioConfig() { Reset(); }
        public void Reset() { Unlocked=false; KeyWrites=ConfigWrites=ConfigReads=0; Values.Clear(); }
        public bool Owns(ulong address) { return address>=0x40010000 && address<=0x40010400; }
        private bool IsPin(ulong address) { return address>=0x40010000 && address<=0x4001037c && (address&3)==0; }
        public bool TryWrite(ulong address,uint value)
        {
            if(address==0x40010400 && (value==0x73 || value==0))
            { Unlocked=value==0x73; KeyWrites++; return true; }
            if(!IsPin(address) || !Unlocked || (value&~0x0c7fffffu)!=0) return false;
            Values[address]=value; ConfigWrites++; return true;
        }
        public bool TryRead(ulong address,out uint value)
        {
            value=0;
            if(!IsPin(address) || !Values.TryGetValue(address,out value)) return false;
            ConfigReads++; return true;
        }
        public bool Unlocked { get; private set; }
        public int KeyWrites { get; private set; }
        public int ConfigWrites { get; private set; }
        public int ConfigReads { get; private set; }
        public System.Collections.Generic.SortedDictionary<ulong,uint> Values { get; } = new System.Collections.Generic.SortedDictionary<ulong,uint>();
    }

    public sealed class BlackwallGpuOffSequence
    {
        public BlackwallGpuOffSequence(BlackwallHalStorage hal) { this.hal=hal; Reset(); }
        public void Reset() { StepsCompleted=0; OriginalCoreWord=BoostDelta=0; }
        public bool Owns(ulong address) { return System.Array.IndexOf(Addresses,address)>=0; }
        public bool TryWrite(ulong address,uint value,bool ready)
        {
            if(!ready || StepsCompleted>=Addresses.Length || address!=Addresses[StepsCompleted]) return false;
            var r=hal.Registers[address]; var field=Values[StepsCompleted];
            if(StepsCompleted==0) field=System.Math.Min((r.Value&1023)+12,1023u);
            if(StepsCompleted==12) field=OriginalCoreWord&1023;
            var expected=(r.Value&~Masks[StepsCompleted])|field;
            if(value!=expected) return false;
            if(StepsCompleted==0) { OriginalCoreWord=r.Value; BoostDelta=field-(r.Value&1023); }
            r.Value=value; r.Writes++; StepsCompleted++; return true;
        }
        public int StepsCompleted { get; private set; }
        public bool Complete => StepsCompleted==Addresses.Length;
        public uint OriginalCoreWord { get; private set; }
        public uint BoostDelta { get; private set; }
        private static readonly ulong[] Addresses={0x40020080,0x40020088,
            0x40020380,0x40020380,0x40020380,0x40020380,
            0x40020344,0x40020344,0x4002034c,0x4002034c,0x40020358,0x40020354,
            0x40020080,0x40020088,0x40020380,0x40020380,0x40020380,0x40020380};
        private static readonly uint[] Masks={1023,63,0x20000000,0x10000000,0x80000000,0x40000000,
            0x3e000000,0xf800,0x3e000000,0xf800,0x1f00,0x3e0000,
            1023,63,0x20000000,0x10000000,0x80000000,0x40000000};
        private static readonly uint[] Values={0,5,0x20000000,0x10000000,0x80000000,0x40000000,
            6u<<25,6u<<11,5u<<25,5u<<11,7u<<8,10u<<17,0,1,0,0,0,0};
        private readonly BlackwallHalStorage hal;
    }

    public sealed class BlackwallGpuPreparation
    {
        public BlackwallGpuPreparation(BlackwallHalStorage hal) { this.hal=hal; Reset(); }
        public void Reset() { StepsCompleted=0; OriginalCoreWord=BoostDelta=0; }
        public bool Owns(ulong address) { return System.Array.IndexOf(Addresses,address)>=0; }
        public bool TryWrite(ulong address,uint value,bool ready)
        {
            if(!ready || StepsCompleted>=Addresses.Length || address!=Addresses[StepsCompleted]) return false;
            var r=hal.Registers[address];
            var field=Values[StepsCompleted];
            if(StepsCompleted==0) field=System.Math.Min((r.Value&1023)+12,1023u);
            if(StepsCompleted==16) field=OriginalCoreWord&1023;
            var expected=(r.Value&~Masks[StepsCompleted])|field;
            if(value!=expected) return false;
            if(StepsCompleted==0) { OriginalCoreWord=r.Value; BoostDelta=field-(r.Value&1023); }
            r.Value=value; r.Writes++; StepsCompleted++; return true;
        }
        public int StepsCompleted { get; private set; }
        public bool Complete => StepsCompleted==Addresses.Length;
        public uint OriginalCoreWord { get; private set; }
        public uint BoostDelta { get; private set; }
        private static readonly ulong[] Addresses={0x40020080,0x40020088,
            0x40020380,0x40020380,0x40020380,0x40020380,
            0x40020344,0x40020344,0x4002034c,0x4002034c,0x40020358,0x40020354,
            0x40020380,0x40020380,0x40020380,0x40020380,0x40020080,0x40020088};
        private static readonly uint[] Masks={1023,63,0x20000000,0x10000000,0x80000000,0x40000000,
            0x3e000000,0xf800,0x3e000000,0xf800,0x1f00,0x3e0000,
            0x20000000,0x10000000,0x80000000,0x40000000,1023,63};
        private static readonly uint[] Values={0,5,0x20000000,0x10000000,0x80000000,0x40000000,
            6u<<25,6u<<11,5u<<25,5u<<11,13u<<8,19u<<17,0,0,0,0,0,1};
        private readonly BlackwallHalStorage hal;
    }

    public sealed class BlackwallGfxPowerStorage
    {
        public BlackwallGfxPowerStorage() { Reset(); }
        public void Reset()
        { Selection=Request=0; SelectionReads=RequestReads=SelectionWrites=RequestWrites=0; }
        public bool TryRead(ulong address,out uint value)
        {
            value=0;
            if(address==0x40021090) { SelectionReads++; value=Selection; return true; }
            if(address==0x4002108c) { RequestReads++; value=Request; return true; }
            return false;
        }
        public bool TryWrite(ulong address,uint value,bool buckActive)
        {
            if(address==0x40021090 && (value==0 || (value==1 && buckActive)))
            { Selection=value; SelectionWrites++; return true; }
            if(address==0x4002108c && ((value==0 && Selection==0) || (value==3 && Selection==1 && buckActive)))
            { Request=value; RequestWrites++; return true; }
            return false;
        }
        public uint Selection { get; private set; }
        public uint Request { get; private set; }
        public int SelectionReads { get; private set; }
        public int RequestReads { get; private set; }
        public int SelectionWrites { get; private set; }
        public int RequestWrites { get; private set; }
    }

    public sealed class BlackwallMcuClock
    {
        public BlackwallMcuClock(BlackwallHalStorage hal,string mode,int profile,bool hfrcForceControl=false)
        { this.hal=hal; initialMode=mode=="lp" ? 13u : 22u; Profile=profile; HfrcForceControl=hfrcForceControl; Reset(); }
        public void Reset()
        { ModeWord=initialMode; Phase="initial"; ForceWrites=ClockReads=ModeReads=ModeWrites=Transitions=0; }
        public bool Enabled => (MiscWord & 32)!=0 || ((ModeWord>>3)&3)==2;
        public bool Ready => Enabled && Profile!=1;
        public bool HfrcForceControl { get; }
        public bool HfrcForced => HfrcForceControl && (MiscWord & 1)!=0;
        public uint MiscWord => hal.Registers[0x40004044].Value;
        public uint ReadClock()
        { ClockReads++; return (Enabled ? 0x80000000u : 0)|(Ready ? 0x1000000u : 0)|(HfrcForced ? 0x40000000u : 0); }
        public uint ReadMode() { ModeReads++; return ModeWord; }
        public bool TryWrite(ulong address,uint value,bool buckActive)
        {
            if(!buckActive) return false;
            if(address==0x40004044)
            {
                var r=hal.Registers[address];
                if(((r.Value^value)&~(HfrcForceControl ? 33u : 32u))!=0) return false;
                r.Value=value; r.Writes++; ForceWrites++;
                if(Phase=="initial") Phase="clock-requested";
                return true;
            }
            if(address!=0x40021000 || (value&3)!=2 || (value&~3u)!=(ModeWord&~3u) || !Ready) return false;
            var old=(ModeWord>>3)&3;
            var status=(Profile==2 || Profile==3) ? old : 2u;
            var ack=Profile!=2;
            ModeWord=2u|(ack ? 4u : 0)|(status<<3); ModeWrites++;
            if(status!=old) Transitions++;
            Phase=!ack ? "pending" : status==2 ? "acked" : "denied";
            return true;
        }
        public int Profile { get; }
        public string Phase { get; private set; }
        public uint ModeWord { get; private set; }
        public int ForceWrites { get; private set; }
        public int ClockReads { get; private set; }
        public int ModeReads { get; private set; }
        public int ModeWrites { get; private set; }
        public int Transitions { get; private set; }
        private readonly BlackwallHalStorage hal;
        private readonly uint initialMode;
    }
}

namespace Antmicro.Renode.Peripherals.Miscellaneous
{
    // SVD reset PN/SKU, deliberately synthetic zero unique IDs, and the shared revision hypothesis.
    public sealed class BlackwallChipIdentity
    {
        public BlackwallChipIdentity(uint revision,int jedecMockPart=-1,long jedecMockCid=-1)
        {
            if(revision<0x21 || revision>0x24) throw new System.ArgumentException("Unsupported synthetic revision");
            if((jedecMockPart==-1)!=(jedecMockCid==-1) || jedecMockPart < -1 || jedecMockPart>0xfff || jedecMockCid < -1 || jedecMockCid>0xffffffffL) throw new System.ArgumentException("Explicit paired JEDEC mock part/CID required");
            JedecMockPart=jedecMockPart; JedecMockCid=jedecMockCid;
            var a=new System.Collections.Generic.List<ulong> {0x40020000,0x40020004,0x40020008,0x4002000c,0x40020010,0x40020014};
            var v=new System.Collections.Generic.List<uint> {0x10320080,0,0,revision,0,0x002d480f};
            if(jedecMockPart!=-1)
            {
                a.AddRange(new ulong[] {0xe00fefe0,0xe00fefe4,0xe00fefe8,0xe00fefec,0xe00feff0,0xe00feff4,0xe00feff8,0xe00feffc});
                v.AddRange(new uint[] {(uint)jedecMockPart&255,0xb0u|((uint)jedecMockPart>>8),((revision>>4)<<4)|9u,(revision&15)<<4,(uint)jedecMockCid&255,((uint)jedecMockCid>>8)&255,((uint)jedecMockCid>>16)&255,(uint)jedecMockCid>>24});
            }
            addresses=a.ToArray(); values=v.ToArray(); reads=new int[addresses.Length];
        }
        public void Reset() { System.Array.Clear(reads,0,reads.Length); }
        public bool Owns(ulong address) => Index(address)>=0;
        public bool TryRead(ulong address,out uint value)
        {
            var index=Index(address); value=0;
            if(index<0) return false;
            reads[index]++; value=values[index]; return true;
        }
        public uint GetValue(ulong address)
        { var i=Index(address); if(i<0) throw new System.ArgumentOutOfRangeException("address"); return values[i]; }
        public int GetReads(ulong address)
        { var i=Index(address); if(i<0) throw new System.ArgumentOutOfRangeException("address"); return reads[i]; }
        public System.Collections.Generic.IEnumerable<ulong> Addresses
        { get { foreach(var address in addresses) yield return address; } }
        public bool JedecMockEnabled => JedecMockPart!=-1;
        public int JedecMockPart { get; }
        public long JedecMockCid { get; }
        private int Index(ulong address)
        { for(var i=0;i<addresses.Length;i++) if(addresses[i]==address) return i; return -1; }
        private readonly ulong[] addresses;
        private readonly uint[] values;
        private readonly int[] reads;
    }
}

namespace Antmicro.Renode.Peripherals.Miscellaneous
{
    // Explicit read-only digital readiness fixtures, not OTP data or an engine.
    public sealed class BlackwallOtpReadReadiness : Antmicro.Renode.Peripherals.IPeripheral
    {
        public BlackwallOtpReadReadiness(BlackwallPeripheralPower otpPower,BlackwallPeripheralPower cryptoPower,int hostIdle=-1,int ptmBusy=-1,int ptmReadBudget=0)
        {
            if(otpPower==null || cryptoPower==null || otpPower.Mask!=0x08000000u || cryptoPower.Mask!=0x200000u
                || hostIdle < -1 || hostIdle > 1 || ptmBusy < -1 || ptmBusy > 1
                || (ptmBusy==1 ? ptmReadBudget<1 || ptmReadBudget>4096 : ptmReadBudget!=0))
                throw new System.ArgumentException("OTP read readiness requires matching power domains, -1/0/1 profiles and finite busy observation budget");
            OtpPower=otpPower;CryptoPower=cryptoPower;HostIdle=hostIdle;PtmBusy=ptmBusy;PtmReadBudget=ptmReadBudget;
        }
        public bool Owns(ulong address) => address==0x400c0a7c || address==0x40014ac4;
        public bool TryRead(ulong address,out uint value)
        {
            value=0;
            if(address==0x400c0a7c && HostIdle!=-1 && OtpPower.Phase=="on" && CryptoPower.Phase=="on")
            {
                // Other bits retain the documented reset-shaped hypothesis.
                value=0x3b8u|(uint)HostIdle;HostReads++;hostOtpGeneration=OtpPower.Generation;hostCryptoGeneration=CryptoPower.Generation;return true;
            }
            if(address==0x40014ac4 && PtmBusy!=-1 && OtpPower.Phase=="on")
            {
                if(PtmBudgetExhausted)return false;
                value=(uint)PtmBusy;PtmReads++;ptmOtpGeneration=OtpPower.Generation;return true;
            }
            return false;
        }
        public void Reset() { HostReads=PtmReads=0;hostOtpGeneration=hostCryptoGeneration=ptmOtpGeneration=0; }
        public bool HostObservedForCurrentPower => HostReads>0 && OtpPower.Phase=="on" && CryptoPower.Phase=="on" && hostOtpGeneration==OtpPower.Generation && hostCryptoGeneration==CryptoPower.Generation;
        public bool PtmObservedForCurrentPower => PtmReads>0 && OtpPower.Phase=="on" && ptmOtpGeneration==OtpPower.Generation;
        private ulong hostOtpGeneration,hostCryptoGeneration,ptmOtpGeneration;
        public BlackwallPeripheralPower OtpPower { get; }
        public BlackwallPeripheralPower CryptoPower { get; }
        public int HostIdle { get; }
        public int PtmBusy { get; }
        public int PtmReadBudget { get; }
        public uint HostReads { get; private set; }
        public uint PtmReads { get; private set; }
        public bool PtmBudgetExhausted => PtmBusy==1 && PtmReads>=(uint)PtmReadBudget;
    }
}

namespace Antmicro.Renode.Peripherals.Miscellaneous
{
    public sealed class BlackwallCryptoOtpPowerLifecycle : Antmicro.Renode.Peripherals.IPeripheral
    {
        public BlackwallCryptoOtpPowerLifecycle(BlackwallOtpReadReadiness readiness)
        {
            if(readiness==null || readiness.HostIdle!=1 || readiness.PtmBusy!=0)
                throw new System.ArgumentException("CRYPTO OTP lifecycle requires explicit idle HOST and clear PTM profiles");
            Readiness=readiness;
        }
        public bool CanShutdownCrypto() => Readiness.HostObservedForCurrentPower && Readiness.PtmObservedForCurrentPower;
        public bool CanShutdownOtp() => Readiness.PtmObservedForCurrentPower
            && Readiness.CryptoPower.Phase=="powered-off" && Readiness.CryptoPower.RequestWord==0 && Readiness.CryptoPower.StatusWord==0;
        public void Reset() { }
        public BlackwallOtpReadReadiness Readiness { get; }
    }

    public sealed class BlackwallOtpSerialSlots : Antmicro.Renode.Peripherals.IPeripheral
    {
        public BlackwallOtpSerialSlots(BlackwallOtpReadReadiness readiness,string profile)
        {
            if(readiness==null || (profile!="empty" && profile!="mock-first" && profile!="mock-last" && profile!="invalid-prefix" && profile!="invalid-digit"))
                throw new System.ArgumentException("OTP serial slots require readiness owner and explicit synthetic profile");
            Readiness=readiness;Profile=profile;
            contents=new byte[128];for(int i=0;i<contents.Length;i++)contents[i]=255;
            if(profile=="mock-first" || profile=="mock-last")Seed(0,"S211MOCK000001");
            if(profile=="mock-last")Seed(7,"P100MOCK000002");
            if(profile=="invalid-prefix")Seed(0,"X211MOCK000001");
            if(profile=="invalid-digit")Seed(0,"S211MOCK00000X");
        }
        private void Seed(int slot,string text)
        {
            var bytes=System.Text.Encoding.ASCII.GetBytes(text);
            if(bytes.Length!=14)throw new System.ArgumentException("Synthetic serial length must be14");
            System.Array.Copy(bytes,0,contents,slot*16,14);contents[slot*16+14]=contents[slot*16+15]=0;
        }
        public bool Owns(ulong address) => address>=Start && address<(ulong)Start+Length;
        public bool TryRead(ulong address,out uint value)
        {
            value=0;
            if((address&3)!=0 || address<Start || address>(ulong)Start+Length-4
                || Readiness.OtpPower.Phase!="on" || Readiness.CryptoPower.Phase!="on"
                || Readiness.HostIdle!=1 || Readiness.PtmBusy!=0 || !Readiness.HostObservedForCurrentPower || !Readiness.PtmObservedForCurrentPower)return false;
            int offset=(int)(address-Start);
            for(int j=0;j<4;j++)value|=(uint)contents[offset+j]<<(8*j);
            Reads++;LastAddress=(uint)address;return true;
        }
        public void Reset() { Reads=LastAddress=0; }
        public uint Start => 0x400c2340u;
        public uint Length => 128;
        public string Profile { get; }
        public BlackwallOtpReadReadiness Readiness { get; }
        public uint Reads { get; private set; }
        public uint LastAddress { get; private set; }
        private readonly byte[] contents;
    }
}

namespace Antmicro.Renode.Peripherals.Miscellaneous
{
    using System;
    using System.Collections.Generic;
    using Antmicro.Renode.Core;
    using Antmicro.Renode.Peripherals;
    using Antmicro.Renode.Peripherals.CPU;
    using Antmicro.Renode.Peripherals.Memory;
    using Antmicro.Renode.Logging.Profiling;
    
    public sealed class BlackwallMemoryPolicy : IPeripheral
    {
        public BlackwallMemoryPolicy(IMachine machine, TranslationCPU cpu, MappedMemory main,
            MappedMemory itcm, ulong mainLength)
        {
            if(mainLength < 10 || mainLength > 0x3c0000)
                throw new ArgumentException("Main extent outside research mapping");
            this.machine = machine;
            this.cpu = cpu;
            this.main = main;
            this.itcm = itcm;
            this.mainLength = mainLength;
            Reset();
        }

        public void Reset()
        {
            Array.Clear(written, 0, written.Length);
            validatedBlocks.Clear();
            Violations = WrittenBytes = 0;
            LastAddress = LastPC = 0;
            LastWidth = 0;
            LastOperation = "none";
        }

        public void Attach()
        {
            if(attached) throw new InvalidOperationException("Policy already attached");
            var bus = machine.SystemBus;
            cpu.EnableExternalWindowMmu(ExternalMmuPosition.BeforeInternal);
            AddWindow(0,MainBase,ExternalMmuBase.Privilege.All);
            AddWindow(MainBase,MainBase+0x3c0000,ExternalMmuBase.Privilege.Read | ExternalMmuBase.Privilege.Execute);
            AddWindow(MainBase+0x3c0000,0x100000000,ExternalMmuBase.Privilege.All);
            cpu.AddHookOnMmuFault((address,accessType,windowId,firstTry) =>
            {
                Stop(accessType == AccessType.Write && address >= MainBase && address < MainBase+0x3c0000
                    ? "write-main" : "external-permission-fault",address,0);
                return ExternalMmuResult.Fault;
            });
            bus.SetHookAfterPeripheralRead<byte>(main, (v,o) => { CheckMainRead(o,1); return v; });
            bus.SetHookAfterPeripheralRead<ushort>(main, (v,o) => { CheckMainRead(o,2); return v; });
            bus.SetHookAfterPeripheralRead<uint>(main, (v,o) => { CheckMainRead(o,4); return v; });
            bus.SetHookAfterPeripheralRead<ulong>(main, (v,o) => { CheckMainRead(o,8); return v; });
            cpu.SetHookAtMemoryAccess((pc,operation,virtualAddress,physicalAddress,width,value) =>
            {
                if((operation == MemoryOperation.MemoryWrite || operation == MemoryOperation.MemoryIOWrite)
                    && physicalAddress < 0x40000)
                    MarkWritten((long)physicalAddress,(int)width);
            });
            for(ulong page=MainBase; page<MainBase+0x3c0000; page+=0x1000) cpu.SetPageAccessViaIo(page);
            cpu.SetHookAtBlockBegin(CheckBlock);
            attached = true;
        }

        private void AddWindow(ulong start, ulong end, ExternalMmuBase.Privilege permissions)
        {
            var id = cpu.AcquireExternalMmuWindow(ExternalMmuBase.Privilege.All);
            cpu.SetMmuWindowPrivileges(id,permissions);
            cpu.SetMmuWindowStart(id,start);
            cpu.SetMmuWindowEnd(id,end);
            cpu.SetMmuWindowAddend(id,0);
        }

        private void CheckMainRead(long offset, int width)
        {
            if(offset < 0 || (ulong)offset+ (ulong)width > mainLength)
                Stop("read-main-padding", MainBase+(ulong)offset, width);
        }

        private void MarkWritten(long offset, int width)
        {
            if(offset < 0 || offset+width > written.Length)
                Stop("write-outside-itcm", (ulong)offset, width);
            validatedBlocks.Clear();
            for(var i=offset; i<offset+width; i++)
            {
                if(!written[i]) { written[i] = true; WrittenBytes++; }
            }
        }

        private void CheckBlock(ulong pc, uint instructions)
        {
            if(pc >= MainBase && pc < MainBase+mainLength && pc+4UL*instructions <= MainBase+mainLength)
                return;
            if(pc < 0x40000 && validatedBlocks.TryGetValue(pc,out var cachedSize) && cachedSize == instructions) return;
            var address = pc;
            for(uint i=0; i<instructions; i++)
            {
                var inMain = address >= MainBase && address+2 <= MainBase+mainLength;
                var inItcm = address+2 <= 0x40000;
                if(!inMain && !inItcm) Stop("execute-outside-code",address,2);
                if(inItcm && (!written[address] || !written[address+1]))
                    Stop("execute-unwritten-itcm",address,2);
                var first = inMain ? main.ReadWord((long)(address-MainBase)) : itcm.ReadWord((long)address);
                var width = (first >> 11) >= 0x1d ? 4 : 2;
                if(inMain && address+(ulong)width > MainBase+mainLength)
                    Stop("execute-outside-code",address,width);
                if(inItcm && (address+(ulong)width > 0x40000 ||
                    (width == 4 && (!written[address+2] || !written[address+3]))))
                    Stop("execute-unwritten-itcm",address,width);
                address += (ulong)width;
            }
            if(pc < 0x40000) validatedBlocks[pc] = instructions;
        }

        private void Stop(string operation, ulong address, int width)
        {
            Violations++;
            LastOperation = operation;
            LastAddress = address;
            LastWidth = width;
            LastPC = cpu.PC.RawValue;
            throw new CpuAbortException($"BLACKWALL memory policy {operation} at 0x{address:x}, width {width}");
        }

        public int Violations { get; private set; }
        public string LastOperation { get; private set; }
        public ulong LastAddress { get; private set; }
        public ulong LastPC { get; private set; }
        public int LastWidth { get; private set; }
        public int WrittenBytes { get; private set; }
        private const ulong MainBase = 0x438000;
        private readonly IMachine machine;
        private readonly TranslationCPU cpu;
        private readonly MappedMemory main;
        private readonly MappedMemory itcm;
        private readonly ulong mainLength;
        private readonly bool[] written = new bool[0x40000];
        private readonly Dictionary<ulong,uint> validatedBlocks = new Dictionary<ulong,uint>();
        private bool attached;
    }
}

namespace Antmicro.Renode.Peripherals.Miscellaneous
{
    using System;
    using Antmicro.Renode.Core;
    using Antmicro.Renode.Core.Structure.Registers;
    using Antmicro.Renode.Peripherals.CPU;
    using Antmicro.Renode.Peripherals.IRQControllers;

    public sealed class BlackwallSystemControl
    {
        public BlackwallSystemControl(IMachine machine,CortexM cpu,NVIC nvic,bool coherentICache,bool coherentDCache=false)
        {
            if(coherentDCache && !coherentICache) throw new ArgumentException("Data cache requires coherent instruction memory");
            this.machine=machine;this.cpu=cpu;this.nvic=nvic;FunctionalICache=coherentICache;
            DataCache=coherentDCache ? new BlackwallCoherentDataCache() : null;
        }
        public void Attach()
        {
            if(attached) throw new InvalidOperationException("System control already attached");
            nvic.RegisterCollection.DefineRegister(0xf50).WithValueField(0,32,FieldMode.Write,name:"functional_ICIALLU");
            foreach(var offset in new long[]{0xf60,0xf6c,0xf74})
                nvic.RegisterCollection.DefineRegister(offset).WithValueField(0,32,FieldMode.Write,name:"guarded_data_maintenance");
            var bus=machine.SystemBus;
            bus.SetHookBeforePeripheralWrite<byte>(nvic,(v,o)=>(byte)Write(o,1,v));
            bus.SetHookBeforePeripheralWrite<ushort>(nvic,(v,o)=>(ushort)Write(o,2,v));
            bus.SetHookBeforePeripheralWrite<uint>(nvic,(v,o)=>(uint)Write(o,4,v));
            bus.SetHookBeforePeripheralWrite<ulong>(nvic,(v,o)=>Write(o,8,v));
            bus.SetHookAfterPeripheralRead<byte>(nvic,(v,o)=>(byte)Read(o,1,v));
            bus.SetHookAfterPeripheralRead<ushort>(nvic,(v,o)=>(ushort)Read(o,2,v));
            bus.SetHookAfterPeripheralRead<uint>(nvic,(v,o)=>(uint)Read(o,4,v));
            bus.SetHookAfterPeripheralRead<ulong>(nvic,(v,o)=>Read(o,8,v));
            attached=true;
        }
        private static bool Touches(long o,int width,long target) => o < target+4 && o+width > target;
        private ulong Read(long offset,int width,ulong value)
        {
            if(offset < 0xd88 && offset+width > 0xd80)
            {
                if(DataCache!=null && DataCache.TryRead(offset,width,out var geometry)) return geometry;
                Stop("read",offset,width,0);
            }
            if(offset < 0xf78 && offset+width > 0xf58) Stop("read",offset,width,0);
            if(Touches(offset,width,0xf50)) Stop("read",offset,width,0);
            if(Touches(offset,width,0xd14))
            {
                if(offset!=0xd14 || width!=4) Stop("read",offset,width,0);
                CcrReads++;
                if(FunctionalICache) return (value & ~(IC|DC)) | (ICacheEnabled ? IC : 0)
                    | (DataCache!=null && DataCache.Enabled ? DC : 0);
            }
            return value;
        }
        private ulong Write(long offset,int width,ulong value)
        {
            if((offset < 0xd88 && offset+width > 0xd80) || (offset < 0xf78 && offset+width > 0xf58))
            {
                if(DataCache!=null && DataCache.TryWrite(offset,width,value)) return 0;
                Stop("write",offset,width,value);
            }
            if(Touches(offset,width,0xf50))
            {
                if(!FunctionalICache || offset!=0xf50 || width!=4 || value!=0) Stop("write",offset,width,value);
                Invalidations++;
                return 0;
            }
            if(Touches(offset,width,0xd14))
            {
                if(offset!=0xd14 || width!=4) Stop("write",offset,width,value);
                if(!FunctionalICache)
                {
                    if((value & (IC|DC))!=0) Stop("write",offset,width,value);
                    return value;
                }
                var current=(ulong)cpu.ConfigurationAndControlRegister & ~(IC|DC);
                if((value & ~(IC|DC))!=current || ((value & IC)!=0 && Invalidations==0)
                    || ((value & DC)!=0 && DataCache==null)
                    || (DataCache!=null && !DataCache.CanSetEnabled((value & DC)!=0)))
                    Stop("write",offset,width,value);
                ICacheEnabled=(value & IC)!=0;
                if(DataCache!=null) DataCache.SetEnabled((value & DC)!=0);
                CcrWrites++;
                return value & ~(IC|DC);
            }
            return value;
        }
        private void Stop(string operation,long offset,int width,ulong value)
        {
            Violations++; LastOperation=operation;LastAddress=0xe000e000+(ulong)offset;
            LastWidth=width;LastValue=value;LastPC=cpu.PC.RawValue;
            throw new CpuAbortException("BLACKWALL unsupported system control");
        }
        public bool FunctionalICache { get; }
        public BlackwallCoherentDataCache DataCache { get; }
        public bool ICacheEnabled { get; private set; }
        public int Invalidations { get; private set; }
        public int CcrReads { get; private set; }
        public int CcrWrites { get; private set; }
        public int Violations { get; private set; }
        public string LastOperation { get; private set; }="none";
        public ulong LastAddress { get; private set; }
        public ulong LastPC { get; private set; }
        public ulong LastValue { get; private set; }
        public int LastWidth { get; private set; }
        private const ulong IC=1UL<<17,DC=1UL<<16;
        private readonly IMachine machine;
        private readonly CortexM cpu;
        private readonly NVIC nvic;
        private bool attached;
    }

    public sealed class BlackwallCoherentDataCache
    {
        public bool TryRead(long offset,int width,out ulong value)
        {
            value=0;
            if(width!=4 || !Selected) return false;
            if(offset==0xd84) { SelectorReads++; return true; }
            if(offset==0xd80) { GeometryReads++; value=0xf03fe019; return true; }
            return false;
        }
        public bool TryWrite(long offset,int width,ulong value)
        {
            if(width!=4) return false;
            if(offset==0xd84 && value==0) { Selected=true; SelectorWrites++; return true; }
            if(!Selected || (value & ~0xc0003fe0UL)!=0) return false;
            if(offset==0xf60) Invalidations++;
            else if(offset==0xf6c) Cleans++;
            else if(offset==0xf74) CleanInvalidations++;
            else return false;
            if(offset!=0xf6c)
            {
                var index=(int)(((value>>5)&511)*4+(value>>30));
                if(!initialized[index]) { initialized[index]=true; InitializedLines++; }
            }
            return true;
        }
        public bool CanSetEnabled(bool enabled) => !enabled || Enabled || InitializedLines==2048;
        public void SetEnabled(bool enabled)
        {
            if(!CanSetEnabled(enabled)) throw new InvalidOperationException("Data cache not initialized");
            if(Enabled && !enabled) { Array.Clear(initialized,0,initialized.Length); InitializedLines=0; }
            Enabled=enabled;
        }
        public bool Enabled { get; private set; }
        public bool Selected { get; private set; }
        public int SelectorReads { get; private set; }
        public int SelectorWrites { get; private set; }
        public int GeometryReads { get; private set; }
        public int InitializedLines { get; private set; }
        public int Invalidations { get; private set; }
        public int Cleans { get; private set; }
        public int CleanInvalidations { get; private set; }
        private readonly bool[] initialized=new bool[2048];
    }
}

namespace Antmicro.Renode.Peripherals.Miscellaneous
{
    public sealed class BlackwallResetController : BlackwallStrictMMIO
    {
        public BlackwallResetController() : base(0x1000, 0x40000000) { Reset(); }
        public override void Reset()
        {
            base.Reset();
            Configuration = 0;
            ConfigurationReads = ConfigurationWrites = 0;
        }
        public override uint ReadDoubleWord(long offset)
        {
            if(offset == 0) { ConfigurationReads++; return Configuration; }
            return base.ReadDoubleWord(offset);
        }
        public override void WriteDoubleWord(long offset, uint value)
        {
            if(offset == 0 && value <= 3)
            {
                ConfigurationWrites++;
                Configuration = value;
                return;
            }
            base.WriteDoubleWord(offset, value);
        }
        public uint Configuration { get; private set; }
        public int ConfigurationReads { get; private set; }
        public int ConfigurationWrites { get; private set; }
        public bool WatchdogResetEnabled => (Configuration & 2) != 0;
        public bool HardwareVerified => false;
        public string ResetPropagation => "unsupported; CFG storage and watchdog gate only";
    }
}

namespace Antmicro.Renode.Peripherals.Miscellaneous
{
    using Antmicro.Renode.Core;
    using Antmicro.Renode.Peripherals.Bus;
    using Antmicro.Renode.Peripherals.Timers;
    using Antmicro.Renode.Time;

    public sealed class BlackwallApollo510Watchdog : BlackwallStrictMMIO
    {
        public BlackwallApollo510Watchdog(IMachine machine, BlackwallResetController resetController = null) : base(0x1000, 0x40024000)
        {
            this.machine = machine;
            this.resetController = resetController;
            counter = new LimitTimer(machine.ClockSource, 256, this, "Counter", 4096,
                Direction.Ascending, enabled: false, workMode: WorkMode.Periodic);
            interrupt = new LimitTimer(machine.ClockSource, 256, this, "Interrupt", 16,
                Direction.Ascending, enabled: false, workMode: WorkMode.OneShot, eventEnabled: true);
            resetRequest = new LimitTimer(machine.ClockSource, 256, this, "ResetRequest", 16,
                Direction.Ascending, enabled: false, workMode: WorkMode.OneShot, eventEnabled: true);
            IRQ = new GPIO();
            interrupt.LimitReached += () => { InterruptEvents++; pending = true; UpdateIRQ(); };
            resetRequest.LimitReached += () =>
            {
                ResetDue = true;
                ResetGatingEvaluated = resetController != null;
                ResetAllowedByGate = resetController != null && resetController.WatchdogResetEnabled;
                counter.Enabled = interrupt.Enabled = resetRequest.Enabled = false;
                machine.PauseAndRequestEmulationPause();
            };
            Reset();
        }

        public override void Reset()
        {
            base.Reset();
            Configuration = 0;
            Restarts = InterruptEvents = ConfigurationReads = ConfigurationWrites = 0;
            pending = interruptEnabled = ResetDue = false;
            ResetGatingEvaluated = ResetAllowedByGate = false;
            counter.Reset();
            interrupt.Reset();
            resetRequest.Reset();
            IRQ.Unset();
        }

        private bool Supported(uint value)
        {
            var clock = value >> 24;
            if((value & ~0x07ffff07u) != 0 || clock > 4) return false;
            if((value & 1) != 0 && clock != 0)
            {
                if((value & 2) != 0 && ((value >> 16) & 255) == 0) return false;
                if((value & 4) != 0 && ((value >> 8) & 255) == 0) return false;
            }
            // Active reconfiguration, including disable, needs a separate model.
            return (Configuration & 1) == 0 || value == Configuration;
        }

        private void RestartTimers()
        {
            var clock = Configuration >> 24;
            var frequency = new ulong[] { 16, 2048, 256, 16, 1 }[clock];
            counter.Enabled = interrupt.Enabled = resetRequest.Enabled = false;
            counter.Frequency = interrupt.Frequency = resetRequest.Frequency = frequency;
            interrupt.Limit = System.Math.Max(1ul, ((Configuration >> 16) & 255) * 16ul);
            resetRequest.Limit = System.Math.Max(1ul, ((Configuration >> 8) & 255) * 16ul);
            counter.ResetValue();
            interrupt.ResetValue();
            resetRequest.ResetValue();
            var running = (Configuration & 1) != 0 && clock != 0 && !ResetDue;
            counter.Enabled = running;
            interrupt.Enabled = running && (Configuration & 2) != 0;
            resetRequest.Enabled = running && (Configuration & 4) != 0;
        }

        private void SyncTime()
        {
            if(machine.GetSystemBus(this).TryGetCurrentCPU(out var cpu)) cpu.SyncTime();
        }

        private void UpdateIRQ() { IRQ.Set(pending && interruptEnabled); }

        public override uint ReadDoubleWord(long offset)
        {
            switch(offset)
            {
            case 0: ConfigurationReads++; return Configuration;
            case 4: return 0;
            case 0xc: SyncTime(); return (uint)(counter.Value / 16) & 255;
            case 0x200: return interruptEnabled ? 1u : 0;
            case 0x204: return pending ? 1u : 0;
            default: return base.ReadDoubleWord(offset);
            }
        }

        public override void WriteDoubleWord(long offset, uint value)
        {
            if(offset == 0 && Supported(value))
            {
                ConfigurationWrites++;
                if(value != Configuration)
                {
                    Configuration = value;
                    RestartTimers();
                }
                return;
            }
            if(offset == 4 && value == 0xb2)
            {
                Restarts++;
                RestartTimers();
                return;
            }
            if((offset == 0x200 || offset == 0x208 || offset == 0x20c) && value <= 1)
            {
                if(offset == 0x200) interruptEnabled = value != 0;
                if(offset == 0x208 && value != 0) pending = false;
                if(offset == 0x20c && value != 0) pending = true;
                UpdateIRQ();
                return;
            }
            base.WriteDoubleWord(offset, value);
        }

        public GPIO IRQ { get; }
        public uint Configuration { get; private set; }
        public int ConfigurationReads { get; private set; }
        public int ConfigurationWrites { get; private set; }
        public int Restarts { get; private set; }
        public int InterruptEvents { get; private set; }
        public bool ResetDue { get; private set; }
        public bool ResetGatingEvaluated { get; private set; }
        public bool ResetAllowedByGate { get; private set; }
        public bool InterruptPending => pending;
        public string SourceClock => "nominal LFRC=1024Hz hypothesis; sixteen timer substeps per counter tick";
        public string ResetPropagation => resetController == null
            ? "unsupported; pause at reset request threshold before RSTGEN gating"
            : "unsupported; evaluate WDREN gate and pause, no full-system reset";
        public bool HardwareVerified => false;
        private bool pending, interruptEnabled;
        private readonly IMachine machine;
        private readonly BlackwallResetController resetController;
        private readonly LimitTimer counter, interrupt, resetRequest;
    }
}

//
// Copyright (c) 2010-2023 Antmicro
//
// This file is licensed under the MIT License.
// Full license text is available in 'licenses/MIT.txt'.
//
namespace Antmicro.Renode.Peripherals.SPI
{
using System;
using System.Collections.Generic;
using System.Linq;
using System.Text;

using Antmicro.Renode.Core;
using Antmicro.Renode.Core.Structure;
using Antmicro.Renode.Core.Structure.Registers;
using Antmicro.Renode.Exceptions;
using Antmicro.Renode.Logging;
using Antmicro.Renode.Peripherals.Bus;
using Antmicro.Renode.Peripherals.I2C;
using Antmicro.Renode.Utilities;

    [AllowedTranslations(AllowedTranslation.ByteToDoubleWord | AllowedTranslation.WordToDoubleWord)]
    public class BlackwallPollingIomEngine : IPeripheralContainer<ISPIPeripheral, TypedNumberRegistrationPoint<int>>, IPeripheralContainer<II2CPeripheral, TypedNumberRegistrationPoint<int>>,
        IDoubleWordPeripheral, IProvidesRegisterCollection<DoubleWordRegisterCollection>, IPeripheral, IKnownSize
    {
        public BlackwallPollingIomEngine(IMachine machine)
        {
            RegistersCollection = new DoubleWordRegisterCollection(this);

            IRQ = new GPIO();

            // The countChangeAction cannot be set in the FIFO constructor.
            incomingFifo = new Fifo("incoming FIFO", this);
            incomingFifo.CountChangeAction += IncomingFifoCountChangeAction;
            outgoingFifo = new Fifo("outgoing FIFO", this);
            outgoingFifo.CountChangeAction += OutgoingFifoCountChangeAction;

            spiPeripherals = new Dictionary<int, ISPIPeripheral>();
            i2cPeripherals = new Dictionary<int, II2CPeripheral>();

            this.machine = machine;

            DefineRegisters();
            Reset();
        }

        public void Reset()
        {
            activeTransactionContinue = false;
            activeSpiSlaveSelect = 0;
            i2cSlaveAddress = 0;

            RegistersCollection.Reset();
            activeTransactionStatus.Value = Status.Idle;
            status = Status.Idle;

            IRQ.Unset();
            incomingFifo.Reset();
            outgoingFifo.Reset();
        }

        public uint ReadDoubleWord(long offset)
        {
            return RegistersCollection.Read(offset);
        }

        public void WriteDoubleWord(long offset, uint value)
        {
            RegistersCollection.Write(offset, value);
        }

        public void Register(ISPIPeripheral peripheral, TypedNumberRegistrationPoint<int> registrationPoint)
        {
            if(registrationPoint.Address < 0 || registrationPoint.Address >= MaxSpiPeripheralsConnected)
            {
                throw new ConstructionException($"Invalid SPI peripheral ID: {registrationPoint.Address}! Only IDs from 0 to {MaxSpiPeripheralsConnected - 1} are valid.");
            }
            Register(spiPeripherals, peripheral, registrationPoint.WithType<ISPIPeripheral>());
        }

        public void Register(II2CPeripheral peripheral, TypedNumberRegistrationPoint<int> registrationPoint)
        {
            Register(i2cPeripherals, peripheral, registrationPoint.WithType<II2CPeripheral>());
        }

        public void Unregister(ISPIPeripheral peripheral)
        {
            Unregister(spiPeripherals, peripheral);
        }

        public void Unregister(II2CPeripheral peripheral)
        {
            Unregister(i2cPeripherals, peripheral);
        }

        public IEnumerable<TypedNumberRegistrationPoint<int>> GetRegistrationPoints(ISPIPeripheral peripheral)
        {
            return spiPeripherals.Keys.Select(x => new TypedNumberRegistrationPoint<int>(x, typeof(ISPIPeripheral)))
                .ToList();
        }

        public IEnumerable<TypedNumberRegistrationPoint<int>> GetRegistrationPoints(II2CPeripheral peripheral)
        {
            return i2cPeripherals.Keys.Select(x => new TypedNumberRegistrationPoint<int>(x, typeof(II2CPeripheral)))
                .ToList();
        }

        IEnumerable<IRegistered<ISPIPeripheral, TypedNumberRegistrationPoint<int>>> IPeripheralContainer<ISPIPeripheral, TypedNumberRegistrationPoint<int>>.Children =>
            spiPeripherals.Select(x => Registered.Create(x.Value, new TypedNumberRegistrationPoint<int>(x.Key, typeof(ISPIPeripheral)))).ToList();

        IEnumerable<IRegistered<II2CPeripheral, TypedNumberRegistrationPoint<int>>> IPeripheralContainer<II2CPeripheral, TypedNumberRegistrationPoint<int>>.Children =>
            i2cPeripherals.Select(x => Registered.Create(x.Value, new TypedNumberRegistrationPoint<int>(x.Key, typeof(II2CPeripheral)))).ToList();

        public GPIO IRQ { get; }

        public DoubleWordRegisterCollection RegistersCollection { get; }

        public long Size => 0x400;

        private void DefineRegisters()
        {
            Registers.OutgoingFifoAccessPort.DefineMany(this, 8, (register, index) =>
                {
                    register.WithValueField(0, 32,
                        valueProviderCallback: _ => outgoingFifo.DirectGet((uint)index),
                        writeCallback: (_, newValue) => outgoingFifo.DirectSet((uint)index, (uint)newValue));
                }, stepInBytes: 4);

            Registers.IncomingFifoAccessPort.DefineMany(this, 8, (register, index) =>
                {
                    register.WithValueField(0, 32, FieldMode.Read,
                        valueProviderCallback: _ => incomingFifo.DirectGet((uint)index));
                }, stepInBytes: 4);

            Registers.FifoSizeAndRemainingSlotsOpenValues.Define(this)
                .WithValueField(0, 8, FieldMode.Read, name: "FIFO0SIZ", valueProviderCallback: _ => outgoingFifo.BytesCount)
                .WithValueField(8, 8, FieldMode.Read, name: "FIFO0REM", valueProviderCallback: _ => outgoingFifo.BytesLeft)
                .WithValueField(16, 8, FieldMode.Read, name: "FIFO1SIZ", valueProviderCallback: _ => incomingFifo.BytesCount)
                .WithValueField(24, 8, FieldMode.Read, name: "FIFO1REM", valueProviderCallback: _ => incomingFifo.BytesLeft)
                ;

            Registers.FifoThresholdConfiguration.Define(this)
                .WithValueField(0, 6, out fifoInterruptReadThreshold, name: "FIFORTHR")
                .WithReservedBits(6, 2)
                .WithValueField(8, 6, out fifoInterruptWriteThreshold, name: "FIFOWTHR")
                .WithReservedBits(14, 18)
                .WithChangeCallback((_, __) => UpdateFifoThresholdInterruptStatus())
                ;

            Registers.FifoPop.Define(this)
                .WithValueField(0, 32, FieldMode.Read, name: "FIFODOUT", valueProviderCallback: _ =>
                {
                    // "Will advance the internal read pointer of the incoming FIFO (FIFO1) when read, if POPWR is not active.
                    // If POPWR is active, a write to this register is needed to advance the internal FIFO pointer."
                    if(!(writePopToAdvanceReadPointer.Value ? incomingFifo.TryPeek(out var value) : incomingFifo.TryPop(out value)))
                    {
                        this.Log(LogLevel.Warning, "Failed to read from incoming FIFO");
                        InterruptStatusSet(IoMasterInterrupts.ReadFifoUnderflow, true);
                    }
                    return value;
                }, writeCallback: (_, __) =>
                {
                    if(writePopToAdvanceReadPointer.Value)
                    {
                        if(!incomingFifo.TryAdvancePointer())
                        {
                            this.Log(LogLevel.Warning, "Failed to advance the internal read pointer of the incoming FIFO");
                        }
                    }
                    else
                    {
                        this.Log(LogLevel.Warning, "Tried to write the FIFOPOP register but the POPWR isn't set");
                    }
                })
                ;

            Registers.FifoPush.Define(this)
                .WithValueField(0, 32, FieldMode.Write, name: "FIFODIN", writeCallback: (_, newValue) =>
                {
                    if(!outgoingFifo.TryPush((uint)newValue))
                    {
                        this.Log(LogLevel.Warning, "Failed to write to the outgoing FIFO (value: 0x{0})", newValue);
                        InterruptStatusSet(IoMasterInterrupts.WriteFifoOverflow, true);
                    }
                })
                ;

            Registers.FifoControl.Define(this, 0x00000002)
                .WithFlag(0, out writePopToAdvanceReadPointer, name: "POPWR")
                .WithFlag(1, name: "FIFORSTN", writeCallback: (_, newValue) =>
                    {
                        // FIFORSTN is an inversed reset flag; FIFOs are reset when this flag is 0.
                        incomingFifo.ResetFlag = !newValue;
                        outgoingFifo.ResetFlag = !newValue;
                    },
                    // The value should be the same for both FIFOs so it doesn't matter which is returned here.
                    valueProviderCallback: _ => incomingFifo.ResetFlag)
                .WithReservedBits(2, 30)
                ;

            Registers.FifoPointers.Define(this)
                .WithValueField(0, 4, FieldMode.Read, name: "FIFOWPTR", valueProviderCallback: _ => outgoingFifo.Pointer)
                .WithReservedBits(4, 4)
                .WithValueField(8, 4, FieldMode.Read, name: "FIFORPTR", valueProviderCallback: _ => incomingFifo.Pointer)
                .WithReservedBits(12, 20)
                ;

            // Some software expects values written to
            // IOCLKEN, FSEL, DIVEN, LOWPER, TOTPER to be retained
            Registers.IOClockConfiguration.Define(this)
                .WithFlag(0, name: "IOCLKEN")
                .WithReservedBits(1, 7)
                .WithValueField(8, 3, name: "FSEL")
                .WithTaggedFlag("DIV3", 11)
                .WithFlag(12, name: "DIVEN")
                .WithReservedBits(13, 3)
                .WithValueField(16, 8, name: "LOWPER")
                .WithValueField(24, 8, name: "TOTPER")
                ;

            Registers.SubmoduleControl.Define(this)
                .WithFlag(0, out spiMasterEnabled, name: "SMOD0EN")
                .WithEnumField<DoubleWordRegister, SubmoduleTypes>(1, 3, FieldMode.Read, name: "SMOD0TYPE", valueProviderCallback: _ => SubmoduleTypes.SpiMaster)
                .WithFlag(4, out i2cMasterEnabled, name: "SMOD1EN")
                .WithEnumField<DoubleWordRegister, SubmoduleTypes>(5, 3, FieldMode.Read, name: "SMOD1TYPE", valueProviderCallback: _ => SubmoduleTypes.I2CMaster)
                .WithTaggedFlag("SMOD2EN", 8)
                // It should be I2SMaster_Slave (0x4), but I2S isn't currently supported so let's mark it as NotInstalled.
                .WithEnumField<DoubleWordRegister, SubmoduleTypes>(9, 3, FieldMode.Read, name: "SMOD2TYPE", valueProviderCallback: _ => SubmoduleTypes.NotInstalled)
                .WithReservedBits(12, 20)
                .WithWriteCallback((_, __) =>
                {
                    if(spiMasterEnabled.Value && i2cMasterEnabled.Value)
                    {
                        this.Log(LogLevel.Warning, "Both SPI and I2C modules have been enabled");
                        spiMasterEnabled.Value = false;
                        i2cMasterEnabled.Value = false;
                    }
                })
                ;

            Registers.CommandAndOffset.Define(this)
                .WithEnumField(0, 4, out transactionCommand, name: "CMD")
                .WithValueField(4, 3, out transactionOffsetCount, name: "OFFSETCNT")
                .WithFlag(7, out transactionContinue, name: "CONT")
                .WithValueField(8, 12, out transactionSize, name: "TSIZE")
                .WithValueField(20, 2, out spiSlaveSelect, name: "CMDSEL")
                .WithReservedBits(22, 2)
                .WithValueField(24, 8, out transactionOffsetLow, name: "OFFSETLO")
                .WithWriteCallback((_, __) =>
                {
                    this.Log(LogLevel.Debug,
                            "Transaction received for #{0}; command: {1}, size: {2}, offset: <count: {3}, low=0x{4:X2}, high=0x{5:X8}>, cont: {6}",
                            PrettyPendingPeripheral, transactionCommand.Value, transactionSize.Value, transactionOffsetCount.Value,
                            transactionOffsetLow.Value, transactionOffsetHigh.Value, transactionContinue.Value);

                    if(!spiMasterEnabled.Value && !i2cMasterEnabled.Value)
                    {
                        this.Log(LogLevel.Error, "Invalid operation; SPI/I2C Master inferfaces are disabled!");
                        return;
                    }

                    if(activeTransactionCommand.Value != Commands.None)
                    {
                        this.Log(LogLevel.Error, "Dropping the new transaction received for #{0}: {1}; {2} on {3} is still being processed.",
                            PrettyPendingPeripheral, transactionCommand.Value, activeTransactionCommand.Value, PrettyActivePeripheral);
                        return;
                    }

                    if(!IsTransactionValid(transactionCommand.Value, (uint)transactionSize.Value, (uint)transactionOffsetCount.Value,
                            (int)spiSlaveSelect.Value, out var errorMessage))
                    {
                        this.Log(LogLevel.Error, errorMessage);
                        activeTransactionStatus.Value = Status.Error;
                        status = Status.Idle;
                        InterruptStatusSet(IoMasterInterrupts.IllegalCommand);
                        return;
                    }

                    // Preserve important values for the transaction being currently processed.
                    // Only the command and size left values are accessible through registers.
                    activeTransactionCommand.Value = transactionCommand.Value;
                    activeTransactionContinue = transactionContinue.Value;
                    activeSpiSlaveSelect = (int)spiSlaveSelect.Value;
                    activeTransactionSizeLeft.Value = transactionSize.Value;

                    SendTransactionOffset((uint)transactionOffsetCount.Value);

                    if(activeTransactionSizeLeft.Value == 0)
                    {
                        // As this is 0-size TX transaction and we already send transaction offset,
                        // there is nothing more to do.
                        TryFinishTransaction();
                        return;
                    }

                    status = Status.Active;

                    while(activeTransactionSizeLeft.Value > 0)
                    {
                        if(activeTransactionCommand.Value == Commands.Read)
                        {
                            if(!incomingFifo.TryReceiveAndPush(ReceiveData))
                            {
                                this.Log(LogLevel.Debug, "Cannot push more data to the incoming FIFO; {0}B remain to complete the read command.",
                                    activeTransactionSizeLeft.Value);
                                break;
                            }
                        }
                        else if(activeTransactionCommand.Value == Commands.Write)
                        {
                            if(!outgoingFifo.TryPop(out var value))
                            {
                                this.Log(LogLevel.Debug, "No more data in the outgoing FIFO; {0}B remain to complete the write command.",
                                    activeTransactionSizeLeft.Value);
                                break;
                            }
                            SendData(value);
                        }  // No else because only Read and Write commands are handled after 'IsTransactionValid'.
                    }

                    if(activeTransactionSizeLeft.Value != 0)
                    {
                        activeTransactionStatus.Value = Status.Wait;
                    }
                })
                ;

            Registers.DcxControlAndCeUsageSelection.Define(this)
                .WithTag("DCXSEL", 0, 4)
                .WithTaggedFlag("DCXEN", 4)
                .WithReservedBits(5, 27)
                ;

            Registers.HighOrderBytesBfOffsetForIOTransaction.Define(this)
                .WithValueField(0, 32, out transactionOffsetHigh, name: "OFFSETHI")
                ;

            Registers.CommandStatus.Define(this)
                // This field is designed to hold the value written to CMD. The MSB is stated as unused.
                .WithEnumField(0, 5, out activeTransactionCommand, FieldMode.Read, name: "CCMD")
                .WithEnumField(5, 3, out activeTransactionStatus, FieldMode.Read, name: "CMDSTAT")
                .WithValueField(8, 12, out activeTransactionSizeLeft, FieldMode.Read, name: "CTSIZE")
                .WithReservedBits(20, 12)
                ;

            Registers.IOMasterInterruptsEnable.Define(this)
                .WithFlags(0, IoMasterInterruptsCount, out ioMasterInterruptsEnableFlags, name: "INTENi")
                .WithReservedBits(15, 17)
                .WithChangeCallback((_, __) => UpdateIRQ())
                ;

            Registers.IOMasterInterruptsStatus.Define(this)
                .WithFlags(0, IoMasterInterruptsCount, out ioMasterInterruptsStatusFlags, FieldMode.Read, name: "INTSTATi")
                .WithReservedBits(15, 17)
                ;

            Registers.IOMasterInterruptsClear.Define(this)
                .WithFlags(0, IoMasterInterruptsCount, FieldMode.Write, writeCallback: (interrupt, _, newValue) =>
                {
                    if(newValue)
                    {
                        InterruptStatusSet((IoMasterInterrupts)interrupt, false);
                    }
                }, name: "INTCLRi")
                // IgnoredBits not to trigger warnings when 0xFFFFFFFF is written to clear all INTs.
                .WithIgnoredBits(15, 17)
                ;

            Registers.IOMasterInterruptsSet.Define(this)
                .WithFlags(0, IoMasterInterruptsCount, FieldMode.Write, writeCallback: (interrupt, _, newValue) =>
                {
                    if(newValue)
                    {
                        InterruptStatusSet((IoMasterInterrupts)interrupt, true);
                    }
                }, name: "INTSETi")
                .WithReservedBits(15, 17)
                ;

            Registers.DmaTriggerEnable.Define(this)
                .WithTaggedFlag("DCMDCMPEN", 0)
                .WithTaggedFlag("DTHREN", 1)
                .WithReservedBits(2, 30)
                ;

            Registers.DmaTriggerStatus.Define(this)
                .WithTaggedFlag("DCMDCMP", 0)
                .WithTaggedFlag("DTHR", 1)
                .WithTaggedFlag("DTOTCMP", 2)
                .WithReservedBits(3, 29)
                ;

            Registers.DmaConfiguration.Define(this)
                .WithTaggedFlag("DMAEN", 0)
                .WithTaggedFlag("DMADIR", 1)
                .WithReservedBits(2, 6)
                .WithTaggedFlag("DMAPRI", 8)
                .WithTaggedFlag("DPWROFF", 9)
                .WithReservedBits(10, 22)
                ;

            Registers.DmaTotalTransferCount.Define(this)
                .WithTag("TOTCOUNT", 0, 12)
                .WithReservedBits(12, 20)
                ;

            Registers.DmaTargetAddress.Define(this)
                .WithTag("TARGADDR", 0, 29)
                .WithReservedBits(29, 3)
                ;

            Registers.DmaStatus.Define(this)
                .WithTaggedFlag("DMATIP", 0)
                .WithTaggedFlag("DMACPL", 1)
                .WithTaggedFlag("DMAERR", 2)
                .WithReservedBits(3, 29)
                ;

            Registers.CommandQueueConfiguration.Define(this)
                .WithTaggedFlag("CQEN", 0)
                .WithTaggedFlag("CQPRI", 1)
                .WithTag("MSPIFLGSEL", 2, 2)
                .WithReservedBits(4, 28)
                ;

            Registers.CommandQueueTargetReadAddress.Define(this)
                .WithReservedBits(0, 2)
                .WithTag("CQADDR", 2, 27)
                .WithReservedBits(29, 3)
                ;

            Registers.CommandQueueStatus.Define(this)
                .WithTaggedFlag("CQTIP", 0)
                .WithTaggedFlag("CQPAUSED", 1)
                .WithTaggedFlag("CQERR", 2)
                .WithReservedBits(3, 29)
                ;

            Registers.CommandQueueFlag.Define(this)
                .WithTag("CQFLAGS", 0, 16)
                .WithTag("CQIRQMASK", 16, 16)
                ;

            Registers.CommandQueueFlagSetClear.Define(this)
                .WithTag("CQFSET", 0, 8)
                .WithTag("CQFTGL", 8, 8)
                .WithTag("CQFCLR", 16, 8)
                .WithReservedBits(24, 8)
                ;

            Registers.CommandQueuePauseEnable.Define(this)
                .WithTag("CQPEN", 0, 16)
                .WithReservedBits(16, 16)
                ;

            Registers.CommandQueueCurrentIndexValue.Define(this)
                .WithTag("CQCURIDX", 0, 8)
                .WithReservedBits(8, 24)
                ;

            Registers.CommandQueueEndIndexValue.Define(this)
                .WithTag("CQENDIDX", 0, 8)
                .WithReservedBits(8, 24)
                ;

            Registers.IOModuleStatus.Define(this)
                .WithTaggedFlag("ERR", 0)
                .WithFlag(1, FieldMode.Read, name: "CMDACT", valueProviderCallback: _ => status == Status.Active)
                .WithFlag(2, FieldMode.Read, name: "IDLEST", valueProviderCallback: _ => status == Status.Idle)
                .WithReservedBits(3, 29)
                ;

            Registers.SpiModuleMasterConfiguration.Define(this, 0x00200000)
                .WithTaggedFlag("SPOL", 0)
                .WithTaggedFlag("SPHA", 1)
                .WithTaggedFlag("FULLDUP", 2)
                .WithReservedBits(3, 13)
                .WithTaggedFlag("WTFC", 16)
                .WithTaggedFlag("RDFC", 17)
                .WithTaggedFlag("MOSIINV", 18)
                .WithReservedBits(19, 1)
                .WithTaggedFlag("WTFCIRQ", 20)
                .WithTaggedFlag("WTFCPOL", 21)
                .WithTaggedFlag("RDFCPOL", 22)
                .WithTaggedFlag("SPILSB", 23)
                .WithTag("DINDLY", 24, 3)
                .WithTag("DOUTDLY", 27, 3)
                .WithTaggedFlag("MSPIRST", 30)
                .WithReservedBits(31, 1)
                ;

            // Some software expects values written to
            // SDADLY, SCLENDLY and SDAENDLY to be retined
            Registers.I2CMasterConfiguration.Define(this)
                .WithFlag(0, out i2cExtendedAdressingMode, name: "ADDRSZ")
                .WithTaggedFlag("I2CLSB", 1)
                .WithTaggedFlag("ARBEN", 2)
                .WithReservedBits(3, 1)
                .WithValueField(4, 2, name: "SDADLY")
                .WithFlag(6, name: "MI2CRST")
                .WithReservedBits(7, 1)
                .WithValueField(8, 4, name: "SCLENDLY")
                .WithValueField(12, 4, name: "SDAENDLY")
                .WithTag("SMPCNT", 16, 8)
                .WithTaggedFlag("STRDIS", 24)
                .WithReservedBits(25, 7)
                ;

            Registers.I2CDeviceConfiguration.Define(this)
                .WithValueField(0, 10, name: "DEVADDR",
                    valueProviderCallback: _ => i2cSlaveAddress,
                    writeCallback: (_, value) =>
                    {
                        if(!i2cExtendedAdressingMode.Value && value > 0x7F)
                        {
                            value &= 0x7F;
                            this.Log(LogLevel.Warning, "Tried to set 10-bit address with extended mode disabled; truncated to 7-bit");
                        }
                        i2cSlaveAddress = (uint)value;
                    })
                .WithReservedBits(10, 22)
                ;

            Registers.I2SControl.Define(this)
                .WithTaggedFlag("I2SEN", 0)
                .WithTaggedFlag("RXTXN", 1)
                .WithTaggedFlag("CLKMS", 2)
                .WithTaggedFlag("SE", 3)
                .WithTag("CHANSIZE", 4, 5)
                .WithTag("SAMPLESIZE", 9, 5)
                .WithTag("BOFFSET", 14, 5)
                .WithTag("CHANCNT", 19, 3)
                .WithTaggedFlag("LSBFIRST", 22)
                .WithTaggedFlag("CLKGAP", 23)
                .WithTag("CTRLSPARE", 24, 8)
                ;

            Registers.I2SClockControl.Define(this)
                .WithTaggedFlag("ASRCEN", 0)
                .WithTaggedFlag("ASRCCLKSEL", 1)
                .WithTag("I2SCLKSEL", 2, 2)
                .WithTag("ASEL", 4, 3)
                .WithReservedBits(7, 25)
                ;

            Registers.I2SFrameSyncControl.Define(this)
                .WithTag("FSLEN", 0, 5)
                .WithTaggedFlag("FSPOL", 5)
                .WithTaggedFlag("FSEDGE", 6)
                .WithReservedBits(7, 1)
                .WithTag("FSOFFSET", 8, 4)
                .WithReservedBits(12, 20)
                ;

            Registers.IOModuleDebug.Define(this)
                .WithTaggedFlag("DBGEN", 0)
                .WithTaggedFlag("IOCLKON", 1)
                .WithTaggedFlag("APBCLKON", 2)
                .WithTag("DBGDATA", 3, 29)
                ;
        }

        private void IncomingFifoCountChangeAction(Fifo fifo, uint currentCount, uint previousCount)
        {
            // Ignore change in count if it didn't decrease
            if(currentCount >= previousCount)
            {
                return;
            }

            // Receive more data if there's a space to receive and Read command awaits.
            if(!fifo.Full && activeTransactionCommand.Value == Commands.Read && activeTransactionSizeLeft.Value > 0)
            {
                if(fifo.TryReceiveAndPush(ReceiveData))
                {
                    this.Log(LogLevel.Noisy, "Unfinished read command found and incoming FIFO has a space; receiving...");
                }
            }
            UpdateFifoThresholdInterruptStatus();
        }

        private void InterruptStatusSet(IoMasterInterrupts interrupt, bool value = true)
        {
            ioMasterInterruptsStatusFlags[(int)interrupt].Value = value;
            UpdateIRQ();
        }

        private bool IsTransactionValid(Commands command, uint size, uint offsetCount, int spiSlaveSelect, out string errorMessage)
        {
            errorMessage = null;
            if(command != Commands.Read && command != Commands.Write)
            {
                errorMessage = $"Unsupported transaction command: {command}";
            }
            else if(command == Commands.Read && size == 0)
            {
                errorMessage = "Read transaction with size 0 is illegal.";
            }
            else if(command == Commands.Write && size != 0 && outgoingFifo.Empty)
            {
                errorMessage = $"{size}-byte write requested but the outgoing FIFO is empty.";
            }
            else if(offsetCount > 5)
            {
                errorMessage = $"Invalid transaction offset count: {offsetCount}";
            }
            else if(spiMasterEnabled.Value && !spiPeripherals.ContainsKey(spiSlaveSelect))
            {
                errorMessage = $"Transaction cannot be completed. There's no SPI peripheral registered with ID: {spiSlaveSelect}";
            }
            else if(i2cMasterEnabled.Value && !i2cPeripherals.ContainsKey((int)i2cSlaveAddress))
            {
                errorMessage = $"Transaction cannot be completed. There's no I2C peripheral registered with ID: {i2cSlaveAddress}";
            }
            return errorMessage == null;
        }

        private void OutgoingFifoCountChangeAction(Fifo fifo, uint currentCount, uint previousCount)
        {
            // Ignore if we are currently sending data
            if(currentCount <= previousCount)
            {
                return;
            }

            // Send more data if there's data to send and Write command awaits.
            if(!fifo.Empty && activeTransactionCommand.Value == Commands.Write && activeTransactionSizeLeft.Value > 0)
            {
                if(fifo.TryPop(out var value))
                {
                    this.Log(LogLevel.Noisy, "Unfinished write command found and outgoing FIFO contains data; sending 0x{0:X}...", value);
                    SendData(value);
                }
            }
            UpdateFifoThresholdInterruptStatus();
        }

        private uint ReceiveData()
        {
            if(activeTransactionSizeLeft.Value > 0)
            {
                var bytesToReceive = Math.Min(4, (uint)activeTransactionSizeLeft.Value);
                uint result = 0;
                if(ActiveTransactionPeripheral is ISPIPeripheral spiPeripheral)
                {
                    for(int i = 0; i < bytesToReceive; i++)
                    {
                        BitHelper.UpdateWithShifted(ref result, spiPeripheral.Transmit(0), (int)(i * 8), 8);
                    }
                }
                else if(ActiveTransactionPeripheral is II2CPeripheral i2cPeripheral)
                {
                    var data = i2cPeripheral.Read((int)bytesToReceive);
                    foreach(var item in data.Select((value, index) => new { index, value }))
                    {
                        BitHelper.UpdateWithShifted(ref result, item.value, (int)(item.index * 8), 8);
                    }
                }
                else
                {
                    // This code should be unreachable
                    throw new ArgumentException("Peripheral has to be selected before receiving data!");
                }
                activeTransactionSizeLeft.Value -= bytesToReceive;
                TryFinishTransaction();
                return result;
            }
            else
            {
                throw new ArgumentException($"Data shouldn't be received if activeTransactionSizeLeft equals 0!");
            }
        }

        private void Send(uint data, uint size, bool forceMSBFirst = false)
        {
            if(ActiveTransactionPeripheral is ISPIPeripheral spiPeripheral)
            {
                var dataBytes = BitHelper.GetBytesFromValue(data, (int)size, reverse: !forceMSBFirst);
                foreach(var dataByte in dataBytes)
                {
                    spiPeripheral.Transmit(dataByte);
                    this.Log(LogLevel.Noisy, "Byte sent to the SPI peripheral: 0x{0:X}", dataByte);
                }
            }
            else if(ActiveTransactionPeripheral is II2CPeripheral i2cPeripheral)
            {
                var dataBytes = BitHelper.GetBytesFromValue(data, (int)size, reverse: !forceMSBFirst);
                i2cPeripheral.Write(dataBytes);
                this.Log(LogLevel.Noisy, "{0} byte(s) sent to the I2C peripheral: 0x{0:X08}", size, data);
            }
            else
            {
                // This code should be unreachable
                throw new ArgumentException("Peripheral has to be selected before sending data!");
            }
        }

        private void SendData(uint value)
        {
            if(activeTransactionSizeLeft.Value > 0)
            {
                var bytesToSend = Math.Min(4, (uint)activeTransactionSizeLeft.Value);
                Send(value, bytesToSend);
                activeTransactionSizeLeft.Value -= bytesToSend;
                TryFinishTransaction();
            }
            else
            {
                throw new ArgumentException("Data shouldn't be sent if activeTransactionSizeLeft equals 0!");
            }
        }

        private void SendTransactionOffset(uint count)
        {
            // Depending on the offset count:
            // * for high=0xDEADBEEF, low=0x12: count=1 sends only 0x12, count=2: 0xEF12...
            // * transfer always begins with the MSB of the resulting value (0xEF for the count=2 example).
            if(count > 0)
            {
                if(count > 1)
                {
                    Send((uint)transactionOffsetHigh.Value, count - 1, forceMSBFirst: true);
                }
                Send((uint)transactionOffsetLow.Value, 1);
            }
        }

        private bool TryFinishTransaction()
        {
            if(activeTransactionSizeLeft.Value == 0)
            {
                this.Log(LogLevel.Noisy, "Command completed: {0}", activeTransactionCommand.Value);
                if(activeTransactionContinue)
                {
                    this.Log(LogLevel.Noisy, "The transmission won't be finished; the CONT flag was sent with the command.");
                }
                else
                {
                    if(ActiveTransactionPeripheral is ISPIPeripheral spiPeripheral)
                    {
                        spiPeripheral.FinishTransmission();
                    }
                    else if(ActiveTransactionPeripheral is II2CPeripheral i2cPeripheral)
                    {
                        i2cPeripheral.FinishTransmission();
                    }
                    else
                    {
                        // This code should be unreachable
                        throw new ArgumentException("Trying to finish transaction for which peripherial wasn't chosen");
                    }
                }
                activeTransactionCommand.Value = Commands.None;

                // Not sure if these are valid for the continuous transmission.
                activeTransactionStatus.Value = Status.Idle;
                status = Status.Idle;
                InterruptStatusSet(IoMasterInterrupts.CommandComplete);

                return true;
            }
            return false;
        }

        private void UpdateFifoThresholdInterruptStatus()
        {
            InterruptStatusSet(IoMasterInterrupts.FifoThreshold, value:
                outgoingFifo.BytesCount < fifoInterruptWriteThreshold.Value
                || incomingFifo.BytesCount > fifoInterruptReadThreshold.Value
            );
        }

        private void UpdateIRQ()
        {
            var newIrqState = false;
            for(var i = 0; i < IoMasterInterruptsCount; i++)
            {
                if(ioMasterInterruptsEnableFlags[i].Value && ioMasterInterruptsStatusFlags[i].Value)
                {
                    newIrqState = true;
                    break;
                }
            }

            if(newIrqState != IRQ.IsSet)
            {
                this.Log(LogLevel.Debug, "{0} IRQ", newIrqState ? "Setting" : "Resetting");
                IRQ.Set(newIrqState);
            }
        }

        private void Register<T>(Dictionary<int, T> container, T peripheral, TypedNumberRegistrationPoint<int> registrationPoint) where T : IPeripheral
        {
            if(container.ContainsKey(registrationPoint.Address))
            {
                throw new RegistrationException("The specified registration point is already in use.");
            }
            container.Add(registrationPoint.Address, peripheral);
            machine.RegisterAsAChildOf(this, peripheral, registrationPoint);
        }

        private void Unregister<T>(Dictionary<int, T> container, T peripheral) where T : IPeripheral
        {
            var toRemove = container.Where(x => x.Value.Equals(peripheral)).Select(x => x.Key).ToList(); //ToList required, as we remove from the source
            if(toRemove.Count == 0)
            {
                throw new RegistrationException("The specified peripheral was never registered.");
            }
            foreach(var key in toRemove)
            {
                container.Remove(key);
            }
            machine.UnregisterAsAChildOf(this, peripheral);
        }

        private string PrettyPendingPeripheral
        {
            get
            {
                if(spiMasterEnabled.Value)
                {
                    return $"SPI#{spiSlaveSelect.Value}";
                }
                else if(i2cMasterEnabled.Value)
                {
                    return $"I2C#{i2cSlaveAddress}";
                }
                return String.Empty;
            }
        }

        private string PrettyActivePeripheral
        {
            get
            {
                if(spiMasterEnabled.Value)
                {
                    return $"SPI#{activeSpiSlaveSelect}";
                }
                else if(i2cMasterEnabled.Value)
                {
                    return $"I2C#{i2cSlaveAddress}";
                }
                return String.Empty;
            }
        }

        private IPeripheral ActiveTransactionPeripheral
        {
            get
            {
                if(activeTransactionCommand.Value == Commands.None)
                {
                    return null;
                }
                else if(spiMasterEnabled.Value)
                {
                    return spiPeripherals[activeSpiSlaveSelect];
                }
                else if(i2cMasterEnabled.Value)
                {
                    return i2cPeripherals[(int)i2cSlaveAddress];
                }
                return null;
            }
        }

        private IEnumRegisterField<Commands> activeTransactionCommand;
        private IValueRegisterField activeTransactionSizeLeft;
        private IEnumRegisterField<Status> activeTransactionStatus;
        private IValueRegisterField fifoInterruptReadThreshold;
        private IValueRegisterField fifoInterruptWriteThreshold;
        private IFlagRegisterField[] ioMasterInterruptsEnableFlags;
        private IFlagRegisterField[] ioMasterInterruptsStatusFlags;
        private IFlagRegisterField spiMasterEnabled;
        private IFlagRegisterField i2cMasterEnabled;
        private IEnumRegisterField<Commands> transactionCommand;
        private IFlagRegisterField transactionContinue;
        private IValueRegisterField transactionOffsetCount;
        private IValueRegisterField transactionOffsetHigh;
        private IValueRegisterField transactionOffsetLow;
        private IValueRegisterField transactionSize;
        private IValueRegisterField spiSlaveSelect;
        private IFlagRegisterField writePopToAdvanceReadPointer;
        private IFlagRegisterField i2cExtendedAdressingMode;

        private bool activeTransactionContinue;
        private int activeSpiSlaveSelect;
        private uint i2cSlaveAddress;
        private Status status;

        /*
            Both FIFOs occupy a single 64-byte memory:
            * 0x00 -- 0x1F outgoingFifo: "FIFO 0 (written by MCU, read by interface)",
            * 0x20 -- 0x3F incomingFifo: "FIFO 1 (written by interface, read by MCU)"
            Queues aren't used because random access is also needed.
        */
        private readonly Fifo incomingFifo;
        private readonly Fifo outgoingFifo;
        private readonly Dictionary<int, ISPIPeripheral> spiPeripherals;
        private readonly Dictionary<int, II2CPeripheral> i2cPeripherals;
        private readonly IMachine machine;

        private const int IoMasterInterruptsCount = 15;
        private const int MaxSpiPeripheralsConnected = 4;

        private class Fifo
        {
            public Fifo(string name, IPeripheral owner)
            {
                this.name = name;
                this.owner = owner;
                Reset();
            }

            public uint DirectGet(uint index)
            {
                if(CheckResetFlag("get"))
                {
                    return memory[index];
                }
                return 0x0;
            }

            public void DirectSet(uint index, uint value)
            {
                if(CheckResetFlag("set"))
                {
                    memory[index] = value;
                }
            }

            public void Reset()
            {
                SoftwareReset();
                resetFlag = false;
            }

            public override string ToString()
            {
                StringBuilder builder = new StringBuilder();
                builder.AppendFormat("{0}: ", name);
                builder.AppendFormat("Count: {0}; values: ", Count, headIndex, tailIndex);
                for(int index = headIndex; index < headIndex + Count; index++)
                {
                    builder.AppendFormat("0x{0:X8} ", memory[index % DoubleWordCapacity]);
                }
                return builder.ToString();
            }

            public bool TryAdvancePointer()
            {
                if(CheckResetFlag("advance the pointer") && Check(!Empty, "Cannot advance the pointer; FIFO is empty."))
                {
                    // Clear the current head. It won't be read with Peek/Pop without a prior
                    // setting it with Push but it could be read with a random access.
                    memory[headIndex] = 0x0;

                    headIndex = (headIndex + 1) % DoubleWordCapacity;
                    Count--;
                    return true;
                }
                return false;
            }

            public bool TryPeek(out uint value, string actionName = "peek")
            {
                if(CheckResetFlag(actionName) && Check(!Empty, $"Cannot {actionName}; FIFO is empty."))
                {
                    value = memory[headIndex];
                    return true;
                }
                value = 0x0;
                return false;
            }

            public bool TryPop(out uint value)
            {
                if(TryPeek(out value, actionName: "pop"))
                {
                    TryAdvancePointer();
                    return true;
                }
                return false;
            }

            public bool TryPush(uint value)
            {
                return TryReceiveAndPush(() => value);
            }

            // To prevent losing the received value, the receiveFunction will only be called if push is possible.
            public bool TryReceiveAndPush(Func<uint> receiveFunction)
            {
                if(CheckResetFlag("push") && Check(!Full, "Cannot push; FIFO is full."))
                {
                    Push(receiveFunction());
                    return true;
                }
                return false;
            }

            public Action<Fifo, uint, uint> CountChangeAction { get; set; }

            public uint BytesCapacity => DoubleWordCapacity * 4;

            public uint BytesCount => Count * 4;

            public uint BytesLeft => (DoubleWordCapacity * 4) - BytesCount;

            public bool Empty => Count == 0;

            public bool Full => Count == DoubleWordCapacity;

            public uint Pointer => (uint)headIndex;

            public bool ResetFlag
            {
                get => resetFlag;
                set
                {
                    if(!resetFlag && value)
                    {
                        SoftwareReset();
                    }
                    resetFlag = value;
                }
            }

            private bool Check(bool condition, string errorMessage)
            {
                if(!condition)
                {
                    owner.DebugLog("{0}: {1}", name, errorMessage);
                    return false;
                }
                return true;
            }

            private bool CheckResetFlag(string actionName)
            {
                return Check(!resetFlag, $"Cannot {actionName}; the reset flag is set.");
            }

            private void ClearMemory()
            {
                for(int i = 0; i < DoubleWordCapacity; i++)
                {
                    memory[i] = 0x0;
                }
            }

            private void Push(uint value)
            {
                if(Full)
                {
                    throw new ArgumentException($"Cannot push; the {name} is full!");
                }
                tailIndex = (tailIndex + 1) % DoubleWordCapacity;
                memory[tailIndex] = value;
                Count++;
            }

            private void SoftwareReset()
            {
                ClearMemory();
                Count = 0;
                headIndex = 0;
                tailIndex = -1;
            }

            private uint Count
            {
                get => count;
                set
                {
                    if(value < 0 || value > DoubleWordCapacity)
                    {
                        throw new ArgumentException($"{name}: Invalid value for Count: {value} (Capacity: {DoubleWordCapacity})");
                    }
                    var previousCount = count;
                    count = value;
                    CountChangeAction?.Invoke(this, count, previousCount);
                }
            }

            private uint count;
            private int headIndex;
            private bool resetFlag;
            private int tailIndex = -1;

            private readonly uint[] memory = new uint[DoubleWordCapacity];
            private readonly string name;
            private readonly IPeripheral owner;

            private const int DoubleWordCapacity = 8;
        }

        private enum Commands
        {
            None = 0x0,
            Write = 0x1,
            Read = 0x2,
            TestModeWrite = 0x3,
            TestModeRead = 0x4,
        }

        private enum Status
        {
            Error = 0x1,
            Active = 0x2,
            Idle = 0x4,
            Wait = 0x6,
        }

        private enum IoMasterInterrupts
        {
            CommandComplete,
            FifoThreshold,
            ReadFifoUnderflow,
            WriteFifoOverflow,
            I2CNak,
            IllegalFifoAccess,
            IllegalCommand,
            StartCommand,
            StopCommand,
            ArbitrationLoss,
            DmaComplete,
            DmaError,
            CommandQueuePaused,
            // No sure what "UPD" means here. This is the full description:
            // "CQ write operation performed a register write with the register address bit 0 set to 1.
            // The low address bits in the CQ address fields are unused and bit 0 can be used to trigger
            // an interrupt to indicate when this register write is performed by the CQ operation."
            CommandQueueUPD,
            CommandQueueError,
        }

        private enum Registers : long
        {
            OutgoingFifoAccessPort = 0x0,
            IncomingFifoAccessPort = 0x20,
            FifoSizeAndRemainingSlotsOpenValues = 0x100,
            FifoThresholdConfiguration = 0x104,
            FifoPop = 0x108,
            FifoPush = 0x10C,
            FifoControl = 0x110,
            FifoPointers = 0x114,
            IOClockConfiguration = 0x118,
            SubmoduleControl = 0x11C,
            CommandAndOffset = 0x120,
            DcxControlAndCeUsageSelection = 0x124,
            HighOrderBytesBfOffsetForIOTransaction = 0x128,
            CommandStatus = 0x12C,
            IOMasterInterruptsEnable = 0x200,
            IOMasterInterruptsStatus = 0x204,
            IOMasterInterruptsClear = 0x208,
            IOMasterInterruptsSet = 0x20C,
            DmaTriggerEnable = 0x210,
            DmaTriggerStatus = 0x214,
            DmaConfiguration = 0x218,
            DmaTotalTransferCount = 0x21C,
            DmaTargetAddress = 0x220,
            DmaStatus = 0x224,
            CommandQueueConfiguration = 0x228,
            CommandQueueTargetReadAddress = 0x22C,
            CommandQueueStatus = 0x230,
            CommandQueueFlag = 0x234,
            CommandQueueFlagSetClear = 0x238,
            CommandQueuePauseEnable = 0x23C,
            CommandQueueCurrentIndexValue = 0x240,
            CommandQueueEndIndexValue = 0x244,
            IOModuleStatus = 0x248,
            SpiModuleMasterConfiguration = 0x280,
            I2CMasterConfiguration = 0x2C0,
            I2CDeviceConfiguration = 0x2C4,
            I2SControl = 0x300,
            I2SClockControl = 0x304,
            I2SFrameSyncControl = 0x308,
            IOModuleDebug = 0x388,
        }

        private enum SubmoduleTypes : uint
        {
            SpiMaster = 0x0,
            I2CMaster = 0x1,
            SpiSlave = 0x2,
            I2CSlave = 0x3,
            I2SMaster_Slave = 0x4,
            NotInstalled = 0x7,
        }
    }
}
namespace Antmicro.Renode.Peripherals.Miscellaneous
{
    // Functional CQ for software/index pause inputs; external flag inputs and timing are unsupported.
    public sealed class BlackwallIomCommandQueue
    {
        public BlackwallIomCommandQueue(ulong baseAddress,System.Func<uint,uint> readMemory,System.Action<long,uint> writeRegister,System.Action<uint> interrupt,System.Action<long,string,uint> block,int inputLevels=-1)
        { if(inputLevels < -1 || inputLevels>31) throw new System.ArgumentException("CQ input levels must be unknown(-1) or a five-bit mock vector"); InputLevels=inputLevels; this.baseAddress=baseAddress; this.readMemory=readMemory; this.writeRegister=writeRegister; this.interrupt=interrupt; this.block=block; Reset(); }
        public void Reset() { ClearRegisters(); Pairs=0; LastPairAddress=LastTarget=LastData=0; LastError="none"; }
        public void PowerDown() { ClearRegisters(); }
        private void ClearRegisters() { Configuration=Address=SoftwareFlags=CurrentIndex=EndIndex=PauseEnable=IrqMask=0; Paused=running=pauseSignal=false; addressRevision=0; }
        public bool Enabled => (Configuration&1)!=0;
        public uint Status => Enabled ? 1u|(Paused?2u:0u) : 0u;
        public uint KnownFlags => SoftwareFlags|(CurrentIndex==EndIndex ? 0x8000u:0u);
        public int InputLevels {get;}
        public uint AvailableFlagsMask => InputLevels<0 ? 0x80ffu:0xffffu;
        public uint EffectiveFlags
        {
            get
            {
                if(InputLevels<0) return KnownFlags;
                var x0=((uint)InputLevels^SoftwareFlags)&1u;
                var x1=(((uint)InputLevels^SoftwareFlags)>>1)&1u;
                return KnownFlags|(x0<<8)|(x1<<9)|((x0^1u)<<10)|((x1^1u)<<11)|((((uint)InputLevels^SoftwareFlags)&0x1cu)<<10);
            }
        }
        public static bool Owns(long offset) => offset>=0x228 && offset<=0x244 && (offset&3)==0;
        private static bool ValidSource(uint address) => (address&3)==0 && address>=0x20000000u && (ulong)address+8<=0x20380000ul;
        private void Fail(long offset,string reason,uint value=0) { LastError=reason; block(offset,"cq-"+reason,value); }
        public uint Read(long offset)
        {
            switch(offset)
            {
            case 0x228:return Configuration;case 0x22c:return Address;case 0x230:return Status;
            case 0x23c:return PauseEnable;case 0x240:return CurrentIndex;case 0x244:return EndIndex;
            case 0x234:if(InputLevels<0) { Fail(offset,"external-flags-unknown");return 0; } return EffectiveFlags|(IrqMask<<16);
            case 0x238:Fail(offset,"command-readback-unknown");return 0;
            default:Fail(offset,"unknown-read");return 0;
            }
        }
        public void Write(long offset,uint value)
        {
            switch(offset)
            {
            case 0x228:
                if((value&~3u)!=0) { Fail(offset,"external-selector",value);return; }
                if((value&1)!=0 && !ValidSource(Address)) { Fail(offset,"fetch-range",Address);return; }
                Configuration=value;
                if(!Enabled) { Paused=false;pauseSignal=false; }
                break;
            case 0x22c:
                if(!ValidSource(value) && !(value==0 && !Enabled)) { Fail(offset,"fetch-range",value);return; }
                Address=value;addressRevision++;break;
            case 0x230:Fail(offset,"status-read-only",value);return;
            case 0x234:
                if(((value>>16)&~AvailableFlagsMask)!=0) { Fail(offset,"irq-mask-unknown",value);return; }
                IrqMask=value>>16;break;
            case 0x238:
                var set=value&255;var toggle=(value>>8)&255;var clear=(value>>16)&255;
                if((set&toggle)!=0 || (set&clear)!=0 || (toggle&clear)!=0 || (value&0xff000000)!=0) { Fail(offset,"flag-overlap",value);return; }
                SoftwareFlags=((SoftwareFlags|set)^toggle)&~clear;break;
            case 0x23c:
                if((value&~AvailableFlagsMask)!=0) { Fail(offset,"pause-input-unknown",value);return; }
                PauseEnable=value;break;
            case 0x240:
                if(value>255) { Fail(offset,"index-width",value);return; }
                CurrentIndex=value;break;
            case 0x244:
                if(value>255) { Fail(offset,"index-width",value);return; }
                EndIndex=value;break;
            default:Fail(offset,"unknown-write",value);return;
            }
            Pump();
        }
        private void SetPaused(bool paused)
        {
            Paused=paused;
            var signal=Enabled && paused && (EffectiveFlags&PauseEnable&IrqMask)!=0;
            if(signal && !pauseSignal) interrupt(1u<<12);
            pauseSignal=signal;
        }
        private void Pump()
        {
            if(running || !Enabled) return;
            running=true;
            try
            {
                int steps=0;
                while(Enabled)
                {
                    if((EffectiveFlags&PauseEnable)!=0) { SetPaused(true);return; }
                    SetPaused(false);
                    if(steps>=4096) { Fail(0x228,"model-pair-budget",Address);return; }
                    if(!ValidSource(Address)) { Fail(0x22c,"fetch-range",Address);return; }
                    var source=Address;
                    var encodedTarget=readMemory(source);var data=readMemory(source+4);
                    var target=encodedTarget&~1u;
                    LastPairAddress=source;LastTarget=target;LastData=data;
                    if((target&3)!=0 || (ulong)target<baseAddress || (ulong)target>=baseAddress+0x400)
                    { Fail(0x228,"foreign-target",encodedTarget);return; }
                    var revision=addressRevision;
                    try { writeRegister((long)((ulong)target-baseAddress),data); }
                    catch { LastError="target-write-blocked";throw; }
                    if(revision==addressRevision) Address=source+8;
                    Pairs++;steps++;
                    if((encodedTarget&1)!=0) interrupt(1u<<13);
                }
                SetPaused(false);
            }
            finally { running=false; }
        }
        public uint Configuration {get;private set;}
        public uint Address {get;private set;}
        public uint SoftwareFlags {get;private set;}
        public uint CurrentIndex {get;private set;}
        public uint EndIndex {get;private set;}
        public uint PauseEnable {get;private set;}
        public uint IrqMask {get;private set;}
        public bool Paused {get;private set;}
        public long Pairs {get;private set;}
        public uint LastPairAddress {get;private set;}
        public uint LastTarget {get;private set;}
        public uint LastData {get;private set;}
        public string LastError {get;private set;}
        private bool running,pauseSignal;
        private ulong addressRevision;
        private readonly ulong baseAddress;
        private readonly System.Func<uint,uint> readMemory;
        private readonly System.Action<long,uint> writeRegister;
        private readonly System.Action<uint> interrupt;
        private readonly System.Action<long,string,uint> block;
    }
}

namespace Antmicro.Renode.Peripherals.Miscellaneous
{
using System.Linq;
using Antmicro.Renode.Core;
using Antmicro.Renode.Peripherals;
using Antmicro.Renode.Peripherals.Bus;
using Antmicro.Renode.Peripherals.CPU;
using Antmicro.Renode.Peripherals.SPI;
using Antmicro.Renode.Peripherals.I2C;
using Antmicro.Renode.Core.Structure;
    // Apollo510 boundary around a hash-pinned source-derived, FIFO-corrected polling engine.
    public sealed class BlackwallStrictIom : BlackwallPollingIomEngine, IPeripheral, IDoubleWordPeripheral, IBytePeripheral, IWordPeripheral, IQuadWordPeripheral
    {
        public BlackwallStrictIom(IMachine machine, BlackwallPeripheralPower power, int module=2,int cqInputLevels=-1):base(machine)
        {
            if(module<0 || module>7 || power==null || power.Mask!=(1u<<(module+1))) throw new System.ArgumentException("IOM module/power mismatch");
            Module=module; Power=power;
            CommandQueue=new BlackwallIomCommandQueue(BaseAddress,address=>machine.SystemBus.ReadDoubleWord(address),(offset,value)=>WriteDoubleWord(offset,value),RaiseQueueInterrupt,(offset,operation,value)=>Block(offset,4,operation,value),cqInputLevels);
            Power.ShutdownReady=()=>Quiescent;
            Power.PoweredOff+=PowerDown;
            Reset();
        }
        public new void Reset() { base.Reset(); CommandQueue?.Reset(); DmaTrigger=0; clock=i2cConfig=0; fifo=2; Reads=Writes=Commands=PowerDowns=AccessCount=I2CConfigurationWrites=0; LastI2CConfiguration=0; LastAddress=LastValue=0; LastWidth=0; LastOperation="none"; }
        private void PowerDown() { base.Reset(); CommandQueue.PowerDown(); DmaTrigger=0; clock=i2cConfig=0; fifo=2; PowerDowns++; }
        public void ResetThroughInterface() { ((IPeripheral)this).Reset(); }
        private void RaiseQueueInterrupt(uint mask) { base.WriteDoubleWord(0x20c,mask); }
        public BlackwallIomCommandQueue CommandQueue {get;}
        public uint DmaTrigger {get;private set;}
        private void Block(long offset,int width,string operation,ulong value=0)
        {
            AccessCount++; LastAddress=BaseAddress+(ulong)offset; LastWidth=width; LastValue=value; LastOperation=operation;
            throw new CpuAbortException("Blackwall unsupported IOM access "+LastOperation+" @0x"+LastAddress.ToString("x"));
        }
        private void Require(bool condition,long offset,string operation,uint value=0) { if(!condition) Block(offset,4,operation,value); }
        private uint Mask(long offset)
        {
            if(offset>=0 && offset<=0x3c && (offset&3)==0)return 0xffffffffu;
            switch(offset) {
            case 0x100:case 0x108:case 0x10c:case 0x128:case 0x220:case 0x234:case 0x388:return 0xffffffffu;
            case 0x104:return 0x3f3f;case 0x110:case 0x210:return 3;case 0x114:return 0xf0f;
            case 0x118:return 0xffff3f01;case 0x11c:return 0xff;case 0x120:return 0xff3fffff;case 0x124:return 0x1f;case 0x12c:return 0xfffff;
            case 0x200:case 0x204:case 0x208:case 0x20c:return 0x7fff;
            case 0x214:case 0x224:case 0x230:case 0x248:return 7;case 0x218:return 0x303;case 0x21c:return 0xfff;
            case 0x228:return 0xf;case 0x22c:return 0xfffffffc;case 0x238:return 0xffffff;case 0x23c:return 0xffff;
            case 0x240:case 0x244:return 0xff;case 0x280:return 0x7ff70007;case 0x2c0:return 0x1ffff77;case 0x2c4:return 0x3ff;
            default: return 0;
            }
        }
        public new uint ReadDoubleWord(long offset)
        {
            Require(Power.Phase=="on" && Mask(offset)!=0,offset,"read");
            if(BlackwallIomCommandQueue.Owns(offset)) { var result=CommandQueue.Read(offset); Reads++;return result; }
            Require(offset!=0x214 || DmaTrigger==0,offset,"read");
            if(offset==0x210) { Reads++;return DmaTrigger; }
            // DMA execution is unsupported; disabled DMA status is zero.
            uint value=offset>=0x210 && offset<=0x244 ? 0 : offset==0x118 ? clock : offset==0x110 ? fifo : offset==0x2c0 ? i2cConfig : base.ReadDoubleWord(offset)&Mask(offset);
            Reads++; return value;
        }
        public new void WriteDoubleWord(long offset,uint value)
        {
            Require(Power.Phase=="on" && Mask(offset)!=0,offset,"write",value);
            if(offset==0x208 && value==0xffffffffu)value=0x7fff;
            Require((value&~Mask(offset))==0,offset,"write",value);
            Require(!(offset>=0x20 && offset<=0x3c) && offset!=0x100 && offset!=0x108 && offset!=0x114 && offset!=0x12c && offset!=0x204 && offset!=0x248 && offset!=0x388,offset,"write",value);
            if(BlackwallIomCommandQueue.Owns(offset)) { CommandQueue.Write(offset,value); Writes++;return; }
            if(offset==0x210) { DmaTrigger=value; Writes++;return; }
            if(offset>=0x214 && offset<=0x224) { Require(value==0,offset,"write",value); Writes++; return; }
            if(offset==0x118) { clock=value; Writes++; return; }
            if(offset==0x11c)
            {
                Require((value&0x11)!=0x11,offset,"write",value);
                Require(((value^base.ReadDoubleWord(0x11c))&0x11)==0 || (base.ReadDoubleWord(0x12c)&31)==0,offset,"write",value);
            }
            if(offset==0x280) Require((value&0x40d70004u)==0,offset,"write",value);
            if(offset==0x2c0)
            {
                Require((value&2u)==0,offset,"write",value);
                Require((base.ReadDoubleWord(0x12c)&31)==0 || ((value^i2cConfig)&~0x40u)==0,offset,"write",value);
                // Timing/unused fields are explicit configuration storage; only address width drives this untimed engine.
                base.WriteDoubleWord(offset,value&1u); i2cConfig=value; LastI2CConfiguration=value; I2CConfigurationWrites++; Writes++; return;
            }
            if(offset==0x2c4)
            {
                Require(value<=((i2cConfig&1)!=0 ? 0x3ffu:0x7fu),offset,"write",value);
                Require((base.ReadDoubleWord(0x12c)&31)==0 || value==base.ReadDoubleWord(0x2c4),offset,"write",value);
            }
            if(offset==0x120)
            {
                var command=value&15;
                Require((clock&1)!=0 && (i2cConfig&4)==0 && (fifo&2)!=0 && (base.ReadDoubleWord(0x11c)&0x11)==0x10 && (command==1 || command==2),offset,"write",value);
                var address=(int)base.ReadDoubleWord(0x2c4);
                Require(address<=((i2cConfig&1)!=0 ? 0x3ff:0x7f),offset,"write",value);
                var peers=(IPeripheralContainer<II2CPeripheral,TypedNumberRegistrationPoint<int>>)this;
                Require(peers.Children.Any(p=>p.RegistrationPoint.Address==address),offset,"write",value);
                Require(((value>>4)&7)<=5 && (command!=2 || ((value>>8)&0xfff)!=0),offset,"write",value);
                Require((base.ReadDoubleWord(0x12c)&31)==0,offset,"write",value);
                Require(command!=1 || ((value>>8)&0xfff)==0 || (base.ReadDoubleWord(0x100)&0xff)!=0,offset,"write",value);
                Commands++;
            }
            if(offset==0x110)fifo=value;
            base.WriteDoubleWord(offset,value); Writes++;
        }
        public bool Quiescent => !CommandQueue.Enabled && (base.ReadDoubleWord(0x248)&6)==4 && (base.ReadDoubleWord(0x12c)&31)==0 && (base.ReadDoubleWord(0x11c)&0x11)==0 && (base.ReadDoubleWord(0x100)&0xff00ff)==0 && !IRQ.IsSet;
        public byte ReadByte(long o) { Block(o,1,"read"); return 0; } public void WriteByte(long o,byte v) { Block(o,1,"write",v); }
        public ushort ReadWord(long o) { Block(o,2,"read"); return 0; } public void WriteWord(long o,ushort v) { Block(o,2,"write",v); }
        public ulong ReadQuadWord(long o) { Block(o,8,"read"); return 0; } public void WriteQuadWord(long o,ulong v) { Block(o,8,"write",v); }
        public uint I2CConfiguration => i2cConfig;
        public int I2CConfigurationWrites {get;private set;}
        public uint LastI2CConfiguration {get;private set;}
        public uint ClockConfiguration => clock;
        public uint FifoControl => fifo;
        public uint SubmoduleControl => base.ReadDoubleWord(0x11c)&0xffu;
        public int Module {get;}
        public ulong BaseAddress => 0x40050000u+(uint)Module*0x1000u;
        public BlackwallPeripheralPower Power {get;}
        public int Reads {get;private set;} public int Writes {get;private set;} public int Commands {get;private set;} public int PowerDowns {get;private set;}
        public int AccessCount {get;private set;} public ulong LastAddress {get;private set;} public int LastWidth {get;private set;} public ulong LastValue {get;private set;} public string LastOperation {get;private set;}
        private uint clock,fifo,i2cConfig;
    }
}

//
// Copyright (c) 2010-2023 Antmicro
//
// This file is licensed under the MIT License.
// Full license text is available in 'licenses/MIT.txt'.
//
namespace Antmicro.Renode.Peripherals.Timers
{
using System;

using Antmicro.Renode.Core;
using Antmicro.Renode.Core.Structure.Registers;
using Antmicro.Renode.Exceptions;
using Antmicro.Renode.Logging;
using Antmicro.Renode.Peripherals.Bus;
using Antmicro.Renode.Time;
using Antmicro.Renode.Utilities;

    [AllowedTranslations(AllowedTranslation.ByteToDoubleWord | AllowedTranslation.WordToDoubleWord)]
    public class BlackwallRtcEngine : BasicDoubleWordPeripheral, IKnownSize
    {
        public BlackwallRtcEngine(IMachine machine) : base(machine)
        {
            IRQ = new GPIO();
            // Blackwall supplies a fixed virtual epoch; ignore machine wall-clock mode events.

            var baseDateTime = Misc.UnixEpoch;
            internalTimer = new RTCTimer(machine, this, baseDateTime, alarmAction: () => InterruptStatus = true);

            DefineRegisters();
            Reset();
        }

        public override uint ReadDoubleWord(long offset)
        {
            if(offset == (long)Registers.CountersLower || offset == (long)Registers.CountersUpper)
            {
                // Cannot be done in read callback because field values are established first.
                UpdateCounterFields();
            }

            return base.ReadDoubleWord(offset);
        }

        public override void Reset()
        {
            interruptStatus = false;
            lastUpdateTimerValue = ulong.MaxValue;
            writeBusy = false;
            valueReadWithCountersLower = 0;

            InitializeBCDValueFields();
            IRQ.Unset();
            internalTimer.Reset();

            base.Reset();

            SetDateTimeFromMachine();
        }

        public override void WriteDoubleWord(long offset, uint value)
        {
            if(!counterWritesEnabled.Value &&
                (offset == (long)Registers.CountersLower || offset == (long)Registers.CountersUpper))
            {
                this.Log(LogLevel.Warning, "The {0} register ({1}) cannot be written to; WRTC isn't set!", (Registers)offset, offset);
                return;
            }

            base.WriteDoubleWord(offset, value);
        }

        public string PrintNextAlarmDateTime()
        {
            return internalTimer.IsAlarmSet() ? internalTimer.GetNextAlarmDateTime().ToString("o") : "Alarm not set.";
        }

        public string PrintPreciseCurrentDateTime()
        {
            return CurrentDateTime.ToString("o");
        }

        public void SetDateTime(int? year = null, int? month = null, int? day = null, int? hours = null, int? minutes = null, int? seconds = null, int? secondHundredths = null)
        {
            UpdateCounterFields();

            if(year == null)
            {
                year = CalculateYear(centuryBit.Value, yearsOfCentury);
            }
            else
            {
                // The 200 years range simply makes it possible to tell a specific year from the century bit and a two-digit year.
                if(year < 1970 || year > 2169)
                {
                    throw new RecoverableException("Year has to be in range: 1970 .. 2169.");
                }
            }

            try
            {
                SetDateTimeInternal(new DateTime(
                    year.Value,
                    month ?? this.month,
                    day ?? this.day,
                    hours ?? this.hours,
                    minutes ?? this.minutes,
                    seconds ?? this.seconds,
                    (secondHundredths ?? this.secondHundredths) * 10));
            }
            catch(ArgumentOutOfRangeException)
            {
                throw new RecoverableException("Provided date or time is invalid.");
            }
        }

        public void SetDateTimeFromMachine()
        {
            // Normally the warning is logged if the millisecond value isn't a multiple of 10 since that's an RTC
            // precision. It doesn't make sense to log such a warning for the value taken from the machine.
            SetDateTimeInternal(machine.RealTimeClockDateTime, hushPrecisionWarning: true);
        }

        public DateTime CurrentDateTime => internalTimer.GetCurrentDateTime();

        public GPIO IRQ { get; }

        public long Size => 0x210;

        private static int CalculateYear(bool centuryBit, int yearsOfCentury)
        {
            // The century bit set indicates "1900s/2100s" according to the documentation.
            // To make it specific, the range supported has to be 200 years. The arbitrarily chosen range is 1970-2169
            // because of the default Machine's RTC Mode, 'Epoch', which starts in 1970. Hence the century bit set
            // translates to 1900 only if a two-digit year number ('yearsOfCentury') is >= 70 and to 2100 otherwise.
            if(centuryBit)
            {
                return (yearsOfCentury < 70 ? 2100 : 1900) + yearsOfCentury;
            }
            else
            {
                return 2000 + yearsOfCentury;
            }
        }

        private void DefineRegisters()
        {
            Registers.AlarmsLower.Define(this)
                .WithValueField(0, 8, name: "ALM100", writeCallback: (_, newValue) => alarmSecondHundredths.BCDSet((byte)newValue), valueProviderCallback: _ => alarmSecondHundredths.BCDGet())
                .WithValueField(8, 7, name: "ALMSEC", writeCallback: (_, newValue) => alarmSeconds.BCDSet((byte)newValue), valueProviderCallback: _ => alarmSeconds.BCDGet())
                .WithReservedBits(15, 1)
                .WithValueField(16, 7, name: "ALMMIN", writeCallback: (_, newValue) => alarmMinutes.BCDSet((byte)newValue), valueProviderCallback: _ => alarmMinutes.BCDGet())
                .WithReservedBits(23, 1)
                .WithValueField(24, 6, name: "ALMHR", writeCallback: (_, newValue) => alarmHours.BCDSet((byte)newValue), valueProviderCallback: _ => alarmHours.BCDGet())
                .WithReservedBits(30, 2)
                .WithChangeCallback((_, __) => UpdateAlarm())
                ;

            Registers.AlarmsUpper.Define(this)
                .WithValueField(0, 6, name: "ALMDATE", writeCallback: (_, newValue) => alarmDay.BCDSet((byte)newValue), valueProviderCallback: _ => alarmDay.BCDGet())
                .WithReservedBits(6, 2)
                .WithValueField(8, 5, name: "ALMMO", writeCallback: (_, newValue) => alarmMonth.BCDSet((byte)newValue), valueProviderCallback: _ => alarmMonth.BCDGet())
                .WithReservedBits(13, 3)
                .WithValueField(16, 3, name: "ALMWKDY", writeCallback: (_, newValue) => alarmWeekday.BCDSet((byte)newValue), valueProviderCallback: _ => alarmWeekday.BCDGet())
                .WithReservedBits(19, 13)
                .WithChangeCallback((_, __) => UpdateAlarm())
                ;

            Registers.Control.Define(this)
                .WithFlag(0, out counterWritesEnabled, name: "WRTC")
                .WithEnumField(1, 3, out alarmRepeatInterval, name: "RPT", changeCallback: (_, __) => UpdateAlarm())
                .WithFlag(4, name: "RSTOP", writeCallback: (_, newValue) => { internalTimer.Enabled = !newValue; }, valueProviderCallback: _ => !internalTimer.Enabled)
                .WithReservedBits(5, 27)
                ;

            Registers.CountersLower.Define(this)
                .WithValueField(0, 8, name: "CTR100", writeCallback: (_, newValue) => secondHundredths.BCDSet((byte)newValue), valueProviderCallback: _ => secondHundredths.BCDGet())
                .WithValueField(8, 7, name: "CTRSEC", writeCallback: (_, newValue) => seconds.BCDSet((byte)newValue), valueProviderCallback: _ => seconds.BCDGet())
                .WithReservedBits(15, 1)
                .WithValueField(16, 7, name: "CTRMIN", writeCallback: (_, newValue) => minutes.BCDSet((byte)newValue), valueProviderCallback: _ => minutes.BCDGet())
                .WithReservedBits(23, 1)
                .WithValueField(24, 6, name: "CTRHR", writeCallback: (_, newValue) => hours.BCDSet((byte)newValue), valueProviderCallback: _ => hours.BCDGet())
                .WithReservedBits(30, 2)
                .WithReadCallback((_, __) => { valueReadWithCountersLower = internalTimer.Value; readError.Value = false; })
                .WithWriteCallback((_, __) => writeBusy = true)
                ;

            Registers.CountersUpper.Define(this)
                .WithValueField(0, 6, name: "CTRDATE", writeCallback: (_, newValue) => day.BCDSet((byte)newValue), valueProviderCallback: _ => day.BCDGet())
                .WithReservedBits(6, 2)
                .WithValueField(8, 5, name: "CTRMO", writeCallback: (_, newValue) => month.BCDSet((byte)newValue), valueProviderCallback: _ => month.BCDGet())
                .WithReservedBits(13, 3)
                .WithValueField(16, 8, name: "CTRYR", writeCallback: (_, newValue) => yearsOfCentury.BCDSet((byte)newValue), valueProviderCallback: _ => yearsOfCentury.BCDGet())
                .WithValueField(24, 3, name: "CTRWKDY", writeCallback: (_, newValue) => weekday.BCDSet((byte)newValue), valueProviderCallback: _ => weekday.BCDGet())
                .WithReservedBits(27, 1)
                // Documentation on Century Bit set: "Century is 1900s/2100s". In this model the century bit is set for years 1970-1999 and 2100-2169.
                .WithFlag(28, out centuryBit, name: "CB")
                .WithFlag(29, out centuryChangeEnabled, name: "CEB")
                .WithReservedBits(30, 1)
                .WithFlag(31, out readError, name: "CTERR")
                .WithWriteCallback((_, __) =>
                {
                    readError.Value = valueReadWithCountersLower == internalTimer.Value;
                    if(!writeBusy)
                    {
                        this.Log(LogLevel.Warning, "The Counters Upper register written without prior write to the Counters Lower register!", Registers.CountersLower);
                    }
                    writeBusy = false;

                    var year = CalculateYear(centuryBit.Value, yearsOfCentury);
                    var newDateTime = new DateTime(year, month, day, hours, minutes, seconds, secondHundredths * 10);

                    // Check if weekday matches (Sunday is 0 for both).
                    if(weekday != (int)newDateTime.DayOfWeek)
                    {
                        this.Log(LogLevel.Warning, "Weekday given doesn't match the given date! New date's day of week: {0} ({1})", newDateTime.DayOfWeek, (int)newDateTime.DayOfWeek);
                    }

                    SetDateTimeInternal(newDateTime);
                })
                ;

            Registers.InterruptClear.Define(this)
                .WithFlag(0, FieldMode.Write, name: "ALM", writeCallback: (_, newValue) => { if(newValue) InterruptStatus = false; })
                .WithReservedBits(1, 31)
                ;

            Registers.InterruptEnable.Define(this)
                .WithFlag(0, out interruptEnable, name: "ALM", changeCallback: (_, __) => UpdateInterrupt())
                .WithReservedBits(1, 31)
                ;

            Registers.InterruptSet.Define(this)
                .WithFlag(0, FieldMode.Write, name: "ALM", writeCallback: (_, newValue) => { if(newValue) InterruptStatus = true; })
                .WithReservedBits(1, 31)
                ;

            Registers.InterruptStatus.Define(this)
                .WithFlag(0, FieldMode.Read, name: "ALM", valueProviderCallback: _ => InterruptStatus)
                .WithReservedBits(1, 31)
                ;

            Registers.Status.Define(this)
                .WithFlag(0, FieldMode.Read, name: "WRITEBUSY", valueProviderCallback: _ => writeBusy)
                .WithReservedBits(1, 31)
                ;
        }

        private void InitializeBCDValueFields()
        {
            alarmDay = new BCDValueField(this, "days", 0x31, zeroAllowed: false);
            alarmHours = new BCDValueField(this, "hours", 0x23);
            alarmMinutes = new BCDValueField(this, "minutes", 0x59);
            alarmMonth = new BCDValueField(this, "months", 0x12, zeroAllowed: false);
            alarmSeconds = new BCDValueField(this, "seconds", 0x59);
            alarmSecondHundredths = new BCDValueField(this, "hundredths of a second");
            alarmWeekday = new BCDValueField(this, "weekdays", 0x6);
            day = new BCDValueField(this, "days", 0x31, zeroAllowed: false);
            hours = new BCDValueField(this, "hours", 0x23);
            minutes = new BCDValueField(this, "minutes", 0x59);
            month = new BCDValueField(this, "months", 0x12, zeroAllowed: false);
            secondHundredths = new BCDValueField(this, "hundredths of a second");
            seconds = new BCDValueField(this, "seconds", 0x59);
            weekday = new BCDValueField(this, "weekdays", 0x6);
            yearsOfCentury = new BCDValueField(this, "years of a century");
        }

        private void SetDateTimeInternal(DateTime dateTime, bool hushPrecisionWarning = false)
        {
            internalTimer.SetDateTime(dateTime, hushPrecisionWarning);

            // All the other registers will be updated before reading any of the Counters registers
            // but the century bit might not get updated if the centuryChangeEnabled is false.
            UpdateCenturyBit(dateTime.Year);

            UpdateAlarm();
        }

        private void UpdateAlarm()
        {
            internalTimer.UpdateAlarm(alarmRepeatInterval.Value, alarmMonth, alarmWeekday, alarmDay, alarmHours, alarmMinutes, alarmSeconds, alarmSecondHundredths * 10);
        }

        private void UpdateCenturyBit(int year)
        {
            centuryBit.Value = year < 2000 || year >= 2100;
        }

        private void UpdateCounterFields()
        {
            if(lastUpdateTimerValue == internalTimer.Value)
            {
                return;
            }

            var dateTime = internalTimer.GetCurrentDateTime();

            secondHundredths.SetFromInteger((int)Math.Round(dateTime.Millisecond / 10.0, 0));
            seconds.SetFromInteger(dateTime.Second);
            minutes.SetFromInteger(dateTime.Minute);
            hours.SetFromInteger(dateTime.Hour);
            day.SetFromInteger(dateTime.Day);
            month.SetFromInteger(dateTime.Month);
            yearsOfCentury.SetFromInteger(dateTime.Year % 100);
            weekday.SetFromInteger((int)dateTime.DayOfWeek);
            if(centuryChangeEnabled.Value)
            {
                UpdateCenturyBit(dateTime.Year);
            }

            lastUpdateTimerValue = internalTimer.Value;
        }

        private void UpdateInterrupt()
        {
            var newIrqState = interruptEnable.Value && interruptStatus;
            if(newIrqState != IRQ.IsSet)
            {
                this.Log(LogLevel.Debug, "IRQ {0}", newIrqState ? "set" : "reset");
                IRQ.Set(newIrqState);
            }
        }

        private bool InterruptStatus
        {
            get => interruptStatus;
            set
            {
                interruptStatus = value;
                UpdateInterrupt();
            }
        }

        private bool interruptStatus;
        private IFlagRegisterField counterWritesEnabled;
        private IFlagRegisterField centuryChangeEnabled;
        private IFlagRegisterField centuryBit;

        private IEnumRegisterField<AlarmRepeatIntervals> alarmRepeatInterval;
        private BCDValueField yearsOfCentury;
        private BCDValueField weekday;
        private BCDValueField seconds;
        private BCDValueField secondHundredths;  // 0.01s
        private BCDValueField month;
        private BCDValueField minutes;
        private IFlagRegisterField interruptEnable;
        private BCDValueField hours;
        private BCDValueField alarmWeekday;
        private BCDValueField alarmSecondHundredths;
        private BCDValueField alarmSeconds;
        private BCDValueField alarmMonth;
        private BCDValueField alarmMinutes;
        private BCDValueField alarmHours;

        private BCDValueField alarmDay;
        private ulong valueReadWithCountersLower;
        private bool writeBusy;
        private ulong lastUpdateTimerValue;
        private BCDValueField day;
        private IFlagRegisterField readError;

        private readonly RTCTimer internalTimer;

        private class BCDValueField
        {
            public static implicit operator int(BCDValueField field)
            {
                return field.GetInteger();
            }

            public BCDValueField(IPeripheral owner, string fieldTypeName, byte maxValueBCD = 0x99, bool zeroAllowed = true)
            {
                this.fieldTypeName = fieldTypeName;
                this.maxValueBCD = maxValueBCD;
                this.owner = owner;
                this.zeroAllowed = zeroAllowed;
            }

            public byte BCDGet()
            {
                return value;
            }

            public void BCDSet(byte bcdValue)
            {
                if(bcdValue > maxValueBCD || (!zeroAllowed && bcdValue == 0x0))
                {
                    owner.Log(LogLevel.Warning, "Invalid value for {0}: {1:X}", fieldTypeName, bcdValue);
                    return;
                }

                value = bcdValue;
            }

            public int GetInteger()
            {
                return BCDHelper.DecodeFromBCD(value);
            }

            public void SetFromInteger(int value)
            {
                BCDSet(BCDHelper.EncodeToBCD((byte)value));
            }

            public override string ToString()
            {
                // BCD value printed in hex is always equal to its decimal value.
                return $"{value:X}";
            }

            private byte value;

            private readonly string fieldTypeName;
            private readonly byte maxValueBCD;
            private readonly IPeripheral owner;
            private readonly bool zeroAllowed;
        }

        private class RTCTimer : LimitTimer
        {
            public RTCTimer(IMachine machine, IBusPeripheral owner, DateTime baseDateTime, Action alarmAction) : base(machine.ClockSource, Frequency, owner, "RTC",
                limit: ulong.MaxValue, direction: Direction.Ascending, enabled: true, workMode: WorkMode.Periodic, eventEnabled: true)
            {
                this.alarmAction = alarmAction;
                baseDateTimeTicks = baseDateTime.Ticks;
                this.owner = owner;
                systemBus = machine.GetSystemBus(owner);

                // It can be reached only after setting up the alarm.
                LimitReached += AlarmHandler;
            }

            public DateTime GetCurrentDateTime()
            {
                return ValueToDateTime(Value);
            }

            public DateTime GetNextAlarmDateTime()
            {
                return ValueToDateTime(nextAlarmValue);
            }

            public bool IsAlarmSet()
            {
                return Limit != ulong.MaxValue;
            }

            public override void Reset()
            {
                ResetAlarm();
                base.Reset();
            }

            public void SetDateTime(DateTime newDateTime, bool hushPrecisionWarning = false)
            {
                ResetAlarm();
                Value = ValueFromDateTime(newDateTime, hushPrecisionWarning);

                // The format is the same as 'o' but with only first two millisecond digits.
                // Further digits, if nonzero, were ignored setting RTC's value so let's not print them.
                owner.Log(LogLevel.Info, "New date time set: {0:yyyy-MM-ddTHH:mm:ss.ffK}", newDateTime);
            }

            public void UpdateAlarm(AlarmRepeatIntervals interval, int month, int weekday, int day, int hour, int minute, int second, int millisecond)
            {
                if(interval == AlarmRepeatIntervals.Month || interval == AlarmRepeatIntervals.Year)
                {
                    if(day == 0)
                    {
                        owner.Log(LogLevel.Warning, "Day cannot be zero for the {0} alarm repeat interval! Using 1st as an alarm day.", interval);
                        day = 1;
                    }
                }

                if(interval == AlarmRepeatIntervals.Year)
                {
                    if(month == 0)
                    {
                        owner.Log(LogLevel.Warning, "Month cannot be zero for the {0} alarm repeat interval! Using January as an alarm month.", interval);
                        month = 1;
                    }
                }

                var currentDateTime = GetCurrentDateTime();
                DateTime firstAlarm, intervalDateTime;
                switch(interval)
                {
                case AlarmRepeatIntervals.Second:
                    firstAlarm = new DateTime(currentDateTime.Year, currentDateTime.Month, currentDateTime.Day,
                        currentDateTime.Hour, currentDateTime.Minute, currentDateTime.Second, millisecond);
                    intervalDateTime = new DateTime().AddSeconds(1);
                    break;
                case AlarmRepeatIntervals.Minute:
                    firstAlarm = new DateTime(currentDateTime.Year, currentDateTime.Month, currentDateTime.Day,
                        currentDateTime.Hour, currentDateTime.Minute, second, millisecond);
                    intervalDateTime = new DateTime().AddMinutes(1);
                    break;
                case AlarmRepeatIntervals.Hour:
                    firstAlarm = new DateTime(currentDateTime.Year, currentDateTime.Month, currentDateTime.Day,
                        currentDateTime.Hour, minute, second, millisecond);
                    intervalDateTime = new DateTime().AddHours(1);
                    break;
                case AlarmRepeatIntervals.Day:
                    firstAlarm = new DateTime(currentDateTime.Year, currentDateTime.Month, currentDateTime.Day, hour,
                        minute, second, millisecond);
                    intervalDateTime = new DateTime().AddDays(1);
                    break;
                case AlarmRepeatIntervals.Week:
                    firstAlarm = new DateTime(currentDateTime.Year, currentDateTime.Month, currentDateTime.Day, hour,
                        minute, second, millisecond);
                    // This can take us "back in time" but we're always adjusting such a 'firstAlarm' nevertheless.
                    var daysToTheNearestAlarmWeekday = weekday - (int)firstAlarm.DayOfWeek;
                    firstAlarm = firstAlarm.AddDays(daysToTheNearestAlarmWeekday);
                    intervalDateTime = new DateTime().AddDays(7);
                    break;
                case AlarmRepeatIntervals.Month:
                    firstAlarm = new DateTime(currentDateTime.Year, currentDateTime.Month, day, hour, minute, second,
                        millisecond);
                    intervalDateTime = new DateTime().AddMonths(1);
                    break;
                case AlarmRepeatIntervals.Year:
                    firstAlarm = new DateTime(currentDateTime.Year, month, day, hour, minute, second, millisecond);
                    intervalDateTime = new DateTime().AddYears(1);
                    break;
                case AlarmRepeatIntervals.Disabled:
                    ResetAlarm();
                    return;
                default:
                    throw new ArgumentException("Something's very wrong; this should never happen.");
                }

                // Before this adjustment 'firstAlarm' can be in the past.
                if(firstAlarm < currentDateTime)
                {
                    firstAlarm = firstAlarm.AddTicks(intervalDateTime.Ticks);
                }

                alarmIntervalTicks = (ulong)intervalDateTime.Ticks / TimerTickToDateTimeTicks;
                nextAlarmValue = ValueFromDateTime(firstAlarm);
                Limit = nextAlarmValue;
                owner.Log(LogLevel.Debug, "First alarm set to: {0:o}, alarm repeat interval: {1}", firstAlarm, interval);
            }

            public new ulong Value
            {
                get
                {
                    if(systemBus.TryGetCurrentCPU(out var cpu))
                    {
                        // being here means we are on the CPU thread
                        cpu.SyncTime();
                    }
                    else
                    {
                        owner.Log(LogLevel.Noisy, "Couldn't synchronize time: returned value might lack precision");
                    }
                    return base.Value;
                }

                set => base.Value = value;
            }

            private static readonly ulong TimerTickToDateTimeTicks = (ulong)new DateTime().AddSeconds(1.0 / Frequency).Ticks;

            private void AlarmHandler()
            {
                alarmAction();

                // Value is automatically reset when the limit is reached.
                Value = nextAlarmValue;

                nextAlarmValue += alarmIntervalTicks;
                Limit = nextAlarmValue;

                owner.Log(LogLevel.Debug, "Alarm occurred at: {0:o}; next alarm: {1:o}", GetCurrentDateTime(), GetNextAlarmDateTime());
            }

            private void ResetAlarm()
            {
                Limit = ulong.MaxValue;
                alarmIntervalTicks = 0;
                nextAlarmValue = 0;
            }

            private ulong ValueFromDateTime(DateTime dateTime, bool hushPrecisionWarning = false)
            {
                var newDateTimeTicks = (ulong)(dateTime.Ticks - baseDateTimeTicks);
                if(!hushPrecisionWarning && (newDateTimeTicks % TimerTickToDateTimeTicks != 0))
                {
                    owner.Log(LogLevel.Warning, "Requested time for RTC is more precise than it supports (0.01s): {0:o}", dateTime);
                }
                return newDateTimeTicks / TimerTickToDateTimeTicks;
            }

            private DateTime ValueToDateTime(ulong value)
            {
                var dateTimeTicksPassed = value * TimerTickToDateTimeTicks;
                return new DateTime(baseDateTimeTicks + (long)dateTimeTicksPassed);
            }

            private ulong alarmIntervalTicks;
            private ulong nextAlarmValue;

            private readonly Action alarmAction;
            private readonly long baseDateTimeTicks;
            private readonly IPeripheral owner;
            private readonly IBusController systemBus;

            private new const long Frequency = 100;
        }

        private enum AlarmRepeatIntervals
        {
            Disabled,
            Year,
            Month,
            Week,
            Day,
            Hour,
            Minute,
            // Docs: "Interrupt every second/10th/100th".
            Second,
        }

        private enum Registers : long
        {
            Control = 0x0,
            Status = 0x4,
            CountersLower = 0x20,
            CountersUpper = 0x24,
            AlarmsLower = 0x30,
            AlarmsUpper = 0x34,
            InterruptEnable = 0x200,
            InterruptStatus = 0x204,
            InterruptClear = 0x208,
            InterruptSet = 0x20C,
        }
    }
}
namespace Antmicro.Renode.Peripherals.Miscellaneous
{
    using System;
    using Antmicro.Renode.Core;
    using Antmicro.Renode.Peripherals;
    using Antmicro.Renode.Peripherals.Timers;
    using Antmicro.Renode.Time;

    public sealed class BlackwallRtcAdapter : BlackwallStrictMMIO, IBlackwallRtc
    {
        public BlackwallRtcAdapter(IMachine machine,bool halLowUpperWrites=false) : base(0x400,0x40004800)
        {
            this.machine=machine; CounterWritesProfile=halLowUpperWrites;
            engine=new BlackwallRtcEngine(machine); Reset();
        }
        public bool Owns(ulong address) => address>=0x40004800 && address<0x40004c00;
        public override void Reset()
        {
            base.Reset(); engine.Reset(); engine.SetDateTime(2000,1,1,0,0,0,0);
            Reads=Writes=Commits=LateReads=0; pendingLow=false; readPair=false;
            pendingWord=upperSnapshot=alarmUpper=0; LastError="none";
        }
        public override uint ReadDoubleWord(long offset)
        {
            if(!Known(offset)) return BlockRead(offset,"unknown-register");
            if(offset==0x208 || offset==0x20c) return BlockRead(offset,"interrupt-action-read-unmodeled");
            if(!InCentury()) return BlockRead(offset,"century-range-unmodeled");
            if(offset==0x20)
            {
                if(pendingLow) return BlockRead(offset,"counter-write-pending");
                var low=engine.ReadDoubleWord(0x20);
                upperSnapshot=(engine.ReadDoubleWord(0x24)&0x7fffffffu)^0x10000000u;
                pairStarted=Now; readPair=true; Reads++; return low;
            }
            if(offset==0x24)
            {
                if(pendingLow || !readPair) return BlockRead(offset,"counter-pair-required");
                var late=Now-pairStarted>=10*TimeInterval.TicksPerMillisecond;
                var value=upperSnapshot|(late ? 0x80000000u : 0);
                readPair=false; if(late) LateReads++; Reads++; return value;
            }
            Reads++;
            if(offset==4) return pendingLow ? 1u : 0u;
            if(offset==0x34) return alarmUpper;
            return engine.ReadDoubleWord(offset);
        }
        public override void WriteDoubleWord(long offset,uint value)
        {
            if(!Known(offset)) { BlockWrite(offset,value,"unknown-register"); return; }
            if(!InCentury()) { BlockWrite(offset,value,"century-range-unmodeled"); return; }
            if(offset==4 || offset==0x204) { BlockWrite(offset,value,"read-only-or-unmodeled-write"); return; }
            if(offset==0)
            {
                var rpt=(value>>1)&7;
                if((value&~0x1fu)!=0 || (rpt!=0 && rpt!=7)) { BlockWrite(offset,value,"control-field-unmodeled"); return; }
                if(pendingLow && value!=engine.ReadDoubleWord(0)) { BlockWrite(offset,value,"unfinished-counter-write"); return; }
                engine.WriteDoubleWord(offset,value); Writes++; return;
            }
            if(offset==0x20)
            {
                if(!CounterWritesProfile || (engine.ReadDoubleWord(0)&1)==0 || pendingLow || !ValidLow(value))
                { BlockWrite(offset,value,"counter-low-precondition"); return; }
                pendingWord=value; pendingLow=true; Writes++; return;
            }
            if(offset==0x24)
            {
                DateTime date;
                if(!CounterWritesProfile || !pendingLow || !TryDate(pendingWord,value,out date))
                { BlockWrite(offset,value,"counter-upper-precondition"); return; }
                engine.SetDateTime(date.Year,date.Month,date.Day,date.Hour,date.Minute,date.Second,date.Millisecond/10);
                pendingLow=false; readPair=false; Commits++; Writes++; return;
            }
            if(offset==0x30)
            {
                if(!ValidLow(value)) { BlockWrite(offset,value,"alarm-value-unmodeled"); return; }
                engine.WriteDoubleWord(offset,value); Writes++; return;
            }
            if(offset==0x34)
            {
                // Zero is a disabled alarm reset value; do not feed invalid zero month/day to DateTime.
                if(value==0 && ((engine.ReadDoubleWord(0)>>1)&7)==0) { alarmUpper=0; Writes++; return; }
                if((value&~0x71f3fu)!=0 || Bcd(value&63)<1 || Bcd(value&63)>31 || Bcd((value>>8)&31)<1 || Bcd((value>>8)&31)>12 || ((value>>16)&7)>6)
                { BlockWrite(offset,value,"alarm-upper-unmodeled"); return; }
                engine.WriteDoubleWord(offset,value); alarmUpper=value; Writes++; return;
            }
            if((value&~1u)!=0) { BlockWrite(offset,value,"interrupt-field-unmodeled"); return; }
            engine.WriteDoubleWord(offset,value); Writes++;
        }
        private uint BlockRead(long offset,string error) { LastError=error; return base.ReadDoubleWord(offset); }
        private void BlockWrite(long offset,uint value,string error) { LastError=error; base.WriteDoubleWord(offset,value); }
        private static bool Known(long o) => o==0 || o==4 || o==0x20 || o==0x24 || o==0x30 || o==0x34 || o==0x200 || o==0x204 || o==0x208 || o==0x20c;
        private static int Bcd(uint value) => (value&15)>9 || ((value>>4)&15)>9 ? -1 : (int)((value>>4)*10+(value&15));
        private static bool ValidLow(uint value) => (value&~0x3f7f7fffu)==0 && Bcd(value&255)>=0 && Bcd(value&255)<=99 && Bcd((value>>8)&127)>=0 && Bcd((value>>8)&127)<=59 && Bcd((value>>16)&127)>=0 && Bcd((value>>16)&127)<=59 && Bcd((value>>24)&63)>=0 && Bcd((value>>24)&63)<=23;
        private static bool TryDate(uint low,uint upper,out DateTime date)
        {
            date=default(DateTime);
            if((upper&~0x17ff1f3fu)!=0 || (upper&0x10000000u)==0 || !ValidLow(low)) return false;
            var yy=Bcd((upper>>16)&255); var month=Bcd((upper>>8)&31); var day=Bcd(upper&63); var weekday=(upper>>24)&7;
            if(yy<0 || month<1 || month>12 || day<1 || day>DateTime.DaysInMonth(2000+yy,month) || weekday>6) return false;
            date=new DateTime(2000+yy,month,day,Bcd((low>>24)&63),Bcd((low>>16)&127),Bcd((low>>8)&127),Bcd(low&255)*10);
            return weekday==(uint)date.DayOfWeek;
        }
        private bool InCentury() => engine.CurrentDateTime.Year>=2000 && engine.CurrentDateTime.Year<=2099;
        private ulong Now => machine.ElapsedVirtualTime.TimeElapsed.Ticks;
        public GPIO IRQ => engine.IRQ;
        public bool CounterWritesProfile { get; }
        public uint Control => engine.ReadDoubleWord(0);
        public bool WritePending => pendingLow;
        public bool PairPending => readPair;
        public ulong VirtualTicks => Now;
        public string VirtualDate => engine.CurrentDateTime.ToString("yyyy-MM-ddTHH:mm:ss.ff");
        public string LastError { get; private set; }
        public int Reads { get; private set; }
        public int Writes { get; private set; }
        public int Commits { get; private set; }
        public int LateReads { get; private set; }
        private readonly IMachine machine;
        private readonly BlackwallRtcEngine engine;
        private bool pendingLow,readPair;
        private uint pendingWord,upperSnapshot,alarmUpper;
        private ulong pairStarted;
    }
}

namespace Antmicro.Renode.Peripherals.Miscellaneous
{
    using Antmicro.Renode.Peripherals.CPU;
    using Antmicro.Renode.Core;
    using System;
    using System.Collections.Generic;
    // Observation only. Does not replace the existing block/memory hooks or mutate guest state.
    public sealed class BlackwallExecutionObserver
    {
        public BlackwallExecutionObserver(CortexM cpu, int eventCapacity=128)
        {
            if(eventCapacity<1 || eventCapacity>4096) throw new System.ArgumentException("Invalid observation event capacity");
            this.cpu=cpu; Capacity=eventCapacity;
        }
        public void AddPoint(string label, uint address)
        {
            if(string.IsNullOrEmpty(label) || (address&1)!=0 || points.Count>=128 || points.ContainsKey(address))
                throw new System.ArgumentException("Observation requires unique aligned instruction points");
            foreach(var p in points.Values) if(p.Label==label) throw new System.ArgumentException("Duplicate observation label");
            var point=new BlackwallObservedPoint(label,address);
            points.Add(address,point);
            cpu.AddHook(address,(c,a) => {
                point.Hits++; Sequence++;
                if(point.FirstSequence==0) point.FirstSequence=Sequence;
                if(events.Count==Capacity) { events.Dequeue(); DroppedEvents++; }
                events.Enqueue(new BlackwallPcEvent(Sequence,label,address,cpu.PC.RawValue,cpu.GetRegister(0).RawValue,cpu.GetRegister(2).RawValue));
                if(point.ReadSnapshot!=null && point.Snapshot==null)
                    point.Snapshot=new BlackwallSramSnapshot(Sequence,point.SnapshotAddress,point.ReadSnapshot());
            });
        }
        public void CaptureSram(IMachine machine,string label,uint address,int words)
        {
            if(words<1 || words>16 || (address&3)!=0 || address<0x20000000 || (ulong)address+4UL*(ulong)words>0x20380000)
                throw new ArgumentException("Snapshot requires bounded G2 SRAM words");
            BlackwallObservedPoint point=null;
            foreach(var p in points.Values) if(p.Label==label) point=p;
            if(point==null || point.Hits!=0 || point.ReadSnapshot!=null) throw new ArgumentException("Snapshot requires an unused observation point");
            point.SnapshotAddress=address;
            point.ReadSnapshot=() => {
                var data=new uint[words];
                for(var i=0;i<words;i++) data[i]=machine.SystemBus.ReadDoubleWord(address+4u*(uint)i);
                return data;
            };
        }
        public IEnumerable<BlackwallObservedPoint> Points => points.Values;
        public IEnumerable<BlackwallPcEvent> Events => events;
        public int Capacity { get; }
        public ulong Sequence { get; private set; }
        public ulong DroppedEvents { get; private set; }
        private readonly CortexM cpu;
        private readonly Dictionary<uint,BlackwallObservedPoint> points=new Dictionary<uint,BlackwallObservedPoint>();
        private readonly Queue<BlackwallPcEvent> events=new Queue<BlackwallPcEvent>();
    }
    public sealed class BlackwallObservedPoint
    {
        public BlackwallObservedPoint(string label,uint address) { Label=label; Address=address; }
        public string Label { get; }
        public uint Address { get; }
        public ulong Hits { get; internal set; }
        public ulong FirstSequence { get; internal set; }
        public BlackwallSramSnapshot Snapshot { get; internal set; }
        internal uint SnapshotAddress;
        internal Func<uint[]> ReadSnapshot;
    }
    public sealed class BlackwallSramSnapshot
    {
        public BlackwallSramSnapshot(ulong sequence,uint address,uint[] words) { Sequence=sequence; Address=address; Words=words; }
        public ulong Sequence { get; }
        public uint Address { get; }
        public uint[] Words { get; }
    }
    public sealed class BlackwallPcEvent
    {
        public BlackwallPcEvent(ulong sequence,string label,uint address,ulong pc,ulong r0,ulong r2)
        { Sequence=sequence; Label=label; Address=address; PC=pc; R0=r0; R2=r2; }
        public ulong Sequence { get; }
        public string Label { get; }
        public uint Address { get; }
        public ulong PC { get; }
        public ulong R0 { get; }
        public ulong R2 { get; }
    }
}

namespace Antmicro.Renode.Peripherals.Miscellaneous
{
using System;
using Antmicro.Renode.Peripherals.I2C;
using Antmicro.Renode.Peripherals.CPU;
    // Explicit synthetic pointer transaction, not a PMIC model or a data responder.
    public sealed class BlackwallI2cPointerProbe : II2CPeripheral
    {
        public BlackwallI2cPointerProbe() { Reset(); }
        public void Reset()
        {
            Pointer=-1; Writes=Finishes=ReadAttempts=AccessCount=0;
            LastAddress=LastValue=0; LastWidth=0; LastOperation="none"; pending=false;
        }
        private void Block(string operation,int length,ulong value=0)
        {
            AccessCount++; LastAddress=Pointer<0 ? 0ul : (ulong)Pointer;
            LastWidth=length; LastOperation=operation; LastValue=value;
            throw new CpuAbortException("Blackwall pointer probe unsupported "+operation);
        }
        public void Write(byte[] data)
        {
            if(pending || data==null || data.Length!=2 || data[0]!=5 || data[1]!=9)
            {
                Block("peer-write-unsupported",data==null ? 0 : data.Length);
                return;
            }
            Pointer=0x0509; Writes++; pending=true;
        }
        public byte[] Read(int count=1)
        {
            ReadAttempts++;
            Block("peer-read-unknown",count);
            return null;
        }
        public void FinishTransmission()
        {
            if(!pending) { Block("peer-finish-without-pointer",0);return; }
            pending=false; Finishes++;
        }
        public int Pointer {get;private set;}
        public int Writes {get;private set;}
        public int Finishes {get;private set;}
        public int ReadAttempts {get;private set;}
        public int AccessCount {get;private set;}
        public ulong LastAddress {get;private set;}
        public int LastWidth {get;private set;}
        public ulong LastValue {get;private set;}
        public string LastOperation {get;private set;}
        private bool pending;
    }
}

namespace Antmicro.Renode.Peripherals.Miscellaneous
{
using System;
using System.Collections.Generic;
using Antmicro.Renode.Peripherals.I2C;
using Antmicro.Renode.Peripherals.CPU;
    public interface IBlackwallPmicAdcBackend
    {
        bool CanWriteConfiguration(int address,byte value);
        bool SupportsResultStream {get;}
        bool OwnsTask(int address);
        bool TaskAt(int address,byte trigger,byte config,byte ibatEnable);
        bool Task(byte trigger,byte config,byte ibatEnable);
        byte[] Read(int address,int count);
    }
    // Declared startup state with optional digital register banks, not an analog PMIC model.
    public sealed class BlackwallPmicRestoreProbe : II2CPeripheral
    {
        public BlackwallPmicRestoreProbe(string profile,string interruptState=null,string gpioState=null,string chargerState=null,string vbusState=null,string adcState=null,string scratchState=null,int scratch0InitialMock=-1,string chargerStatusProfile=null,string buckState=null,string ldswState=null)
        {
            if(profile!="source-reset-readonly") throw new ArgumentException("Explicit PMIC restore profile required");
            if(interruptState!=null && interruptState!="explicit-idle") throw new ArgumentException("Explicit interrupt state required");
            if(gpioState!=null && gpioState!="guest-storage") throw new ArgumentException("Explicit GPIO storage required");
            if(chargerState!=null && chargerState!="guest-storage") throw new ArgumentException("Explicit charger storage required");
            if(vbusState!=null && vbusState!="guest-storage") throw new ArgumentException("Explicit VBUS storage required");
            if(adcState!=null && adcState!="guest-storage" && adcState!="source-reset-storage") throw new ArgumentException("Explicit PMIC ADC storage required");
            if(scratchState!=null && scratchState!="guest-storage") throw new ArgumentException("Explicit scratch storage required");
            if((scratch0InitialMock!=-1 && scratch0InitialMock!=0) || (scratchState==null && scratch0InitialMock!=-1)) throw new ArgumentException("Explicit zero scratch0 fixture or unknown required");
            if(chargerStatusProfile!=null && chargerStatusProfile!="source-reset-snapshot" && chargerStatusProfile!="battery-detected-idle-snapshot")throw new ArgumentException("Explicit charger status snapshot required");
            ChargerStatusProfile=chargerStatusProfile;
            if(buckState!=null && buckState!="guest-storage" && buckState!="source-reset-storage")throw new ArgumentException("Explicit BUCK storage required");
            BuckState=buckState;
            if(ldswState!=null && ldswState!="guest-storage" && ldswState!="source-reset-storage")throw new ArgumentException("Explicit LDSW storage required");
            LdswState=ldswState;
            GuestScratchStorage=scratchState!=null;Scratch0InitialMock=scratch0InitialMock;
            AdcSourceReset=adcState=="source-reset-storage";
            GuestAdcStorage=adcState!=null;
            GuestVbusStorage=vbusState!=null;
            GuestChargerStorage=chargerState!=null;
            GuestGpioStorage=gpioState!=null;
            InterruptRegistersEnabled=interruptState!=null;
            Reset();
        }
        public void Reset()
        {
            Pointer=-1; PointerWrites=DataReads=Finishes=AccessCount=ReturnedBytes=RegisterWrites=GpioWrites=ChargerWrites=ChargerTransactions=0;
            Array.Clear(scratchValues,0,2);Array.Clear(scratchMasks,0,2);ScratchWrites=0;if(Scratch0InitialMock==0)scratchMasks[0]=255;
            adcReadWindow=null;adcReadOffset=0;readPayloads.Clear();adcResultAddresses.Clear();adcResultPayloads.Clear();AdcResultReads=AdcResultBytes=0;
            ChargerStatusReads=ChargerStatusBytes=0;chargerStatusReadAddresses.Clear();chargerStatusReadPayloads.Clear();
            buck.Reset(BuckState=="source-reset-storage");
            ldsw.Reset(LdswState=="source-reset-storage");
            adcConfig.Clear();adcConfig[0x509]=0;adcConfig[0x50a]=1;AdcConfigWrites=AdcAutoUpdateWrites=AdcAutoUpdateRequests=0;AdcAutoUpdateLastRequest=0;
            if(AdcSourceReset) {adcConfig[0x50b]=3;adcConfig[0x50d]=0;adcConfig[0x524]=0;}
            VbusCurrentKnown=VbusSuspendKnown=false;VbusCurrent=VbusSuspend=0;VbusWrites=VbusApplyRequests=0;
            LastAddress=LastValue=0; LastWidth=0; LastOperation="none";pending=false;
            readAddresses.Clear();readValues.Clear();writeAddresses.Clear();writeValues.Clear();
            Array.Clear(events,0,events.Length);Array.Clear(enables,0,enables.Length);
            Array.Clear(gpioKnown,0,gpioKnown.Length);Array.Clear(gpioValues,0,gpioValues.Length);charger.Reset();
        }
        private void Block(string operation,int width,ulong value=0)
        {
            AccessCount++;LastAddress=Pointer<0 ? 0ul : (ulong)Pointer;LastWidth=width;
            LastOperation=operation;LastValue=value;
            throw new CpuAbortException("Blackwall PMIC restore unsupported "+operation);
        }
        private int InterruptGroup(int address)
        {
            if(!InterruptRegistersEnabled)return -1;
            for(var i=0;i<groupBases.Length;i++)if(address>=groupBases[i] && address<groupBases[i]+4)return i;
            return -1;
        }
        private int GpioIndex(int address)=>GuestGpioStorage && address>=0x600 && address<0x61e ? address-0x600 : -1;
        private byte[] Value(int address)
        {
            if(LdswState!=null && ldsw.Owns(address))return ldsw.Read(address,1);
            if(BuckState!=null && buck.Owns(address))return buck.Read(address,1);
            if(IsChargerStatus(address))return ReadChargerStatus(address,1);
            if(AdcBackend!=null && address>=0x510 && address<=0x51a)return AdcBackend.Read(address,1);
            if(GuestScratchStorage && (address==0xe01 || address==0xe02))return scratchMasks[address-0xe01]==255 ? new byte[]{scratchValues[address-0xe01]} : null;
            if(GuestAdcStorage && AdcMask(address)>=0)return adcConfig.TryGetValue(address,out var adcValue) ? new byte[]{adcValue} : null;
            if(GuestVbusStorage && address==0x201)return VbusCurrentKnown ? new byte[]{VbusCurrent} : null;
            if(GuestVbusStorage && address==0x203)return VbusSuspendKnown ? new byte[]{VbusSuspend} : null;
            if(GuestChargerStorage && charger.Owns(address))return charger.Read(address,address==0x308 || address==0x30a ? 2 : 1);
            var gpio=GpioIndex(address);
            if(gpio>=0)return gpioKnown[gpio] ? new byte[]{gpioValues[gpio]} : null;
            var group=InterruptGroup(address);
            if(group>=0)
            {
                var op=address-groupBases[group];
                if(op==0)return new byte[]{events[group]};
                if(op==2)return new byte[]{enables[group]};
                return null;
            }
            switch(address)
            {
                case 0x0509:return new byte[]{0};
                case 0x050a:return new byte[]{1};
                case 0x0308:return new byte[]{8,0};
                case 0x030a:return new byte[]{0xcf,1};
                case 0x0b04:return new byte[]{3};
                default:return null;
            }
        }
        public void Write(byte[] data)
        {
            var address=data!=null && data.Length>=2 ? (data[0]<<8)|data[1] : -1;
            var group=InterruptGroup(address);
            var gpio=GpioIndex(address);
            var chargerWrite=GuestChargerStorage && data!=null && data.Length>=3 && data.Length<=4 && charger.Owns(address);
            var buckWrite=BuckState!=null && data!=null && data.Length>=3 && data.Length<=10 && buck.Owns(address);
            var ldswWrite=LdswState!=null && data!=null && data.Length>=3 && data.Length<=7 && ldsw.Owns(address);
            var vbusWrite=GuestVbusStorage && data!=null && data.Length==3 && (address==0x200 || address==0x201 || address==0x203);
            var adcWrite=GuestAdcStorage && data!=null && data.Length==3 && AdcMask(address)>=0;
            var scratchWrite=GuestScratchStorage && data!=null && data.Length==3 && (address==0xe01 || address==0xe02);
            var adcAutoWrite=AdcSourceReset && data!=null && data.Length==3 && address==0x50c;
            var adcMeasureWrite=AdcBackend!=null && data!=null && data.Length==3 && AdcBackend.OwnsTask(address);
            var registerWrite=ldswWrite || buckWrite || adcMeasureWrite || adcAutoWrite || scratchWrite || adcWrite || vbusWrite || chargerWrite || (data!=null && data.Length==3 && (group>=0 || gpio>=0));
            if(pending || data==null || (!registerWrite && (data.Length!=2 || Value(address)==null)) || (registerWrite && !ContinuousTransactions && writeAddresses.Count+(chargerWrite || buckWrite || ldswWrite ? data.Length-2 : 1)>64))
            {
                Block("peer-write-unsupported",data==null ? 0 : data.Length,address<0 ? 0ul : (ulong)address);return;
            }
            if(ldswWrite)
            {
                var values=new byte[data.Length-2];Array.Copy(data,2,values,0,values.Length);
                if(!ldsw.TryWrite(address,values)) {Block("ldsw-config-unsupported",data.Length,(ulong)address);return;}
                for(var i=0;i<values.Length;i++)RecordWrite(address+i,values[i]);
                RegisterWrites+=values.Length;Pointer=address;pending=true;return;
            }
            if(buckWrite)
            {
                var values=new byte[data.Length-2];Array.Copy(data,2,values,0,values.Length);
                if(!buck.TryWrite(address,values)) {Block("buck-config-unsupported",data.Length,(ulong)address);return;}
                for(var i=0;i<values.Length;i++)RecordWrite(address+i,values[i]);
                RegisterWrites+=values.Length;Pointer=address;pending=true;return;
            }
            if(AdcBackend!=null && (adcWrite || adcAutoWrite) && !AdcBackend.CanWriteConfiguration(address,data[2])) {Block("pmic-adc-config-unmodeled",3,(ulong)address);return;}
            if(adcMeasureWrite)
            {
                byte config,ibat;
                if(!adcConfig.TryGetValue(0x509,out config) || !adcConfig.TryGetValue(0x524,out ibat) || !AdcBackend.TaskAt(address,data[2],config,ibat)) {Block("pmic-adc-measure-unmodeled",3,(ulong)address);return;}
                RegisterWrites++;RecordWrite(address,data[2]);Pointer=address;pending=true;return;
            }
            if(adcAutoWrite)
            {
                if(data[2]>1 || (data[2]==1 && !adcConfig.ContainsKey(0x50b))) {Block("pmic-adc-auto-update-unsupported",3,(ulong)address);return;}
                if(data[2]==1) {AdcAutoUpdateRequests++;AdcAutoUpdateLastRequest=adcConfig[0x50b];}
                AdcAutoUpdateWrites++;RegisterWrites++;RecordWrite(address,data[2]);Pointer=address;pending=true;return;
            }
            if(scratchWrite)
            {
                var index=address-0xe01;
                if(index==0 && (data[2]&1)!=0) {Block("boot-monitor-enable-unmodeled",3,(ulong)address);return;}
                scratchValues[index]=data[2];scratchMasks[index]|=(byte)(index==0 ? 254 : 255);
                ScratchWrites++;RegisterWrites++;RecordWrite(address,data[2]);Pointer=address;pending=true;return;
            }
            if(adcWrite)
            {
                if((data[2]&~AdcMask(address))!=0) {Block("pmic-adc-config-unsupported",3,(ulong)address);return;}
                adcConfig[address]=data[2];AdcConfigWrites++;RegisterWrites++;
                RecordWrite(address,data[2]);Pointer=address;pending=true;return;
            }
            if(vbusWrite)
            {
                byte value=data[2];
                bool valid=address==0x201 ? (value==0 || value==1 || (value>=5 && value<=15))
                    : address==0x203 ? value<=1 : (value==0 || (value==1 && VbusCurrentKnown));
                if(!valid) {Block("vbus-config-unsupported",3,(ulong)address);return;}
                if(address==0x201) {VbusCurrent=value;VbusCurrentKnown=true;}
                else if(address==0x203) {VbusSuspend=value;VbusSuspendKnown=true;}
                else if(value==1) VbusApplyRequests++;
                VbusWrites++;RegisterWrites++;RecordWrite(address,value);
                Pointer=address;pending=true;return;
            }
            if(chargerWrite)
            {
                var values=new byte[data.Length-2];Array.Copy(data,2,values,0,values.Length);
                if(!charger.TryWrite(address,values)) {Block("charger-config-unsupported",data.Length,(ulong)address);return;}
                for(var i=0;i<values.Length;i++) {RecordWrite(address+i,values[i]);}
                ChargerWrites+=values.Length;ChargerTransactions++;RegisterWrites+=values.Length;
                Pointer=address;pending=true;return;
            }
            if(registerWrite && gpio>=0)
            {
                var mask=gpio<5 ? 15 : 1;
                if((data[2]&~mask)!=0 || (gpio<5 && data[2]>9)) {Block("gpio-config-unsupported",3,(ulong)address);return;}
                gpioValues[gpio]=data[2];gpioKnown[gpio]=true;GpioWrites++;
                RecordWrite(address,data[2]);RegisterWrites++;
                Pointer=address;pending=true;return;
            }
            if(registerWrite)
            {
                var bits=(byte)(data[2]&groupMasks[group]);
                switch(address-groupBases[group])
                {
                    case 0:events[group]|=bits;break;
                    case 1:events[group]&=(byte)~bits;break;
                    case 2:enables[group]|=bits;break;
                    case 3:enables[group]&=(byte)~bits;break;
                }
                RecordWrite(address,data[2]);RegisterWrites++;
                Pointer=address;pending=true;return;
            }
            Pointer=address;PointerWrites++;pending=true;
        }
        public byte[] Read(int count=1)
        {
            if(pending && adcReadWindow!=null)
            {
                if(count<1 || count>adcReadWindow.Length-adcReadOffset) {Block("pmic-adc-stream-unmodeled",count,(ulong)(Pointer+adcReadOffset));return null;}
                var part=new byte[count];Array.Copy(adcReadWindow,adcReadOffset,part,0,count);
                RecordRead(Pointer+adcReadOffset,part);adcReadOffset+=count;return part;
            }
            var value=LdswState!=null && ldsw.Owns(Pointer) ? ldsw.Read(Pointer,count) : BuckState!=null && buck.Owns(Pointer) ? buck.Read(Pointer,count) : IsChargerStatus(Pointer) ? ReadChargerStatus(Pointer,count) : AdcBackend!=null && Pointer>=0x510 && Pointer<=0x51a ? AdcBackend.Read(Pointer,count) : GuestChargerStorage && charger.Owns(Pointer) ? charger.Read(Pointer,count) : Value(Pointer);
            if(pending || value==null || count!=value.Length || (!ContinuousTransactions && readAddresses.Count>=(InterruptRegistersEnabled ? 64 : 16)))
            {Block("peer-read-unsupported",count);return null;}
            if(AdcBackend!=null && AdcBackend.SupportsResultStream && Pointer>=0x510 && Pointer<=0x51a)
            {adcReadWindow=AdcBackend.Read(Pointer,0x51b-Pointer) ?? (byte[])value.Clone();adcReadOffset=count;}
            pending=true;RecordRead(Pointer,value);return value;
        }
        private void RecordRead(int address,byte[] value)
        {
            if(IsChargerStatus(address))
            {
                ChargerStatusReads++;ChargerStatusBytes+=value.Length;
                if(chargerStatusReadAddresses.Count==64) {chargerStatusReadAddresses.RemoveAt(0);chargerStatusReadPayloads.RemoveAt(0);}
                chargerStatusReadAddresses.Add(address);chargerStatusReadPayloads.Add(BitConverter.ToString(value));
            }
            if(ContinuousTransactions && readAddresses.Count>=64) {readAddresses.RemoveAt(0);readValues.RemoveAt(0);readPayloads.RemoveAt(0);}
            if(address>=0x510 && address<=0x51a)
            {
                AdcResultReads++;AdcResultBytes+=value.Length;
                if(adcResultAddresses.Count==64) {adcResultAddresses.RemoveAt(0);adcResultPayloads.RemoveAt(0);}
                adcResultAddresses.Add(address);adcResultPayloads.Add(BitConverter.ToString(value));
            }
            DataReads++;ReturnedBytes+=value.Length;readAddresses.Add(address);readValues.Add(value.Length==1 ? value[0] : value[0]|(value[1]<<8));readPayloads.Add(BitConverter.ToString(value));
        }
        private void RecordWrite(int address,int value)
        {
            if(ContinuousTransactions && writeAddresses.Count>=64) {writeAddresses.RemoveAt(0);writeValues.RemoveAt(0);}
            writeAddresses.Add(address);writeValues.Add(value);
        }
        public void FinishTransmission()
        {
            if(!pending) {Block("peer-finish-without-transaction",0);return;}
            pending=false;if(adcReadWindow!=null)Pointer+=adcReadOffset;adcReadWindow=null;adcReadOffset=0;Finishes++;
        }
        internal bool ContinuousTransactions {get;set;}
        private byte[] adcReadWindow;private int adcReadOffset;
        private readonly List<string> readPayloads=new List<string>();
        public string[] ReadPayloads=>readPayloads.ToArray();
        private readonly List<int> adcResultAddresses=new List<int>();private readonly List<string> adcResultPayloads=new List<string>();
        public int AdcResultReads {get;private set;}public int AdcResultBytes {get;private set;}
        public int[] AdcResultAddresses=>adcResultAddresses.ToArray();public string[] AdcResultPayloads=>adcResultPayloads.ToArray();
        internal IBlackwallPmicAdcBackend AdcBackend {get;set;}
        internal void LatchVirtualAdcEvent(byte bits)
        {
            if(!InterruptRegistersEnabled || (bits&~0xcf)!=0)throw new InvalidOperationException("Explicit ADC event bank required");
            events[0]|=bits;
        }
        internal void LatchVirtualWatchdogWarning()
        {
            if(!InterruptRegistersEnabled)throw new InvalidOperationException("Explicit event registers required");
            events[4]|=8;
        }
        private readonly byte[] scratchValues=new byte[2],scratchMasks=new byte[2];
        public bool GuestScratchStorage {get;}
        public int Scratch0InitialMock {get;}
        public int ScratchWrites {get;private set;}
        public byte[] ScratchValues=>(byte[])scratchValues.Clone();
        public byte[] ScratchKnownMasks=>(byte[])scratchMasks.Clone();
        private static int AdcMask(int address)
        {
            switch(address) {case 0x509:case 0x50a:return 3;case 0x50b:return 15;case 0x50d:return 255;case 0x524:return 1;default:return -1;}
        }
        private readonly SortedDictionary<int,byte> adcConfig=new SortedDictionary<int,byte>();
        public bool GuestAdcStorage {get;}
        public bool AdcSourceReset {get;}
        public int AdcAutoUpdateWrites {get;private set;}
        public int AdcAutoUpdateRequests {get;private set;}
        public byte AdcAutoUpdateLastRequest {get;private set;}
        public int AdcConfigWrites {get;private set;}
        public int[] AdcConfigAddresses {get {var result=new List<int>();foreach(var pair in adcConfig)result.Add(pair.Key);return result.ToArray();}}
        public int[] AdcConfigValues {get {var result=new List<int>();foreach(var pair in adcConfig)result.Add(pair.Value);return result.ToArray();}}
        public bool GuestVbusStorage {get;}
        public bool VbusCurrentKnown {get;private set;}
        public bool VbusSuspendKnown {get;private set;}
        public byte VbusCurrent {get;private set;}
        public byte VbusSuspend {get;private set;}
        public int VbusWrites {get;private set;}
        public int VbusApplyRequests {get;private set;}
        public bool GuestChargerStorage {get;}
        public string BuckState {get;}
        public string LdswState {get;}
        public int[] LdswKnownAddresses=>LdswState==null ? new int[0] : ldsw.KnownAddresses;
        public int[] LdswKnownValues=>LdswState==null ? new int[0] : ldsw.KnownValues;
        public int LdswConfigWrites=>ldsw.ConfigWrites;
        public int LdswTaskWrites=>ldsw.TaskWrites;
        public int[] LdswTaskRequests=>ldsw.TaskRequests;
        public int[] BuckKnownAddresses=>BuckState==null ? new int[0] : buck.KnownAddresses;
        public int[] BuckKnownValues=>BuckState==null ? new int[0] : buck.KnownValues;
        public int BuckConfigWrites=>buck.ConfigWrites;
        public int BuckTaskWrites=>buck.TaskWrites;
        public int[] BuckTaskRequests=>buck.TaskRequests;
        public string ChargerStatusProfile {get;}
        private bool IsChargerStatus(int address)=>ChargerStatusProfile!=null && Array.IndexOf(chargerStatusAddresses,address)>=0;
        private byte[] ReadChargerStatus(int address,int count)
        {
            if(count<1 || count>3)return null;
            var result=new byte[count];
            for(var i=0;i<count;i++)
            {
                if(!IsChargerStatus(address+i))return null;
                if(address+i==0x334 && ChargerStatusProfile=="battery-detected-idle-snapshot")result[i]=1;
            }
            return result;
        }
        private static readonly int[] chargerStatusAddresses={0x32d,0x332,0x333,0x334,0x336,0x337};
        public int[] ChargerStatusAddresses=>ChargerStatusProfile==null ? new int[0] : (int[])chargerStatusAddresses.Clone();
        public byte[] ChargerStatusValues=>ChargerStatusProfile==null ? new byte[0] : new byte[]{0,0,0,(byte)(ChargerStatusProfile=="battery-detected-idle-snapshot" ? 1 : 0),0,0};
        public int ChargerStatusReads {get;private set;}public int ChargerStatusBytes {get;private set;}
        private readonly List<int> chargerStatusReadAddresses=new List<int>();private readonly List<string> chargerStatusReadPayloads=new List<string>();
        public int[] ChargerStatusReadAddresses=>chargerStatusReadAddresses.ToArray();public string[] ChargerStatusReadPayloads=>chargerStatusReadPayloads.ToArray();
        public int ChargerWrites {get;private set;}
        public int ChargerTransactions {get;private set;}
        public int[] ChargerKnownAddresses=>GuestChargerStorage ? charger.KnownAddresses : new int[0];
        public int[] ChargerKnownValues=>GuestChargerStorage ? charger.KnownValues : new int[0];
        public int[] ChargerAliasKnownMasks=>GuestChargerStorage ? charger.AliasKnownMasks : new int[0];
        public bool GuestGpioStorage {get;}
        public int GpioWrites {get;private set;}
        public int[] GpioKnownAddresses
        {
            get { var result=new List<int>();for(var i=0;i<gpioKnown.Length;i++)if(gpioKnown[i])result.Add(0x600+i);return result.ToArray(); }
        }
        public int[] GpioValues
        {
            get { var result=new List<int>();for(var i=0;i<gpioKnown.Length;i++)if(gpioKnown[i])result.Add(gpioValues[i]);return result.ToArray(); }
        }
        public bool InterruptOutputModeConfigured=>gpioKnown[1] && gpioValues[1]==5;
        public bool InterruptRegistersEnabled {get;}
        public byte[] EventState=>(byte[])events.Clone();
        public byte[] EnableState=>(byte[])enables.Clone();
        public bool DigitalIrqPending
        {
            get { for(var i=0;i<events.Length;i++)if((events[i]&enables[i])!=0)return true;return false; }
        }
        public int RegisterWrites {get;private set;}
        public int[] WriteAddresses=>writeAddresses.ToArray();
        public int[] WriteValues=>writeValues.ToArray();
        public int[] ReadAddresses=>readAddresses.ToArray();
        public int[] ReadValues=>readValues.ToArray();
        public int Pointer {get;private set;}
        public int PointerWrites {get;private set;}
        public int DataReads {get;private set;}
        public int ReturnedBytes {get;private set;}
        public int Finishes {get;private set;}
        public int AccessCount {get;private set;}
        public ulong LastAddress {get;private set;}
        public int LastWidth {get;private set;}
        public ulong LastValue {get;private set;}
        public string LastOperation {get;private set;}
        private sealed class LdswRegisterBank
        {
            private static readonly int[] addresses={0x805,0x806,0x807,0x808,0x809,0x80c,0x80d};
            private readonly byte[] values=new byte[7];private readonly bool[] known=new bool[7];private readonly int[] tasks=new int[4];
            public int ConfigWrites {get;private set;}public int TaskWrites {get;private set;}
            public int[] TaskRequests=>(int[])tasks.Clone();
            public void Reset(bool sourceReset)
            {
                Array.Clear(values,0,7);Array.Clear(tasks,0,4);ConfigWrites=TaskWrites=0;
                for(var i=0;i<7;i++)known[i]=sourceReset;
            }
            public bool Owns(int address)=>(address>=0x800 && address<=0x803) || Array.IndexOf(addresses,address)>=0;
            public byte[] Read(int address,int count)
            {
                if(count<1 || count>5)return null;
                var result=new byte[count];
                for(var i=0;i<count;i++) {var index=Array.IndexOf(addresses,address+i);if(index<0 || !known[index])return null;result[i]=values[index];}
                return result;
            }
            public bool TryWrite(int address,byte[] data)
            {
                if(address>=0x800 && address<=0x803)
                {
                    if(data.Length!=1 || data[0]>1)return false;
                    TaskWrites++;if(data[0]==1)tasks[address-0x800]++;return true;
                }
                for(var i=0;i<data.Length;i++)
                {
                    var a=address+i;if(Array.IndexOf(addresses,a)<0)return false;
                    var max=a==0x805 || a==0x806 ? 15 : a==0x807 ? 255 : a==0x808 || a==0x809 ? 1 : 23;
                    if(data[i]>max)return false;
                }
                for(var i=0;i<data.Length;i++) {var index=Array.IndexOf(addresses,address+i);known[index]=true;values[index]=data[i];ConfigWrites++;}
                return true;
            }
            public int[] KnownAddresses {get {var result=new List<int>();for(var i=0;i<7;i++)if(known[i])result.Add(addresses[i]);return result.ToArray();}}
            public int[] KnownValues {get {var result=new List<int>();for(var i=0;i<7;i++)if(known[i])result.Add(values[i]);return result.ToArray();}}
        }
        private readonly LdswRegisterBank ldsw=new LdswRegisterBank();
        private sealed class BuckRegisterBank
        {
            private static readonly int[] addresses={0x408,0x409,0x40a,0x40b,0x40c,0x40d,0x40e,0x40f,0x415};
            private readonly byte[] values=new byte[9];private readonly bool[] known=new bool[9];private readonly int[] tasks=new int[8];
            public int ConfigWrites {get;private set;}public int TaskWrites {get;private set;}
            public int[] TaskRequests=>(int[])tasks.Clone();
            public void Reset(bool sourceReset)
            {
                Array.Clear(known,0,9);Array.Clear(values,0,9);Array.Clear(tasks,0,8);ConfigWrites=TaskWrites=0;
                if(sourceReset) {for(var i=0;i<9;i++)known[i]=true;values[0]=values[1]=2;values[2]=values[3]=8;}
            }
            public bool Owns(int address)=>(address>=0x400 && address<=0x407) || Array.IndexOf(addresses,address)>=0;
            public byte[] Read(int address,int count)
            {
                if(count<1 || count>8)return null;
                var result=new byte[count];
                for(var i=0;i<count;i++) {var index=Array.IndexOf(addresses,address+i);if(index<0 || !known[index])return null;result[i]=values[index];}
                return result;
            }
            public bool TryWrite(int address,byte[] data)
            {
                if(address>=0x400 && address<=0x407)
                {
                    if(data.Length!=1 || data[0]>1)return false;
                    TaskWrites++;if(data[0]==1)tasks[address-0x400]++;return true;
                }
                for(var i=0;i<data.Length;i++)
                {
                    var a=address+i;if(Array.IndexOf(addresses,a)<0)return false;
                    if(a<=0x40b && data[i]>24)return false;
                    if(a==0x40f && data[i]>3)return false;
                    if(a==0x415 && data[i]>15)return false;
                }
                for(var i=0;i<data.Length;i++) {var index=Array.IndexOf(addresses,address+i);known[index]=true;values[index]=data[i];ConfigWrites++;}
                return true;
            }
            public int[] KnownAddresses {get {var result=new List<int>();for(var i=0;i<9;i++)if(known[i])result.Add(addresses[i]);return result.ToArray();}}
            public int[] KnownValues {get {var result=new List<int>();for(var i=0;i<9;i++)if(known[i])result.Add(values[i]);return result.ToArray();}}
        }
        private readonly BuckRegisterBank buck=new BuckRegisterBank();
        private sealed class ChargerRegisterBank
        {
            public void Reset()
            {
                Array.Clear(known,0,known.Length);Array.Clear(values,0,values.Length);
                Array.Clear(aliasValues,0,aliasValues.Length);Array.Clear(aliasKnown,0,aliasKnown.Length);
                known[8]=known[9]=known[10]=known[11]=true;
                values[8]=8;values[9]=0;values[10]=0xcf;values[11]=1;
            }
            private int Mask(int address)
            {
                if(address>=0x304 && address<=0x307)return 3;
                if(address>=0x308 && address<=0x30b)return (address&1)==0 ? 255 : 1;
                if(address==0x30c || address==0x30d)return 15;
                if(address==0x30e || address==0x30f || address==0x33c || address==0x350)return 1;
                if(address>=0x310 && address<=0x31b)return (address&1)==0 ? 255 : 3;
                return -1;
            }
            public bool Owns(int address)=>Mask(address)>=0;
            public byte[] Read(int address,int count)
            {
                if(count<1 || count>2)return null;
                if(address>=0x304 && address<=0x307)
                {
                    var alias=(address-0x304)/2;
                    if(count!=1 || (address&1)!=0 || aliasKnown[alias]!=3)return null;
                    return new byte[]{aliasValues[alias]};
                }
                var result=new byte[count];
                for(var i=0;i<count;i++)
                {
                    var index=address+i-0x300;
                    if(Mask(address+i)<0 || index<0 || index>=known.Length || !known[index])return null;
                    result[i]=values[index];
                }
                return result;
            }
            public bool TryWrite(int address,byte[] data)
            {
                if(data.Length<1 || data.Length>2)return false;
                if(address>=0x304 && address<=0x307)
                {
                    if(data.Length!=1 || (data[0]&~3)!=0)return false;
                    var alias=(address-0x304)/2;
                    if((address&1)==0)aliasValues[alias]|=data[0];
                    else aliasValues[alias]&=(byte)~data[0];
                    aliasKnown[alias]|=data[0];return true;
                }
                for(var i=0;i<data.Length;i++)
                {
                    var mask=Mask(address+i);
                    if(mask<0 || (data[i]&~mask)!=0 || address+i<0x308)return false;
                }
                for(var i=0;i<data.Length;i++) {var index=address+i-0x300;values[index]=data[i];known[index]=true;}
                return true;
            }
            public int[] KnownAddresses
            {
                get {var result=new List<int>();for(var i=0;i<known.Length;i++)if(known[i])result.Add(0x300+i);for(var i=0;i<2;i++)if(aliasKnown[i]==3)result.Add(0x304+2*i);return result.ToArray();}
            }
            public int[] KnownValues
            {
                get {var result=new List<int>();foreach(var address in KnownAddresses)result.Add(Read(address,1)[0]);return result.ToArray();}
            }
            public int[] AliasKnownMasks=>new int[]{aliasKnown[0],aliasKnown[1]};
            private readonly byte[] values=new byte[81];
            private readonly bool[] known=new bool[81];
            private readonly byte[] aliasValues=new byte[2],aliasKnown=new byte[2];
        }
        private readonly ChargerRegisterBank charger=new ChargerRegisterBank();
        private static readonly int[] groupBases={2,6,10,14,18,22,26,34};
        private static readonly byte[] groupMasks={255,63,63,7,15,63,63,31};
        private readonly bool[] gpioKnown=new bool[30];
        private readonly byte[] gpioValues=new byte[30];
        private readonly byte[] events=new byte[8],enables=new byte[8];
        private readonly List<int> writeAddresses=new List<int>(),writeValues=new List<int>();
        private bool pending;
        private readonly List<int> readAddresses=new List<int>();
        private readonly List<int> readValues=new List<int>();
    }
}

namespace Antmicro.Renode.Peripherals.Miscellaneous
{
using System;
using System.Collections.Generic;
using Antmicro.Renode.Core;
using Antmicro.Renode.Peripherals.I2C;
using Antmicro.Renode.Peripherals.CPU;
using Antmicro.Renode.Peripherals.Timers;
using Antmicro.Renode.Time;

public sealed class BlackwallPmicWatchdogModel:Antmicro.Renode.Peripherals.IPeripheral
{
    public BlackwallPmicWatchdogModel(IMachine machine,Action warning,Action resetRequest)
    {
        warn=new LimitTimer(machine.ClockSource,500,this,"PmicWarning",1,Direction.Ascending,enabled:false,workMode:WorkMode.OneShot,eventEnabled:true);
        expiry=new LimitTimer(machine.ClockSource,500,this,"PmicExpiry",2,Direction.Ascending,enabled:false,workMode:WorkMode.OneShot,eventEnabled:true);
        warn.LimitReached+=()=> {Warnings++;warning();};
        expiry.LimitReached+=()=> {Running=false;ResetRequested=true;ResetRequests++;warn.Enabled=false;resetRequest();};
        Reset();
    }
    public void Reset()
    {
        warn.Reset();expiry.Reset();ConfigKnown=TargetKnown=Running=ResetRequested=false;
        Config=0;Target=0;staged=null;Starts=Stops=Kicks=Strobes=Warnings=ResetRequests=0;
    }
    public bool StageTarget(byte[] value)
    {
        if(Running || ResetRequested || value==null || value.Length!=3)return false;
        staged=(byte[])value.Clone();return true;
    }
    public bool Write(int address,byte value)
    {
        if(address==0x705)
        {
            if(Running || ResetRequested || value!=0x0a)return false;
            Config=value;ConfigKnown=true;return true;
        }
        if(address!=0x700 && address!=0x701 && address!=0x703 && address!=0x704)return false;
        if(value==0)return true;
        if(value!=1 || ResetRequested)return false;
        if(address==0x701) {warn.Enabled=expiry.Enabled=false;Running=false;Stops++;return true;}
        if(address==0x703)
        {
            if(Running || !ConfigKnown || staged==null)return false;
            uint next=(uint)((staged[0]<<16)|(staged[1]<<8)|staged[2]);
            if(next<2)return false;
            Target=next;TargetKnown=true;Strobes++;return true;
        }
        if(address==0x700)
        {
            if(Running || !ConfigKnown || !TargetKnown)return false;
            Starts++;Running=true;Arm();return true;
        }
        if(!Running)return false;
        Kicks++;Arm();return true;
    }
    private void Arm()
    {
        warn.Enabled=expiry.Enabled=false;
        warn.Limit=Target-1;expiry.Limit=Target;
        warn.ResetValue();expiry.ResetValue();warn.Enabled=expiry.Enabled=true;
    }
    public byte[] Read(int address,int count,int holeMock)
    {
        if(address==0x705 && count==1 && ConfigKnown)return new byte[]{Config};
        if(address==0x708 && count==3 && staged!=null)return (byte[])staged.Clone();
        // The recovery guard ignores these two bytes. Filling them requires a separate explicit mock.
        if(address==0x705 && count==6 && ConfigKnown && staged!=null && holeMock==0)
            return new byte[]{Config,0,0,staged[0],staged[1],staged[2]};
        return null;
    }
    public bool ConfigKnown {get;private set;}
    public bool TargetKnown {get;private set;}
    public byte Config {get;private set;}
    public uint Target {get;private set;}
    public bool Running {get;private set;}
    public bool ResetRequested {get;private set;}
    public int Starts {get;private set;} public int Stops {get;private set;} public int Kicks {get;private set;}
    public int Strobes {get;private set;} public int Warnings {get;private set;} public int ResetRequests {get;private set;}
    private byte[] staged;
    private readonly LimitTimer warn,expiry;
}

public sealed class BlackwallPmicTimedProbe:II2CPeripheral
{
    public BlackwallPmicTimedProbe(IMachine machine,string timerProfile,int recoveryReadHoleMock=-1,string vbusState=null,string adcState=null,string scratchState=null,int scratch0InitialMock=-1,string measurementProfile=null,int vbatCode=-1,int ibatCode=-1,int sharedResultBitsZeroMock=-1,int ntcCode=-1,int dieTempCode=-1,int vsysCode=-1,string resultResetProfile=null,int vbusCode=-1,string chargerStatusProfile=null,string buckState=null,string ldswState=null)
    {
        if(timerProfile!="fast-reset-stopped" || (recoveryReadHoleMock!=-1 && recoveryReadHoleMock!=0))
            throw new ArgumentException("Explicit stopped fast watchdog profile and optional zero-hole mock required");
        this.machine=machine;RecoveryReadHoleMock=recoveryReadHoleMock;
        Inner=new BlackwallPmicRestoreProbe("source-reset-readonly","explicit-idle","guest-storage","guest-storage",vbusState,adcState,scratchState,scratch0InitialMock,chargerStatusProfile,buckState,ldswState);
        Timer=new BlackwallPmicWatchdogModel(machine,()=>Inner.LatchVirtualWatchdogWarning(),Expired);
        if(measurementProfile!=null)
        {
            if(adcState!="source-reset-storage")throw new ArgumentException("Explicit source-reset ADC config required");
            if(measurementProfile=="discharging-vbat-ibat-fixture")
            {
                if(ntcCode!=-1 || dieTempCode!=-1 || vsysCode!=-1 || resultResetProfile!=null || vbusCode!=-1)throw new ArgumentException("Queued samples require queued profile");
                AdcConversion=new BlackwallPmicAdcConversion(machine,vbatCode,ibatCode,250,sharedResultBitsZeroMock,Inner.LatchVirtualAdcEvent);Inner.AdcBackend=AdcConversion;
            }
            else if(measurementProfile=="queued-six-channel-fixture")
            {
                if(sharedResultBitsZeroMock!=-1)throw new ArgumentException("Use explicit queued result reset profile");
                QueuedAdc=new BlackwallPmicQueuedAdc(machine,new int[]{vbatCode,ntcCode,ibatCode,dieTempCode,vsysCode,vbusCode},resultResetProfile,Inner.LatchVirtualAdcEvent);Inner.AdcBackend=QueuedAdc;Inner.ContinuousTransactions=true;
            }
            else throw new ArgumentException("Unknown measurement profile");
        }
        else if(vbatCode!=-1 || ibatCode!=-1 || sharedResultBitsZeroMock!=-1 || ntcCode!=-1 || dieTempCode!=-1 || vsysCode!=-1 || resultResetProfile!=null || vbusCode!=-1)throw new ArgumentException("Measurement fixture must be selected");
        Reset();
    }
    public void Reset()
    {
        if(AdcConversion!=null)AdcConversion.Reset();if(QueuedAdc!=null)QueuedAdc.Reset();
        Inner.Reset();Timer.Reset();frame.Clear();delegated=reading=false;readWindow=null;readOffset=0;Pointer=-1;
        TimerWrites=TimerReads=Stops=RepeatedStarts=0;ownAccesses=0;lastWasOwn=false;lastAddress=lastValue=0;lastWidth=0;lastOperation="none";
    }
    private void Expired()
    {
        ownAccesses++;lastWasOwn=true;lastAddress=0x700;lastWidth=0;lastValue=0;lastOperation="pmic-watchdog-reset-request";
        machine.PauseAndRequestEmulationPause();
    }
    private void Block(string operation,int width,ulong value=0)
    {
        ownAccesses++;lastWasOwn=true;lastAddress=Pointer<0 ? 0ul : (ulong)Pointer;lastWidth=width;lastValue=value;lastOperation=operation;
        throw new CpuAbortException("Blackwall PMIC timer unsupported "+operation);
    }
    public void Write(byte[] data)
    {
        if(data==null || data.Length==0 || reading || delegated) {Block("timer-frame-state",data==null ? 0 : data.Length);return;}
        if(frame.Count==0 && data[0]!=7)
        {
            try {Inner.Write(data);} catch(CpuAbortException) {lastWasOwn=false;throw;}
            Pointer=-1;delegated=true;return;
        }
        if(frame.Count+data.Length>5) {Block("timer-frame-too-long",data.Length);return;}
        var next=new List<byte>(frame);next.AddRange(data);
        if(next[0]!=7 || (next.Count>=2 && !TimerAddress(next[1]))) {Block("timer-register-unknown",data.Length);return;}
        if(next.Count>=2 && next.Count>(next[1]==8 ? 5 : 3)) {Block("timer-frame-length",next.Count);return;}
        frame.Clear();frame.AddRange(next);
    }
    private bool TimerAddress(byte offset)=>offset==0 || offset==1 || offset==3 || offset==4 || offset==5 || offset==6 || offset==7 || offset==8;
    public byte[] Read(int count=1)
    {
        if(delegated) {return ReadInner(count);}
        if(reading)
        {
            if(readWindow==null || count<=0 || readOffset+count>readWindow.Length) {Block("timer-read-overlap",count);return null;}
            var tail=new byte[count];Array.Copy(readWindow,readOffset,tail,0,count);readOffset+=count;TimerReads++;return tail;
        }
        if(frame.Count!=0)
        {
            if(frame.Count!=2) {Block("timer-read-incomplete-frame",count);return null;}
            Pointer=0x700+frame[1];frame.Clear();RepeatedStarts++;
        }
        if(Pointer<0) {delegated=true;return ReadInner(count);}
        byte[] result;
        if(Pointer==0x705 && count==4 && RecoveryReadHoleMock==0)
        {
            readWindow=Timer.Read(Pointer,6,RecoveryReadHoleMock);
            result=readWindow==null ? null : new byte[4];
            if(result!=null) {Array.Copy(readWindow,result,4);readOffset=4;}
        }
        else result=Timer.Read(Pointer,count,RecoveryReadHoleMock);
        if(result==null) {Block("timer-read-unknown",count);return null;}
        reading=true;TimerReads++;return result;
    }
    private byte[] ReadInner(int count)
    {
        try {return Inner.Read(count);} catch(CpuAbortException) {lastWasOwn=false;throw;}
    }
    public void FinishTransmission()
    {
        if(delegated)
        {
            try {Inner.FinishTransmission();} catch(CpuAbortException) {lastWasOwn=false;throw;}
            delegated=false;Stops++;return;
        }
        if(reading) {reading=false;readWindow=null;readOffset=0;Stops++;return;}
        if(frame.Count<2) {Block("timer-stop-incomplete-frame",frame.Count);return;}
        int address=0x700+frame[1];
        if(frame.Count==2) {Pointer=address;frame.Clear();Stops++;return;}
        bool accepted=address==0x708 && frame.Count==5
            ? Timer.StageTarget(new byte[]{frame[2],frame[3],frame[4]})
            : frame.Count==3 && address!=0x708 && Timer.Write(address,frame[2]);
        if(!accepted) {Block("timer-write-unsupported",frame.Count,(ulong)address);return;}
        Pointer=address;frame.Clear();TimerWrites++;Stops++;
    }
    public BlackwallPmicQueuedAdc QueuedAdc {get;}
    public BlackwallPmicAdcConversion AdcConversion {get;}
    public BlackwallPmicRestoreProbe Inner {get;}
    public BlackwallPmicWatchdogModel Timer {get;}
    public int RecoveryReadHoleMock {get;}
    public int Pointer {get;private set;}
    public int TimerWrites {get;private set;} public int TimerReads {get;private set;}
    public int Stops {get;private set;} public int RepeatedStarts {get;private set;}
    public int AccessCount=>ownAccesses+Inner.AccessCount;
    public ulong LastAddress=>lastWasOwn ? lastAddress : Inner.LastAddress;
    public int LastWidth=>lastWasOwn ? lastWidth : Inner.LastWidth;
    public ulong LastValue=>lastWasOwn ? lastValue : Inner.LastValue;
    public string LastOperation=>lastWasOwn ? lastOperation : Inner.LastOperation;
    private readonly IMachine machine;
    private readonly List<byte> frame=new List<byte>();
    private byte[] readWindow;
    private int readOffset;
    private bool delegated,reading,lastWasOwn;
    private int ownAccesses,lastWidth;
    private ulong lastAddress,lastValue;
    private string lastOperation;
}
}

namespace Antmicro.Renode.Peripherals.Miscellaneous
{
using System;
using Antmicro.Renode.Core;
using Antmicro.Renode.Peripherals.Timers;
using Antmicro.Renode.Time;
// Explicit raw sample fixture; nominal virtual conversion time is not measured hardware timing.
public sealed class BlackwallPmicAdcConversion:IBlackwallPmicAdcBackend,Antmicro.Renode.Peripherals.IPeripheral
{
    public BlackwallPmicAdcConversion(IMachine machine,int vbatCode,int ibatCode,uint conversionMicroseconds,int sharedBitsZeroMock,Action<byte> complete)
    {
        if(complete==null || vbatCode<0 || vbatCode>1023 || ibatCode<0 || ibatCode>1023 || conversionMicroseconds==0 || conversionMicroseconds>1000000 || (sharedBitsZeroMock!=-1 && sharedBitsZeroMock!=0))throw new ArgumentException("Explicit raw10 samples, bounded conversion time and optional zero-bit mock required");
        VbatCode=vbatCode;IbatCode=ibatCode;ConversionMicroseconds=conversionMicroseconds;SharedBitsZeroMock=sharedBitsZeroMock;this.complete=complete;
        voltage=new LimitTimer(machine.ClockSource,1000000,this,"PmicVbatConversion",conversionMicroseconds,Direction.Ascending,enabled:false,workMode:WorkMode.OneShot,eventEnabled:true);
        current=new LimitTimer(machine.ClockSource,1000000,this,"PmicIbatConversion",conversionMicroseconds,Direction.Ascending,enabled:false,workMode:WorkMode.OneShot,eventEnabled:true);
        voltage.LimitReached+=VoltageDone;current.LimitReached+=CurrentDone;Reset();
    }
    public void Reset()
    {
        voltage.Reset();current.Reset();Array.Clear(values,0,values.Length);Array.Clear(masks,0,masks.Length);
        if(SharedBitsZeroMock==0) {masks[5]=0xfc;masks[10]=0xcf;}
        Phase="idle";Requests=RepeatedDrops=VbatCompletions=IbatCompletions=0;paired=false;
    }
    public bool SupportsResultStream=>false;
    public bool OwnsTask(int address)=>address==0x500;
    public bool TaskAt(int address,byte trigger,byte config,byte ibatEnable)=>OwnsTask(address) && Task(trigger,config,ibatEnable);
    public bool CanWriteConfiguration(int address,byte value)=>Phase=="idle" && (address!=0x509 || value==0);
    public bool Task(byte trigger,byte config,byte ibatEnable)
    {
        if(trigger==0)return true;
        if(trigger!=1 || config!=0 || ibatEnable>1)return false; // Burst and automatic scheduling require separate models.
        if(Phase=="ibat")return false; // A queued alternate request is outside this bounded subset.
        if(Phase=="vbat") {if(paired!=(ibatEnable==1))return false;RepeatedDrops++;return true;}
        paired=ibatEnable==1;Requests++;Phase="vbat";voltage.ResetValue();voltage.Enabled=true;return true;
    }
    private void Set(int address,byte value) {values[address-0x510]=value;masks[address-0x510]=255;}
    private void Merge(int address,byte mask,byte value)
    {
        int n=address-0x510;values[n]=(byte)((values[n]&~mask)|(value&mask));masks[n]|=mask;
    }
    private void VoltageDone()
    {
        Set(0x511,(byte)(VbatCode>>2));Merge(0x515,3,(byte)(VbatCode&3));VbatCompletions++;
        Phase=paired ? "ibat" : "idle";
        if(paired) {current.ResetValue();current.Enabled=true;}
        complete(1);
    }
    private void CurrentDone()
    {
        Set(0x518,(byte)(IbatCode>>2));Merge(0x51a,0x30,(byte)((IbatCode&3)<<4));
        Set(0x510,4); // Declared discharging/valid fixture, not a sensed charging state.
        IbatCompletions++;Phase="idle";complete(0x40);
    }
    public byte[] Read(int address,int count)
    {
        if(count<1 || count>11 || address<0x510 || address>0x51a || count>0x51b-address)return null;
        for(int i=0;i<count;i++)if(masks[address-0x510+i]!=255)return null;
        var result=new byte[count];Array.Copy(values,address-0x510,result,0,count);return result;
    }
    public int VbatCode {get;} public int IbatCode {get;} public uint ConversionMicroseconds {get;} public int SharedBitsZeroMock {get;}
    public string Phase {get;private set;} public int Requests {get;private set;} public int RepeatedDrops {get;private set;}
    public int VbatCompletions {get;private set;} public int IbatCompletions {get;private set;}
    public ulong VbatTicks=>voltage.Value;public ulong IbatTicks=>current.Value;
    public byte[] Values=>(byte[])values.Clone(); public byte[] KnownMasks=>(byte[])masks.Clone();
    private readonly byte[] values=new byte[11],masks=new byte[11];private bool paired;
    private readonly LimitTimer voltage,current;private readonly Action<byte> complete;
}
}

namespace Antmicro.Renode.Peripherals.Miscellaneous
{
using System;using System.Collections.Generic;
using Antmicro.Renode.Core;using Antmicro.Renode.Peripherals.Timers;using Antmicro.Renode.Time;
public sealed class BlackwallPmicQueuedAdc:IBlackwallPmicAdcBackend,Antmicro.Renode.Peripherals.IPeripheral
{
    public BlackwallPmicQueuedAdc(IMachine machine,int[] raw,string resultResetProfile,Action<byte> complete)
    {
        if(raw==null || raw.Length!=6 || complete==null || (resultResetProfile!=null && resultResetProfile!="source-reset"))throw new ArgumentException("Explicit six raw10 samples and optional source-reset results required");
        foreach(var sample in raw)if(sample<0 || sample>1023)throw new ArgumentException("Raw sample out of range");
        samples=(int[])raw.Clone();ResultResetProfile=resultResetProfile;this.complete=complete;
        timer=new LimitTimer(machine.ClockSource,1000000,this,"PmicQueuedConversion",250,Direction.Ascending,enabled:false,workMode:WorkMode.OneShot,eventEnabled:true);
        timer.LimitReached+=Done;Reset();
    }
    public void Reset()
    {
        timer.Reset();Array.Clear(values,0,11);Array.Clear(masks,0,11);Array.Clear(pending,0,6);Array.Clear(completed,0,6);
        if(ResultResetProfile=="source-reset")for(int i=0;i<11;i++)masks[i]=255;
        active=-1;Requests=RepeatedDrops=AutomaticIbatRequests=0;paired=false;queuedPair=false;order.Clear();
    }
    public bool SupportsResultStream=>true;
    public bool OwnsTask(int address)=>(address>=0x500 && address<=0x503) || address==0x507;
    public bool CanWriteConfiguration(int address,byte value)=>active<0 && PendingMask==0 && (address!=0x509 || value==0);
    public bool Task(byte trigger,byte config,byte ibatEnable)=>TaskAt(0x500,trigger,config,ibatEnable);
    public bool TaskAt(int address,byte trigger,byte config,byte ibatEnable)
    {
        if(!OwnsTask(address))return false;if(trigger==0)return true;
        if(trigger!=1 || config!=0 || ibatEnable>1)return false;
        int channel=address==0x500 ? 0 : address==0x501 ? 1 : address==0x502 ? 3 : address==0x503 ? 4 : 5;
        if(active==channel || pending[channel]) {RepeatedDrops++;return true;}
        pending[channel]=true;if(channel==0)queuedPair=ibatEnable==1;Requests++;StartNext();return true;
    }
    private void StartNext()
    {
        if(active>=0)return;
        for(int i=0;i<6;i++)if(pending[i])
        {
            pending[i]=false;active=i;if(i==0)paired=queuedPair;timer.ResetValue();timer.Enabled=true;return;
        }
    }
    private void Set(int address,byte value) {values[address-0x510]=value;masks[address-0x510]=255;}
    private void Merge(int address,byte mask,byte value) {int n=address-0x510;values[n]=(byte)((values[n]&~mask)|(value&mask));masks[n]|=mask;}
    private void Done()
    {
        int channel=active;if(channel<0)throw new InvalidOperationException("No active conversion");
        int raw=samples[channel];int[] msb={0x511,0x512,0x518,0x513,0x514,0x519};int[] shifts={0,2,4,4,6,6};byte[] events={1,2,0x40,4,8,0x80};
        Set(msb[channel],(byte)(raw>>2));Merge((channel==2 || channel==5) ? 0x51a : 0x515,(byte)(3<<shifts[channel]),(byte)((raw&3)<<shifts[channel]));
        if(channel==2)Set(0x510,4);
        completed[channel]++;if(order.Count==64)order.RemoveAt(0);order.Add(channel);
        if(channel==0 && paired) {if(!pending[2]) {pending[2]=true;AutomaticIbatRequests++;}}
        active=-1;StartNext();complete(events[channel]);
    }
    public byte[] Read(int address,int count)
    {
        if(count<1 || count>11 || address<0x510 || address>0x51a || count>0x51b-address)return null;
        for(int i=0;i<count;i++)if(masks[address-0x510+i]!=255)return null;
        var result=new byte[count];Array.Copy(values,address-0x510,result,0,count);return result;
    }
    public int PendingMask {get {int result=0;for(int i=0;i<6;i++)if(pending[i])result|=1<<i;return result;}}
    public string Active=>active<0 ? "idle" : new string[]{"vbat","ntc","ibat","die","vsys","vbus"}[active];
    public string ResultResetProfile {get;}public int Requests {get;private set;}public int RepeatedDrops {get;private set;}public int AutomaticIbatRequests {get;private set;}
    public int[] Samples=>(int[])samples.Clone();public int[] Completed=>(int[])completed.Clone();public int[] CompletionOrder=>order.ToArray();
    public byte[] Values=>(byte[])values.Clone();public byte[] KnownMasks=>(byte[])masks.Clone();
    private readonly int[] samples,completed=new int[6];private readonly bool[] pending=new bool[6];private int active;private bool paired,queuedPair;
    private readonly byte[] values=new byte[11],masks=new byte[11];private readonly List<int> order=new List<int>();private readonly LimitTimer timer;private readonly Action<byte> complete;
}
}

namespace Antmicro.Renode.Peripherals.Miscellaneous
{
    // Interrupt register subset only. No counter/capture events or NVIC delivery.
    public sealed class BlackwallStimerInterruptStorage : IBlackwallStimer
    {
        public BlackwallStimerInterruptStorage(string profile)
        {
            if(profile!="source-reset-storage")throw new System.ArgumentException("Explicit STIMER interrupt storage required");
            Reset();
        }
        public void Reset() {Enable=Status=0;Reads=Writes=0;}
        public bool Owns(ulong address)=>address==0x40008900 || address==0x40008904 || address==0x40008908 || address==0x4000890c;
        public bool TryRead(ulong address,out uint value)
        {
            value=0;
            if(address==0x40008900)value=Enable;
            else if(address==0x40008904)value=Status;
            else return false;
            Reads++;return true;
        }
        public bool TryWrite(ulong address,uint value)
        {
            if((value&~0x1fffu)!=0)return false;
            if(address==0x40008900)Enable=value;
            else if(address==0x40008904 && value==0)Status=0;
            else if(address==0x40008908)Status&=~value;
            else if(address==0x4000890c)Status|=value;
            else return false;
            Writes++;return true;
        }
        public uint Enable {get;private set;}public uint Status {get;private set;}
        public int Reads {get;private set;}public int Writes {get;private set;}
        public bool Pending=>(Enable&Status)!=0;
    }
}

//
// Copyright (c) 2010-2026 Antmicro
//
// This file is licensed under the MIT License.
// Full license text is available in 'licenses/MIT.txt'.
//
namespace Antmicro.Renode.Peripherals.Timers
{
using System;

using Antmicro.Renode.Core;
using Antmicro.Renode.Core.Structure.Registers;
using Antmicro.Renode.Logging;
using Antmicro.Renode.Peripherals.Bus;
using Antmicro.Renode.Time;

    [AllowedTranslations(AllowedTranslation.ByteToDoubleWord | AllowedTranslation.WordToDoubleWord)]
    public class BlackwallStimerEngine : BasicDoubleWordPeripheral, IKnownSize, IGPIOReceiver
    {
        public BlackwallStimerEngine(IMachine machine) : base(machine)
        {
            // Changing 'CLKSEL' (it's 'NOCLK' by default) is necessary to enable 'systemTimer'.
            systemTimer = new LimitTimer(machine.ClockSource, InvalidFrequency, this, "System Timer", 0x100000000UL,
                Direction.Ascending, enabled: false, workMode: WorkMode.Periodic, eventEnabled: true, autoUpdate: true, divider: 1);
            systemTimer.LimitReached += () => HandleLimitReached();

            for(var i = 0; i < interruptOutputs.Length; i++)
            {
                interruptOutputs[i] = new GPIO();
            }
            for(var i = 0; i < captureRegisters.Length; i++)
            {
                captureRegisters[i] = new CaptureRegister(this, i);
            }
            for(var i = 0; i < compareRegisters.Length; i++)
            {
                compareRegisters[i] = new CompareRegister(this, i, interruptOutputs[i], systemTimer);
            }

            DefineRegisters();
            Reset();
        }

        public void OnGPIO(int number, bool value)
        {
            this.Log(LogLevel.Debug, "GPIO#{0} {1}", number, value ? "set" : "unset");
            foreach(var captureRegister in captureRegisters)
            {
                captureRegister.OnGPIO(number, value);
            }
        }

        public override void Reset()
        {
            Array.ForEach(captureRegisters, register => register.Reset());
            Array.ForEach(compareRegisters, register => register.Reset());
            // All but IRQI should be reset with CompareRegister.Reset; nevertheless, let's unset all IRQs.
            Array.ForEach(interruptOutputs, irq => irq.Unset());
            systemTimer.Reset();

            base.Reset();
        }

        public ulong Frequency => systemTimer.Frequency;

        // Comparator IRQs
        public GPIO IRQA => interruptOutputs[0];

        public GPIO IRQB => interruptOutputs[1];

        public GPIO IRQC => interruptOutputs[2];

        public GPIO IRQD => interruptOutputs[3];

        public GPIO IRQE => interruptOutputs[4];

        public GPIO IRQF => interruptOutputs[5];

        public GPIO IRQG => interruptOutputs[6];

        public GPIO IRQH => interruptOutputs[7];

        // Capture + overflow event IRQ
        public GPIO IRQI => interruptOutputs[8];

        public long Size => 0x110;

        public uint Value
        {
            get
            {
                if(machine.SystemBus.TryGetCurrentCPU(out var cpu))
                {
                    // being here means we are on the CPU thread
                    cpu.SyncTime();
                }
                return (uint)systemTimer.Value;
            }
        }

        public void LoadCounter(uint value)
        {
            systemTimer.Value=value;
            Array.ForEach(compareRegisters, register => register.UpdateState());
        }

        private void DefineRegisters()
        {
            Registers.Capture0.DefineMany(this, 4,
                (register, registerIndex) =>
                {
                    register.WithValueField(0, 32, FieldMode.Read, name: $"SCAPT{registerIndex}",
                        valueProviderCallback: _ => captureRegisters[registerIndex].ValueCaptured);
                }, stepInBytes: 4);

            Registers.CaptureControl0.DefineMany(this, 4,
                (register, registerIndex) =>
                {
                    var captureRegister = captureRegisters[registerIndex];
                    register.WithValueField(0, 7, out captureRegister.TriggerSourceGPIOPinNumber, name: $"STSEL{registerIndex}")
                        .WithReservedBits(7, 1)
                        .WithFlag(8, out captureRegister.CaptureOnHighToLowGPIOTransition, name: $"STPOL{registerIndex}")
                        .WithFlag(9, out captureRegister.Enabled, name: $"CAPTURE{registerIndex}")
                        .WithReservedBits(10, 22)
                        ;
                }, stepInBytes: 4, resetValue: 0x7F);

            Registers.Compare0.DefineMany(this, 8,
                (register, registerIndex) =>
                {
                    register.WithValueField(0, 32, name: $"SCMPR{registerIndex}",
                        // SCMPR value written is relative to the current COUNTER (systemTimer's Value).
                        writeCallback: (_, newValue) =>
                        {
                            // Ambiq HAL does a Compare delta adjustment:
                            // on HW it takes 2 clock cycles for writes to this register to be effective
                            // and the interrupt itself is delayed by 1.
                            // Hence the timer incrementation.
                            // Explicit immediate-write timing model; no synthetic counter increment.
                            compareRegisters[registerIndex].CompareValue = Value + (uint)newValue;
                        },
                        valueProviderCallback: _ => compareRegisters[registerIndex].CompareValue);
                }, stepInBytes: 4);

            Registers.Configuration.Define(this, 0x80000000)
                .WithEnumField(0, 4, out clockSelect, name: "CLKSEL", changeCallback: (_, __) => UpdateFrequency())
                .WithReservedBits(4, 4)
                .WithFlags(8, 8, name: "COMPARExEN", changeCallback: (registerIndex, _, newValue) => compareRegisters[registerIndex].Enabled = newValue)
                .WithReservedBits(16, 14)
                .WithFlag(30, out clear, name: "CLEAR", changeCallback: (_, __) => UpdateSystemTimerState())
                .WithFlag(31, out freeze, name: "FREEZE", changeCallback: (_, __) => UpdateSystemTimerState())
                ;

            Registers.InterruptClear.Define(this)
                .WithFlags(0, 8, FieldMode.Write, name: "COMPAREx",
                    writeCallback: (registerIndex, _, newValue) => { if(newValue) compareRegisters[registerIndex].InterruptStatus = false; })
                .WithFlag(8, out overflowInterruptStatus, FieldMode.WriteOneToClear, name: "OVERFLOW",
                    changeCallback: (_, __) => UpdateCaptureOverflowIRQ())
                .WithFlags(9, 4, FieldMode.Write, name: "CAPTUREx",
                    writeCallback: (registerIndex, _, newValue) => { if(newValue) captureRegisters[registerIndex].InterruptStatus = false; })
                .WithReservedBits(13, 19)
                ;

            Registers.InterruptEnable.Define(this)
                .WithFlags(0, 8, name: "COMPAREx",
                    changeCallback: (registerIndex, _, newValue) => compareRegisters[registerIndex].InterruptEnable = newValue,
                    valueProviderCallback: (registerIndex, _) => compareRegisters[registerIndex].InterruptEnable)
                .WithFlag(8, out overflowInterruptEnable, name: "OVERFLOW",
                    changeCallback: (_, __) => UpdateCaptureOverflowIRQ())
                .WithFlags(9, 4, name: "CAPTUREx",
                    changeCallback: (registerIdx, _, newValue) => captureRegisters[registerIdx].InterruptEnable = newValue,
                    valueProviderCallback: (registerIdx, _) => captureRegisters[registerIdx].InterruptEnable)
                .WithReservedBits(13, 19)
                ;

            Registers.InterruptSet.Define(this)
                .WithFlags(0, 8, FieldMode.Write, name: "COMPAREx",
                    writeCallback: (registerIndex, _, newValue) => { if(newValue) compareRegisters[registerIndex].InterruptStatus = true; })
                .WithFlag(8, out overflowInterruptStatus, FieldMode.Set, name: "OVERFLOW",
                    changeCallback: (_, __) => UpdateCaptureOverflowIRQ())
                .WithFlags(9, 4, FieldMode.Write, name: "CAPTUREx",
                    writeCallback: (registerIndex, _, newValue) => { if(newValue) captureRegisters[registerIndex].InterruptStatus = true; })
                .WithReservedBits(13, 19)
                ;

            Registers.InterruptStatus.Define(this)
                .WithFlags(0, 8, FieldMode.Read, name: "COMPAREx",
                    valueProviderCallback: (registerIndex, _) => compareRegisters[registerIndex].InterruptStatus)
                .WithFlag(8, out overflowInterruptStatus, FieldMode.Read, name: "OVERFLOW")
                .WithFlags(9, 4, FieldMode.Read, name: "CAPTUREx",
                    valueProviderCallback: (registerIdx, _) => captureRegisters[registerIdx].InterruptStatus)
                .WithReservedBits(13, 19)
                ;

            Registers.SystemTimerCount.Define(this)
                .WithValueField(0, 32, FieldMode.Read, name: "STTMR", valueProviderCallback: _ => Value)
                ;
        }

        private void HandleLimitReached()
        {
            this.Log(LogLevel.Debug, "COUNTER overflow occurred");
            overflowInterruptStatus.Value = true;
            UpdateCaptureOverflowIRQ();
        }

        private void UpdateCaptureOverflowIRQ()
        {
            var newIrqState = false;
            foreach(var captureRegister in captureRegisters)
            {
                if(captureRegister.InterruptEnable && captureRegister.InterruptStatus)
                {
                    newIrqState = true;
                    break;
                }
            }
            if(!newIrqState && overflowInterruptStatus.Value && overflowInterruptEnable.Value)
            {
                newIrqState = true;
            }

            if(IRQI.IsSet != newIrqState)
            {
                this.Log(LogLevel.Debug, "IRQI {0}", newIrqState ? "set" : "unset");
                IRQI.Set(newIrqState);
            }
        }

        private void UpdateFrequency()
        {
            var frequencySet = InvalidFrequency;
            const long khz = 1000;
            switch(clockSelect.Value)
            {
            case ClockSelectValues.NOCLK:
                this.Log(LogLevel.Debug, "CLKSEL set to NOCLK. Timer will be disabled.");
                break;
            case ClockSelectValues.HFRC_6MHZ:
                frequencySet = 6 * 1000 * khz;
                break;
            case ClockSelectValues.HFRC_375KHZ:
                frequencySet = 375 * khz;
                break;
            case ClockSelectValues.XTAL_32KHZ:
                frequencySet = 32768;
                break;
            case ClockSelectValues.XTAL_16KHZ:
                frequencySet = 16384;
                break;
            case ClockSelectValues.XTAL_1KHZ:
                frequencySet = 1024;
                break;
            case ClockSelectValues.LFRC_1KHZ:
                frequencySet = 900;
                break;
            case ClockSelectValues.CTIMER0:
            case ClockSelectValues.CTIMER1:
                this.Log(LogLevel.Warning, "Unsupported CLKSEL value: {0}", clockSelect.Value);
                break;
            default:
                this.Log(LogLevel.Error, "Invalid CLKSEL value: 0x{0:X}", (uint)clockSelect.Value);
                break;
            }

            systemTimer.Frequency = frequencySet;
            Array.ForEach(compareRegisters, register => register.Frequency = frequencySet);
            if(frequencySet != InvalidFrequency)
            {
                this.Log(LogLevel.Debug, "Updating timer's frequency to {0} KHz; CLKSEL={1} ({2})", frequencySet / khz, (uint)clockSelect.Value, clockSelect.Value);
            }
            // CLKSEL influences the timer state depending on whether the frequency is valid or not.
            UpdateSystemTimerState();
        }

        private void UpdateSystemTimerState()
        {
            systemTimer.Enabled = !freeze.Value && !clear.Value && systemTimer.Frequency != InvalidFrequency;
            if(clear.Value)
            {
                systemTimer.ResetValue();
            }
            Array.ForEach(compareRegisters, register => register.UpdateState());
        }

        private IFlagRegisterField clear;
        private IEnumRegisterField<ClockSelectValues> clockSelect;
        private IFlagRegisterField freeze;
        private IFlagRegisterField overflowInterruptEnable;
        private IFlagRegisterField overflowInterruptStatus;

        private readonly CaptureRegister[] captureRegisters = new CaptureRegister[CaptureRegistersCount];
        private readonly CompareRegister[] compareRegisters = new CompareRegister[CompareRegistersCount];
        private readonly GPIO[] interruptOutputs = new GPIO[InterruptOutputsCount];
        private readonly LimitTimer systemTimer;

        private const uint CompareRegistersCount = 8;
        private const uint CaptureRegistersCount = 4;
        private const uint InterruptOutputsCount = 9;
        // It's used for CLKSEL options which stop the timer. 0 can't be set as the timer's frequency, hence 1.
        private const ulong InvalidFrequency = 1;

        private class CaptureRegister
        {
            public CaptureRegister(BlackwallStimerEngine owner, int index)
            {
                this.owner = owner;
                var nameSuffix = (char)('A' + index);
                name = $"CAPTURE_{nameSuffix}";
            }

            public void OnGPIO(int number, bool high)
            {
                if(Enabled.Value
                        && (int)TriggerSourceGPIOPinNumber.Value == number
                        // The 'value' is 'true' here if the opposite (low to high) transition has just occurred.
                        && CaptureOnHighToLowGPIOTransition.Value != high)
                {
                    ValueCaptured = owner.Value;
                    InterruptStatus = true;
                    owner.Log(LogLevel.Debug, "{0}: Register set with value: 0x{1:X}", name, ValueCaptured);
                }
            }

            public void Reset()
            {
                interruptEnable = false;
                interruptStatus = false;
                ValueCaptured = 0;
            }

            public bool InterruptEnable
            {
                get => interruptEnable;
                set
                {
                    owner.Log(LogLevel.Noisy, "{0}: Setting Interrupt Enable to: {1}", name, value);
                    interruptEnable = value;
                    owner.UpdateCaptureOverflowIRQ();
                }
            }

            public bool InterruptStatus
            {
                get => interruptStatus;
                set
                {
                    owner.Log(LogLevel.Noisy, "{0}: Setting Interrupt Status to: {1}", name, value);
                    interruptStatus = value;
                    owner.UpdateCaptureOverflowIRQ();
                }
            }

            public IFlagRegisterField CaptureOnHighToLowGPIOTransition;
            public IFlagRegisterField Enabled;
            public IValueRegisterField TriggerSourceGPIOPinNumber;
            public uint ValueCaptured;

            private bool interruptEnable;
            private bool interruptStatus;

            private readonly string name;
            private readonly BlackwallStimerEngine owner;
        }

        private class CompareRegister
        {
            public CompareRegister(BlackwallStimerEngine owner, int index, GPIO irq, LimitTimer systemTimer)
            {
                this.irq = irq;
                this.owner = owner;
                this.systemTimer = systemTimer;
                var nameSuffix = (char)('A' + index);
                name = $"COMPARE_{nameSuffix}";

                innerTimer = new ComparingTimer(owner.machine.ClockSource, owner.Frequency, owner, name, direction: Direction.Ascending, limit: 0x100000000UL,
                        enabled: false, workMode: WorkMode.Periodic, eventEnabled: true, compare: 0, divider: 1);
                innerTimer.CompareReached += () =>
                {
                    owner.Log(LogLevel.Debug, "{0}: Compare value (0x{1:X}) reached", name, innerTimer.Compare);
                    InterruptStatus = true;
                };
            }

            public void Reset()
            {
                enabled = false;
                innerTimer.Reset();
                interruptEnable = false;
                interruptStatus = false;
                irq.Unset();
            }

            public void UpdateState()
            {
                if(enabled && systemTimer.Enabled)
                {
                    innerTimer.Value = owner.Value;
                    innerTimer.Enabled = true;
                }
                else
                {
                    innerTimer.Enabled = false;
                }
            }

            public uint CompareValue
            {
                get => (uint)innerTimer.Compare;
                set
                {
                    owner.Log(LogLevel.Noisy, "{0}: Setting compare value to: 0x{1:X}", name, value);
                    innerTimer.Compare = value;
                }
            }

            public bool Enabled
            {
                get => enabled;
                set
                {
                    owner.Log(LogLevel.Noisy, "{0}: Setting Enabled to: {1}", name, value);
                    enabled = value;
                    UpdateState();
                }
            }

            public ulong Frequency
            {
                get => innerTimer.Frequency;
                set => innerTimer.Frequency = value;
            }

            public bool InterruptEnable
            {
                get => interruptEnable;
                set
                {
                    owner.Log(LogLevel.Noisy, "{0}: Setting interrupt enable to: {1}", name, value);
                    interruptEnable = value;
                    UpdateIRQ();
                }
            }

            public bool InterruptStatus
            {
                get => interruptStatus;
                set
                {
                    owner.Log(LogLevel.Noisy, "{0}: Setting interrupt status to: {1}", name, value);
                    interruptStatus = value;
                    UpdateIRQ();
                }
            }

            private void UpdateIRQ()
            {
                var newIrqState = interruptEnable && interruptStatus;
                if(irq.IsSet != newIrqState)
                {
                    owner.Log(LogLevel.Debug, "{0}: {1} IRQ", name, newIrqState ? "Setting" : "Clearing");
                    irq.Set(newIrqState);
                }
            }

            private bool enabled;
            private bool interruptEnable;
            private bool interruptStatus;

            private readonly ComparingTimer innerTimer;
            private readonly GPIO irq;
            private readonly string name;
            private readonly BlackwallStimerEngine owner;
            private readonly LimitTimer systemTimer;
        }

        private enum ClockSelectValues
        {
            NOCLK,
            HFRC_6MHZ,
            HFRC_375KHZ,
            XTAL_32KHZ,
            XTAL_16KHZ,
            XTAL_1KHZ,
            LFRC_1KHZ,
            CTIMER0,
            CTIMER1,
        }

        private enum Registers : long
        {
            Configuration = 0x0,
            SystemTimerCount = 0x4,
            CaptureControl0 = 0x10,
            CaptureControl1 = 0x14,
            CaptureControl2 = 0x18,
            CaptureControl3 = 0x1C,
            Compare0 = 0x20,
            Compare1 = 0x24,
            Compare2 = 0x28,
            Compare3 = 0x2C,
            Compare4 = 0x30,
            Compare5 = 0x34,
            Compare6 = 0x38,
            Compare7 = 0x3C,
            Capture0 = 0x40,
            Capture1 = 0x44,
            Capture2 = 0x48,
            Capture3 = 0x4C,
            SystemTimerNVRAM0 = 0x50,
            SystemTimerNVRAM1 = 0x54,
            SystemTimerNVRAM2 = 0x58,
            InterruptEnable = 0x100,
            InterruptStatus = 0x104,
            InterruptClear = 0x108,
            InterruptSet = 0x10C,
        }
    }
}
namespace Antmicro.Renode.Peripherals.Miscellaneous
{
    using System;
    using Antmicro.Renode.Core;
    using Antmicro.Renode.Peripherals.Timers;
    // Digital engine with declared nominal input clocks and immediate relative compare writes.
    public sealed class BlackwallStimerClockCounter : IBlackwallStimer
    {
        public BlackwallStimerClockCounter(IMachine machine,string profile)
        {
            if(profile!="nominal-source-clocks")throw new ArgumentException("Explicit nominal STIMER clock profile required");
            engine=new BlackwallStimerEngine(machine);Reset();
        }
        public bool Owns(ulong a)=>a==0x40008800 || a==0x40008804 || (a>=0x40008820 && a<=0x4000883c && (a&3)==0) || a==0x40008900 || a==0x40008904 || a==0x40008908 || a==0x4000890c;
        public bool TryRead(ulong address,out uint value)
        {
            value=0;
            if(!Owns(address) || address==0x40008908 || address==0x4000890c)return false;
            value=engine.ReadDoubleWord((long)(address-0x40008800));Reads++;return true;
        }
        public bool TryWrite(ulong address,uint value)
        {
            if(!Owns(address))return false;
            if(address==0x40008800)
            {
                if((value&~0xc000ff0fu)!=0 || (value&15)>6)return false;
                engine.WriteDoubleWord(0,value);
            }
            else if(address==0x40008804)
            {
                if((Config&0x80000000u)==0 || (Config&0x40000000u)!=0)return false;
                engine.LoadCounter(value);
            }
            else if(address>=0x40008900)
            {
                if((value&~0x1fffu)!=0 || (address==0x40008904 && value!=0))return false;
                engine.WriteDoubleWord(address==0x40008904 ? 0x108 : (long)(address-0x40008800),address==0x40008904 ? 0x1fffu : value);
            }
            else engine.WriteDoubleWord((long)(address-0x40008800),value);
            Writes++;return true;
        }
        public void Reset() {engine.Reset();Reads=Writes=0;}
        public uint Config=>engine.ReadDoubleWord(0);
        public uint Counter=>engine.Value;
        public ulong Frequency=>(Config&15)==0 ? 0 : engine.Frequency;
        public uint Enable=>engine.ReadDoubleWord(0x100);
        public uint Status=>engine.ReadDoubleWord(0x104);
        public bool Pending=>(Enable&Status)!=0;
        public int Reads {get;private set;}public int Writes {get;private set;}
        public GPIO IRQA=>engine.IRQA;public GPIO IRQB=>engine.IRQB;public GPIO IRQC=>engine.IRQC;
        public GPIO IRQD=>engine.IRQD;public GPIO IRQE=>engine.IRQE;public GPIO IRQF=>engine.IRQF;
        public GPIO IRQG=>engine.IRQG;public GPIO IRQH=>engine.IRQH;public GPIO IRQI=>engine.IRQI;
        private readonly BlackwallStimerEngine engine;
    }
}

namespace Antmicro.Renode.Peripherals.Miscellaneous
{
    // MSPI1 field storage only. Does not generate a clock or implement a bus engine.
    public sealed class BlackwallMspi1ClockStorage : IBlackwallMspi1Clock
    {
        public BlackwallMspi1ClockStorage(string profile)
        {
            if(profile!="source-reset-storage") throw new System.ArgumentException("Explicit MSPI1 clock profile required");
            Reset();
        }
        public void Reset() { Value=0xa4214; Reads=Writes=0; }
        public uint Read() { Reads++; return Value; }
        public bool TryWrite(uint value)
        {
            // Unselected modules and reserved bits must retain their source reset values.
            var selection=(value>>6)&15;
            if((value&~0x3e0u)!=(0xa4214u&~0x3e0u) || (selection!=7 && selection!=8)) return false;
            Value=value; Writes++; return true;
        }
        public uint Value { get; private set; }
        public uint Reads { get; private set; }
        public uint Writes { get; private set; }
        public bool Enabled => (Value&0x20)!=0;
        public uint Selection => (Value>>6)&15;
    }
}

namespace Antmicro.Renode.Peripherals.Miscellaneous
{
    // Source-reset configuration storage with optional software interrupt registers; transfer/reset engines are absent.
    public sealed class BlackwallMspi1ConfigStorage : IBlackwallMspi1Config
    {
        public BlackwallMspi1ConfigStorage(string profile, bool commandQueueInit=false, BlackwallMspi1XipGuard xipGuard=null, BlackwallMspi1Interrupts interrupts=null)
        {
            if(profile!="source-reset-config")throw new System.ArgumentException("Explicit MSPI1 config profile required");
            CommandQueueInit=commandQueueInit;XipGuard=xipGuard;Interrupts=interrupts;Reset();
        }
        public bool Owns(ulong address) => address>=0x40061000 && address<0x40062000;
        public void Reset()
        {
            values.Clear();foreach(var spec in Definitions)values.Add(spec.Offset,spec.Reset);
            cqValues.Clear();foreach(var offset in CqOffsets)cqValues.Add(offset,0);
            Reads=Writes=CqReads=CqWrites=0;
            if(XipGuard!=null)XipGuard.Reset();
            if(Interrupts!=null)Interrupts.Reset();
        }
        public bool TryRead(ulong address,bool ready,out uint value)
        {
            value=0;if(!ready || !Owns(address))return false;
            var offset=(uint)(address-0x40061000);
            if(Interrupts!=null && BlackwallMspi1Interrupts.Owns(offset))return Interrupts.TryRead(offset,out value);
            if(CommandQueueInit && cqValues.ContainsKey(offset))
            {
                // Full CQFLAGS contains hardware inputs that this disabled model does not know.
                if(offset==0x2b0)return false;
                value=cqValues[offset];CqReads++;return true;
            }
            if(!values.TryGetValue(offset,out value))return false;
            Reads++;return true;
        }
        public bool TryWrite(ulong address,uint value,bool ready)
        {
            if(!ready || !Owns(address))return false;
            var offset=(uint)(address-0x40061000);
            if(Interrupts!=null && BlackwallMspi1Interrupts.Owns(offset))return Interrupts.TryWrite(offset,value);
            if(CommandQueueInit && (cqValues.ContainsKey(offset) || offset==0x2b4))return TryWriteCq(offset,value);
            Spec selected=null;foreach(var spec in Definitions)if(spec.Offset==offset){selected=spec;break;}
            if(selected==null || (value&~selected.Mask)!=0)return false;
            if(offset==0x30 && (value&0xe0000000u)!=0xc0000000u)return false;
            if(offset==0x100 && (value&1)!=0)return false;
            if(offset==0x9c && (value&0x80000000u)!=0)return false;
            if(offset==0x80 && XipGuard!=null && XipGuard.Enabled && value!=values[offset])return false;
            if(offset==0x90)
            {
                if((value&1)!=0)
                {
                    if(XipGuard==null || (value&~1u)!=(values[offset]&~1u) || !XipGuard.TryEnable(values[0x80]))return false;
                }
                else if(XipGuard!=null)XipGuard.Disable();
            }
            values[offset]=value;Writes++;return true;
        }
        public uint Reads { get; private set; }
        public uint Writes { get; private set; }
        public bool CommandQueueInit { get; }
        public BlackwallMspi1XipGuard XipGuard { get; }
        public BlackwallMspi1Interrupts Interrupts { get; }
        public uint CqReads { get; private set; }
        public uint CqWrites { get; private set; }
        // CQFLAGS entry is software flags only, for host diagnostics; guest read is blocked.
        public System.Collections.Generic.IReadOnlyDictionary<uint,uint> CqValues => cqValues;
        private bool TryWriteCq(uint offset,uint value)
        {
            switch(offset)
            {
            case 0x2a0:if((value&~2u)!=0)return false;break; // Priority only; never enable.
            case 0x2a8:if((value&3)!=0)return false;break;
            case 0x2ac:case 0x2b0:return false; // Status/flags are not writable storage.
            case 0x2b8:if((value&~0xffffu)!=0)return false;break;
            case 0x2c0:case 0x2c4:if(value>255)return false;break;
            case 0x2b4:
                var set=value&255u;var toggle=(value>>8)&255u;var clear=(value>>16)&255u;
                if((value&0xff000000u)!=0 || (toggle&(set|clear))!=0)return false;
                cqValues[0x2b0]=((cqValues[0x2b0]&~clear)^toggle)|set;
                CqWrites++;return true;
            default:return false;
            }
            cqValues[offset]=value;CqWrites++;return true;
        }
        public System.Collections.Generic.IReadOnlyDictionary<uint,uint> Values => values;
        private readonly System.Collections.Generic.Dictionary<uint,uint> values=new System.Collections.Generic.Dictionary<uint,uint>();
        private readonly System.Collections.Generic.Dictionary<uint,uint> cqValues=new System.Collections.Generic.Dictionary<uint,uint>();
        private static readonly uint[] CqOffsets={0x2a0,0x2a8,0x2ac,0x2b0,0x2b8,0x2c0,0x2c4};
        private sealed class Spec
        {
            public Spec(uint offset,uint reset,uint mask){Offset=offset;Reset=reset;Mask=mask;}
            public readonly uint Offset,Reset,Mask;
        }
        private static readonly Spec[] Definitions=new Spec[]
        {
            new Spec(0x4u,0x0u,0xfu), // CTRL1
            new Spec(0x8u,0x0u,0xffffffffu), // ADDR
            new Spec(0xcu,0x0u,0xffffu), // INSTR
            new Spec(0x20u,0x0u,0x3f3fu), // THRESHOLD
            new Spec(0x30u,0xc00000f0u,0xe00000f1u), // MSPICFG
            new Spec(0x44u,0x0u,0xc007ffffu), // PADOUTEN
            new Spec(0x48u,0x0u,0x7ffffu), // PADOVEREN
            new Spec(0x4cu,0x0u,0x7ffffu), // PADOVER
            new Spec(0x80u,0x0u,0x1fff001fu), // DEV0AXI
            new Spec(0x84u,0x20001u,0xffffffffu), // DEV0CFG
            new Spec(0x88u,0x0u,0xffffffffu), // DEV0DDR
            new Spec(0x8cu,0x8200u,0x6007ffbfu), // DEV0CFG1
            new Spec(0x90u,0x0u,0x3fffffdu), // DEV0XIP
            new Spec(0x94u,0xb0006u,0xffffffffu), // DEV0INSTR
            new Spec(0x98u,0x0u,0xffffu), // DEV0BOUNDARY
            new Spec(0x9cu,0x0u,0x9fff1fffu), // DEV0SCRAMBLING
            new Spec(0xa0u,0x900au,0x20ffffu), // DEV0XIPMISC
            new Spec(0xa4u,0x219u,0x7ffu), // DEV0XIPCPURQ
            new Spec(0xa8u,0x0u,0x1010101u), // DEV0DDRDLYEXT
            new Spec(0x100u,0x0u,0x6003fu), // DMACFG
            new Spec(0x108u,0x0u,0xffffffffu), // DMATARGADDR
            new Spec(0x10cu,0x0u,0xffffffffu), // DMADEVADDR
            new Spec(0x110u,0x0u,0xffffffu), // DMATOTCOUNT
            new Spec(0x114u,0x20u,0xffu), // DMABCOUNT
            new Spec(0x118u,0x808u,0x1f1fu), // DMATHRESH
        };
    }
    public sealed class BlackwallMspi1Interrupts : Antmicro.Renode.Peripherals.IPeripheral
    {
        public BlackwallMspi1Interrupts(string profile)
        {
            if(profile!="source-reset")throw new System.ArgumentException("Explicit MSPI1 interrupt profile required");
            IRQ=new Antmicro.Renode.Core.GPIO();Reset();
        }
        public void Reset() { Enable=Status=Reads=Writes=0;IRQ.Unset(); }
        public static bool Owns(uint offset) => offset>=0x200 && offset<=0x20c && (offset&3)==0;
        public bool TryRead(uint offset,out uint value)
        {
            value=0;if(offset==0x200)value=Enable;else if(offset==0x204)value=Status;else return false;
            Reads++;return true;
        }
        public bool TryWrite(uint offset,uint value)
        {
            if((value&~0x3fffu)!=0)return false;
            switch(offset)
            {
            case 0x200:Enable=value;break;
            case 0x208:Status&=~value;break;
            case 0x20c:Status|=value;break;
            default:return false;
            }
            Writes++;IRQ.Set((Enable&Status)!=0);return true;
        }
        public uint Enable { get; private set; }
        public uint Status { get; private set; }
        public uint Reads { get; private set; }
        public uint Writes { get; private set; }
        public Antmicro.Renode.Core.GPIO IRQ { get; }
    }
    // Covers the entire MSPI1 module window. All bytes, including the unused half, remain unknown.
    // Enabling control never supplies data or permits execution.
    public sealed class BlackwallMspi1XipGuard : BlackwallStrictMMIO
    {
        public BlackwallMspi1XipGuard(BlackwallPeripheralPower power, IBlackwallMspi1Clock clock)
            : base(0x4000000,0x80000000)
        {
            if(power==null || power.Mask!=0x8000 || clock==null)throw new System.ArgumentException("MSPI1 XIP guard requires matching power and clock");
            this.power=power;this.clock=clock;Reset();
        }
        public override void Reset() { base.Reset();Enabled=false;EnableRequests=Transitions=0; }
        public bool TryEnable(uint axi)
        {
            if(axi!=0x19 || power.Phase!="on" || !clock.Enabled || (clock.Selection!=7 && clock.Selection!=8))return false;
            EnableRequests++;if(!Enabled){Enabled=true;Transitions++;}return true;
        }
        public void Disable() { if(Enabled){Enabled=false;Transitions++;} }
        public bool Enabled { get; private set; }
        public uint EnableRequests { get; private set; }
        public uint Transitions { get; private set; }
        public ulong ApertureBase => 0x80000000;
        public ulong ApertureLength => 0x2000000;
        private readonly BlackwallPeripheralPower power;
        private readonly IBlackwallMspi1Clock clock;
    }
}

//
// Copyright (c) 2010-2026 Antmicro
//
// This file is licensed under the MIT License.
// Full license text is available in 'licenses/MIT.txt'.
//
namespace Antmicro.Renode.Peripherals.Timers
{
using System;
using System.Collections.Generic;
using System.Collections.ObjectModel;
using System.Linq;

using Antmicro.Renode.Core;
using Antmicro.Renode.Core.Structure.Registers;
using Antmicro.Renode.Logging;
using Antmicro.Renode.Time;

    public class BlackwallApolloTimerEngine : BasicDoubleWordPeripheral, INumberedGPIOOutput, IKnownSize
    {
        public BlackwallApolloTimerEngine(IMachine machine) : base(machine)
        {
            var innerConnections = new Dictionary<int, IGPIO>();
            internalTimers = new InternalTimer[TimersCount];
            for(var i = 0; i < TimersCount; ++i)
            {
                internalTimers[i] = new InternalTimer(this, machine.ClockSource, i);
                internalTimers[i].OnCompare += UpdateInterrupts;
                innerConnections[i] = new GPIO();
            }

            padOutput = new IEnumRegisterField<PadOutput>[OutputConfigRegisters * OutputConfigFieldsPerRegister];
            timerEnabled = new IFlagRegisterField[TimersCount];
            functionSelect = new IEnumRegisterField<FunctionSelect>[TimersCount];
            triggerMode = new IEnumRegisterField<TriggerMode>[TimersCount];
            triggerSource = new IEnumRegisterField<TriggerSource>[TimersCount];

            Connections = new ReadOnlyDictionary<int, IGPIO>(innerConnections);

            DefineRegisters();
            Reset();
        }

        public override void Reset()
        {
            base.Reset();
            for(var i = 0; i < TimersCount; ++i)
            {
                internalTimers[i].Reset();
                Connections[i].Unset();
            }
        }

        public IReadOnlyDictionary<int, IGPIO> Connections { get; }

        public long Size => 0x800;

        private ulong GetFrequencyAndDivider(ClockSelect clockSelect, out uint divider)
        {
            divider = 1;
            var frequency = 1UL;

            switch(clockSelect)
            {
            case (ClockSelect)0: // Internal inactive reset clock; not exposed as an enabled adapter profile.
                frequency = HFRCFrequency;
                divider = 4;
                break;
            case ClockSelect.HFRCDiv16:
                frequency = HFRCFrequency;
                divider = 16;
                break;
            case ClockSelect.HFRCDiv64:
                frequency = HFRCFrequency;
                divider = 64;
                break;
            case ClockSelect.HFRCDiv256:
                frequency = HFRCFrequency;
                divider = 256;
                break;
            case ClockSelect.HFRCDiv1024:
                frequency = HFRCFrequency;
                divider = 1024;
                break;
            case ClockSelect.HFRCDiv4K:
                frequency = HFRCFrequency;
                divider = 4096;
                break;
            case ClockSelect.LFRC:
                frequency = LFRCFrequency;
                break;
            case ClockSelect.LFRCDiv2:
                frequency = LFRCFrequency;
                divider = 2;
                break;
            case ClockSelect.LFRCDiv32:
                frequency = LFRCFrequency;
                divider = 32;
                break;
            case ClockSelect.LFRCDiv1K:
                frequency = LFRCFrequency;
                divider = 1024;
                break;
            case ClockSelect.XT:
                frequency = XTFrequency;
                break;
            case ClockSelect.XTDiv2:
                frequency = XTFrequency;
                divider = 2;
                break;
            case ClockSelect.XTDiv4:
                frequency = XTFrequency;
                divider = 4;
                break;
            case ClockSelect.XTDiv8:
                frequency = XTFrequency;
                divider = 8;
                break;
            case ClockSelect.XTDiv16:
                frequency = XTFrequency;
                divider = 16;
                break;
            case ClockSelect.XTDiv32:
                frequency = XTFrequency;
                divider = 32;
                break;
            case ClockSelect.XTDiv128:
                frequency = XTFrequency;
                divider = 128;
                break;
            case ClockSelect.RTC_100HZ:
                frequency = 100;
                break;
            default:
                this.Log(LogLevel.Warning, "{0} is not supported; set default frequency of 1Hz", clockSelect);
                break;
            }
            return frequency;
        }

        private void UpdateTimerActiveStatus()
        {
            for(var i = 0; i < TimersCount; ++i)
            {
                internalTimers[i].Enabled = timerEnabled[i].Value && globalTimerEnabled[i].Value;
            }
        }

        private void UpdateInterrupts()
        {
            for(var i = 0; i < TimersCount; ++i)
            {
                var interrupt = false;
                interrupt |= internalTimers[i].Compare0Event && internalTimers[i].Compare0Interrupt;
                interrupt |= internalTimers[i].Compare1Event && internalTimers[i].Compare1Interrupt;

                if(Connections[i].IsSet != interrupt)
                {
                    this.NoisyLog("Changing Interrupt{0} from {1} to {2}", i, Connections[i].IsSet, interrupt);
                }

                Connections[i].Set(interrupt);
            }
        }

        private void DefineRegisters()
        {
            Registers.Control.Define(this)
                .WithReservedBits(0, 31)
                .WithFlag(31, FieldMode.WriteOneToClear, name: "RESET",
                    writeCallback: (_, value) => { if(value) Reset(); })
            ;

            Registers.Status.Define(this)
                .WithValueField(0, 16, FieldMode.Read, name: "ACTIVE",
                    valueProviderCallback: _ => (uint)internalTimers.Count(timer => timer.Enabled))
                .WithValueField(16, 5, FieldMode.Read, name: "NTIMERS",
                    valueProviderCallback: _ => TimersCount)
                .WithReservedBits(21, 11)
            ;

            Registers.GlobalEnable.Define(this, 0xffff)
                .WithFlags(0, 16, out globalTimerEnabled, name: "ENB")
                .WithChangeCallback((_, __) => UpdateTimerActiveStatus())
            ;
            {
                var interruptEnable = Registers.InterruptEnable.Define(this)
                    .WithWriteCallback((_, __) => UpdateInterrupts());
                var interruptStatus = Registers.InterruptStatus.Define(this)
                    .WithWriteCallback((_, __) => UpdateInterrupts());
                var interruptClear = Registers.InterruptClear.Define(this)
                    .WithWriteCallback((_, __) => UpdateInterrupts());
                var interruptSet = Registers.InterruptSet.Define(this)
                    .WithWriteCallback((_, __) => UpdateInterrupts());

                for(var i = 0; i < TimersCount; ++i)
                {
                    var index = i;

                    interruptEnable
                        .WithFlag(2 * index, name: $"TMR{index}0INT",
                            valueProviderCallback: _ => internalTimers[index].Compare0Interrupt,
                            writeCallback: (_, value) => internalTimers[index].Compare0Interrupt = value)
                        .WithFlag(2 * index + 1, name: $"TMR{index}1INT",
                            valueProviderCallback: _ => internalTimers[index].Compare1Interrupt,
                            writeCallback: (_, value) => internalTimers[index].Compare1Interrupt = value)
                    ;

                    interruptStatus
                        .WithFlag(2 * index, name: $"TMR{index}0INTSTAT",
                            valueProviderCallback: _ => internalTimers[index].Compare0Event,
                            writeCallback: (_, value) => internalTimers[index].Compare0Event = value)
                        .WithFlag(2 * index + 1, name: $"TMR{index}1INTSTAT",
                            valueProviderCallback: _ => internalTimers[index].Compare1Event,
                            writeCallback: (_, value) => internalTimers[index].Compare1Event = value)
                    ;

                    interruptClear
                        .WithFlag(2 * index, name: $"TMR{index}0INTCLR",
                            valueProviderCallback: _ => internalTimers[index].Compare0Event,
                            writeCallback: (_, value) => { if(value) internalTimers[index].Compare0Event = false; })
                        .WithFlag(2 * index + 1, name: $"TMR{index}1INTCLR",
                            valueProviderCallback: _ => internalTimers[index].Compare1Event,
                            writeCallback: (_, value) => { if(value) internalTimers[index].Compare1Event = false; })
                    ;

                    interruptSet
                        .WithFlag(2 * index, name: $"TMR{index}0INTSET",
                            valueProviderCallback: _ => internalTimers[index].Compare0Event,
                            writeCallback: (_, value) => { if(value) internalTimers[index].Compare0Event = true; })
                        .WithFlag(2 * index + 1, name: $"TMR{index}1INTSET",
                            valueProviderCallback: _ => internalTimers[index].Compare1Event,
                            writeCallback: (_, value) => { if(value) internalTimers[index].Compare1Event = true; })
                    ;
                }
            }

            Registers.OutputConfig0.DefineMany(this, OutputConfigRegisters, (register, index) =>
            {
                register
                    .WithEnumField(0, 6, out padOutput[index * 4], name: $"OUTCFG{index * 4}")
                    .WithReservedBits(6, 2)
                    .WithEnumField(8, 6, out padOutput[index * 4 + 1], name: $"OUTCFG{index * 4 + 1}")
                    .WithReservedBits(14, 2)
                    .WithEnumField(16, 6, out padOutput[index * 4 + 2], name: $"OUTCFG{index * 4 + 2}")
                    .WithReservedBits(22, 2)
                    .WithEnumField(24, 6, out padOutput[index * 4 + 3], name: $"OUTCFG{index * 4 + 3}")
                    .WithReservedBits(30, 2)
                ;
            });

            Registers.Timer0Control.DefineMany(this, TimersCount, (register, index) =>
            {
                register
                    .WithFlag(0, out timerEnabled[index], name: $"TMR{index}EN",
                        writeCallback: (_, value) =>
                        {
                            UpdateTimerActiveStatus();
                        })
                    .WithFlag(1, FieldMode.WriteOneToClear, name: $"TMR{index}CLR",
                        writeCallback: (_, value) => { if(value) internalTimers[index].Reset(); })
                    .WithTaggedFlag($"TMR{index}POL0", 2)
                    .WithTaggedFlag($"TMR{index}POL1", 3)
                    .WithEnumField(4, 4, out functionSelect[index], name: $"TMR{index}FN",
                        writeCallback: (_, value) =>
                        {
                            switch(value)
                            {
                            case FunctionSelect.Edge: // Adapter restricts primary comparator to UINT32_MAX.
                            case FunctionSelect.Continous:
                                internalTimers[index].OneShot = false;
                                break;
                            case FunctionSelect.Upcount:
                                internalTimers[index].OneShot = true;
                                break;
                            default:
                                this.Log(LogLevel.Error, "Timer{0}: {1} function mode is not supported", index, value);
                                break;
                            }
                        })
                    .WithEnumField<DoubleWordRegister, ClockSelect>(8, 9, name: $"TMR{index}CLK",
                        changeCallback: (_, newValue) =>
                        {
                            var frequency = GetFrequencyAndDivider(newValue, out var divider);
                            internalTimers[index].Frequency = frequency;
                            internalTimers[index].Divider = divider;
                        })
                    .WithEnumField(17, 2, out triggerMode[index], name: $"TMR{index}TMODE")
                    .WithReservedBits(19, 5)
                    .WithTag($"TMR{index}LMT", 24, 8)
                ;
            }, stepInBytes: TimerStructureSize);

            Registers.Timer0.DefineMany(this, TimersCount, (register, index) =>
            {
                register
                    .WithValueField(0, 32, name: $"TIMER{index}",
                        valueProviderCallback: _ =>
                        {
                            if(machine.SystemBus.TryGetCurrentCPU(out var cpu))
                            {
                                cpu.SyncTime();
                            }
                            return (uint)internalTimers[index].Value;
                        },
                        writeCallback: (_, value) => internalTimers[index].Value = (ulong)value)
                ;
            }, stepInBytes: TimerStructureSize);

            Registers.Timer0Compare0.DefineMany(this, TimersCount, (register, index) =>
            {
                register
                    .WithValueField(0, 32, name: $"TMR{index}CMP0",
                        valueProviderCallback: _ => (uint)internalTimers[index].Compare0,
                        writeCallback: (_, value) => internalTimers[index].Compare0 = (ulong)value)
                ;
            }, stepInBytes: TimerStructureSize);

            Registers.Timer0Compare1.DefineMany(this, TimersCount, (register, index) =>
            {
                register
                    .WithValueField(0, 32, name: $"TMR{index}CMP1",
                        valueProviderCallback: _ => (uint)internalTimers[index].Compare1,
                        writeCallback: (_, value) => internalTimers[index].Compare1 = (ulong)value)
                ;
            }, stepInBytes: TimerStructureSize);

            Registers.Timer0Mode.DefineMany(this, TimersCount, (register, index) =>
            {
                register
                    .WithReservedBits(0, 8)
                    .WithEnumField(8, 9, out triggerSource[index], name: $"TMR{index}TRIGSEL")
                    .WithReservedBits(17, 15)
                ;
            }, stepInBytes: TimerStructureSize);
        }

        private IFlagRegisterField[] globalTimerEnabled;

        private readonly IFlagRegisterField[] timerEnabled;

        private readonly IEnumRegisterField<PadOutput>[] padOutput;

        private readonly IEnumRegisterField<FunctionSelect>[] functionSelect;
        private readonly IEnumRegisterField<TriggerMode>[] triggerMode;
        private readonly IEnumRegisterField<TriggerSource>[] triggerSource;

        private readonly InternalTimer[] internalTimers;

        private const int TimerStructureSize = 0x20;
        private const int TimersCount = 16;
        private const long HFRCFrequency = 96000000;
        private const long LFRCFrequency = 900;
        private const long XTFrequency = 32768;
        private const int OutputConfigRegisters = 32;
        private const int OutputConfigFieldsPerRegister = 4;

        private class InternalTimer
        {
            public InternalTimer(IPeripheral parent, IClockSource clockSource, int index)
            {
                compare0Timer = new ComparingTimer(clockSource, 1, parent, $"timer{index}cmp0", limit: 0x100000000UL, compare: 0xFFFFFFFF, enabled: false, eventEnabled: true);
                compare1Timer = new ComparingTimer(clockSource, 1, parent, $"timer{index}cmp1", limit: 0x100000000UL, compare: 0xFFFFFFFF, enabled: false, eventEnabled: true);

                compare0Timer.CompareReached += () =>
                {
                    Compare0Event = true;
                    CompareReached();
                };
                compare1Timer.CompareReached += () =>
                {
                    Compare1Event = true;
                    CompareReached();
                };
            }

            public void Reset()
            {
                Enabled = false;
                Value = 0;Compare0 = Compare1 = 0;
                Compare0Interrupt = Compare1Interrupt = false;OneShot = false;
                Compare0Event = false;
                Compare1Event = false;
            }

            public bool Enabled
            {
                get => compare0Timer.Enabled;
                set
                {
                    if(Enabled == value)
                    {
                        return;
                    }

                    compare0Timer.Enabled = value;
                    compare1Timer.Enabled = value;
                }
            }

            public bool OneShot { get; set; }

            public ulong Value
            {
                get => compare0Timer.Value;
                set
                {
                    compare0Timer.Value = value;
                    compare1Timer.Value = value;
                }
            }

            public ulong Frequency
            {
                get => compare0Timer.Frequency;
                set
                {
                    compare0Timer.Frequency = value;
                    compare1Timer.Frequency = value;
                }
            }

            public ulong Divider
            {
                get => compare0Timer.Divider;
                set
                {
                    compare0Timer.Divider = value;
                    compare1Timer.Divider = value;
                }
            }

            public ulong Compare0
            {
                get => compare0Timer.Compare;
                set => compare0Timer.Compare = value;
            }

            public ulong Compare1
            {
                get => compare1Timer.Compare;
                set => compare1Timer.Compare = value;
            }

            public bool Compare0Event { get; set; }

            public bool Compare1Event { get; set; }

            public bool Compare0Interrupt
            {
                get => compare0Interrupt;
                set => compare0Interrupt = value;
            }

            public bool Compare1Interrupt
            {
                get => compare1Interrupt;
                set => compare1Interrupt = value;
            }

            public Action OnCompare;

            private void CompareReached()
            {
                OnCompare?.Invoke();

                if(OneShot)
                {
                    Value = 0;
                }
            }

            private bool compare0Interrupt,compare1Interrupt;
            private readonly ComparingTimer compare0Timer;
            private readonly ComparingTimer compare1Timer;
        }

        private enum TriggerSource
        {
            Timer0Output0 = 0x00,  // Trigger source is TIMER 0 Output 0
            Timer0Output1 = 0x01,  // Trigger source is TIMER 0 Output 1
            Timer1Output0 = 0x02,  // Trigger source is TIMER 1 Output 0
            Timer1Output1 = 0x03,  // Trigger source is TIMER 1 Output 1
            Timer2Output0 = 0x04,  // Trigger source is TIMER 2 Output 0
            Timer2Output1 = 0x05,  // Trigger source is TIMER 2 Output 1
            Timer3Output0 = 0x06,  // Trigger source is TIMER 3 Output 0
            Timer3Output1 = 0x07,  // Trigger source is TIMER 3 Output 1
            Timer4Output0 = 0x08,  // Trigger source is TIMER 4 Output 0
            Timer4Output1 = 0x09,  // Trigger source is TIMER 4 Output 1
            Timer5Output0 = 0x0A,  // Trigger source is TIMER 5 Output 0
            Timer5Output1 = 0x0B,  // Trigger source is TIMER 5 Output 1
            Timer6Output0 = 0x0C,  // Trigger source is TIMER 6 Output 0
            Timer6Output1 = 0x0D,  // Trigger source is TIMER 6 Output 1
            Timer7Output0 = 0x0E,  // Trigger source is TIMER 7 Output 0
            Timer7Output1 = 0x0F,  // Trigger source is TIMER 7 Output 1
            Timer8Output0 = 0x10,  // Trigger source is TIMER 8 Output 0
            Timer8Output1 = 0x11,  // Trigger source is TIMER 8 Output 1
            Timer9Output0 = 0x12,  // Trigger source is TIMER 9 Output 0
            Timer9Output1 = 0x13,  // Trigger source is TIMER 9 Output 1
            Timer10Output0 = 0x14, // Trigger source is TIMER 10 Output 0
            Timer10Output1 = 0x15, // Trigger source is TIMER 10 Output 1
            Timer11Output0 = 0x16, // Trigger source is TIMER 11 Output 0
            Timer11Output1 = 0x17, // Trigger source is TIMER 11 Output 1
            Timer12Output0 = 0x18, // Trigger source is TIMER 12 Output 0
            Timer12Output1 = 0x19, // Trigger source is TIMER 12 Output 1
            Timer13Output0 = 0x1A, // Trigger source is TIMER 13 Output 0
            Timer13Output1 = 0x1B, // Trigger source is TIMER 13 Output 1
            Timer14Output0 = 0x1C, // Trigger source is TIMER 14 Output 0
            Timer14Output1 = 0x1D, // Trigger source is TIMER 14 Output 1
            Timer15Output0 = 0x1E, // Trigger source is TIMER 15 Output 0
            Timer15Output1 = 0x1F, // Trigger source is TIMER 15 Output 1
            STimerCompare0 = 0x30, // Trigger source is STIMER Compare 0
            STimerCompare1 = 0x31, // Trigger source is STIMER Compare 1
            STimerCompare2 = 0x32, // Trigger source is STIMER Compare 2
            STimerCompare3 = 0x33, // Trigger source is STIMER Compare 3
            STimerCompare4 = 0x34, // Trigger source is STIMER Compare 4
            STimerCompare5 = 0x35, // Trigger source is STIMER Compare 5
            STimerCompare6 = 0x36, // Trigger source is STIMER Compare 6
            STimerCompare7 = 0x37, // Trigger source is STIMER Compare 7
            STimerCapture0 = 0x38, // Trigger source is STIMER Capture 0
            STimerCapture1 = 0x39, // Trigger source is STIMER Capture 1
            STimerCapture2 = 0x3A, // Trigger source is STIMER Capture 2
            STimerCapture3 = 0x3B, // Trigger source is STIMER Capture 3
            STimerCapture4 = 0x3C, // Trigger source is STIMER Capture 4
            STimerCapture5 = 0x3D, // Trigger source is STIMER Capture 5
            STimerCapture6 = 0x3E, // Trigger source is STIMER Capture 6
            STimerCapture7 = 0x3F, // Trigger source is STIMER Capture 7
            GPIO0 = 0x80,          // Trigger source is GPIO #0
            GPIO127 = 0xFF,        // Trigger source is GPIO #127
        }

        private enum TriggerMode
        {
            Disable = 0x00,
            RisingEdge = 0x01,
            FallingEdge = 0x02,
            EitherEdge = 0x03,
        }

        private enum ClockSelect
        {
            HFRCDiv16 = 0x01,      // Clock source is HFRC / 16
            HFRCDiv64 = 0x02,      // Clock source is HFRC / 64
            HFRCDiv256 = 0x03,     // Clock source is HFRC / 256
            HFRCDiv1024 = 0x04,    // Clock source is HFRC / 1024
            HFRCDiv4K = 0x05,      // Clock source is HFRC / 4096
            LFRC = 0x06,           // Clock source is LFRC
            LFRCDiv2 = 0x07,       // Clock source is LFRC / 2
            LFRCDiv32 = 0x08,      // Clock source is LFRC / 32
            LFRCDiv1K = 0x09,      // Clock source is LFRC / 1024
            XT = 0x0A,             // Clock source is the XT (uncalibrated).
            XTDiv2 = 0x0B,         // Clock source is XT / 2
            XTDiv4 = 0x0C,         // Clock source is XT / 4
            XTDiv8 = 0x0D,         // Clock source is XT / 8
            XTDiv16 = 0x0E,        // Clock source is XT / 16
            XTDiv32 = 0x0F,        // Clock source is XT / 32
            XTDiv128 = 0x10,       // Clock source is XT / 128
            RTC_100HZ = 0x11,      // Clock source is 100 Hz from the current RTC oscillator.
            BuckC = 0x1C,          // Clock source is Buck VDDC TON pulses.
            BuckF = 0x1D,          // Clock source is Buck VDDF TON pulses.
            BuckS = 0x1E,          // Clock source is Buck VDDS TON pulses.
            BuckCLV = 0x1F,        // Clock source is Buck VDDC_LV TON pulses.
            Timer0Output0 = 0x20,  // Clock source is TIMER 0 Output 0
            Timer0Output1 = 0x21,  // Clock source is TIMER 0 Output 1
            Timer1Output0 = 0x22,  // Clock source is TIMER 1 Output 0
            Timer1Output1 = 0x23,  // Clock source is TIMER 1 Output 1
            Timer2Output0 = 0x24,  // Clock source is TIMER 2 Output 0
            Timer2Output1 = 0x25,  // Clock source is TIMER 2 Output 1
            Timer3Output0 = 0x26,  // Clock source is TIMER 3 Output 0
            Timer3Output1 = 0x27,  // Clock source is TIMER 3 Output 1
            Timer4Output0 = 0x28,  // Clock source is TIMER 4 Output 0
            Timer4Output1 = 0x29,  // Clock source is TIMER 4 Output 1
            Timer5Output0 = 0x2A,  // Clock source is TIMER 5 Output 0
            Timer5Output1 = 0x2B,  // Clock source is TIMER 5 Output 1
            Timer6Output0 = 0x2C,  // Clock source is TIMER 6 Output 0
            Timer6Output1 = 0x2D,  // Clock source is TIMER 6 Output 1
            Timer7Output0 = 0x2E,  // Clock source is TIMER 7 Output 0
            Timer7Output1 = 0x2F,  // Clock source is TIMER 7 Output 1
            Timer8Output0 = 0x30,  // Clock source is TIMER 8 Output 0
            Timer8Output1 = 0x31,  // Clock source is TIMER 8 Output 1
            Timer9Output0 = 0x32,  // Clock source is TIMER 9 Output 0
            Timer9Output1 = 0x33,  // Clock source is TIMER 9 Output 1
            Timer10Output0 = 0x34, // Clock source is TIMER 10 Output 0
            Timer10Output1 = 0x35, // Clock source is TIMER 10 Output 1
            Timer11Output0 = 0x36, // Clock source is TIMER 11 Output 0
            Timer11Output1 = 0x37, // Clock source is TIMER 11 Output 1
            Timer12Output0 = 0x38, // Clock source is TIMER 12 Output 0
            Timer12Output1 = 0x39, // Clock source is TIMER 12 Output 1
            Timer13Output0 = 0x3A, // Clock source is TIMER 13 Output 0
            Timer13Output1 = 0x3B, // Clock source is TIMER 13 Output 1
            Timer14Output0 = 0x3C, // Clock source is TIMER 14 Output 0
            Timer14Output1 = 0x3D, // Clock source is TIMER 14 Output 1
            Timer15Output0 = 0x3E, // Clock source is TIMER 15 Output 0
            Timer15Output1 = 0x3F, // Clock source is TIMER 15 Output 1
            GPIO0 = 0x80,          // GPIO #0 is clock source
            GPIO63 = 0xBF,         // GPIO #63 is clock source
            GPIO95 = 0xDF,         // GPIO #95 is clock source
            GPIO127 = 0xFF,        // GPIO #127 is clock source
        }

        private enum FunctionSelect
        {
            Continous = 0x00,
            Edge = 0x01,
            Upcount = 0x02,
            PWM = 0x04,
            Downcount = 0x06,
            SinglePattern = 0x0C,
            RepeatPattern = 0x0D,
            EventTimer = 0x0E,
        }

        private enum PadOutput
        {
            Timer0Output0 = 0x00,  // Output is Timer 0, output 0
            Timer0Output1 = 0x01,  // Output is Timer 0, output 1
            Timer1Output0 = 0x02,  // Output is Timer 1, output 0
            Timer1Output1 = 0x03,  // Output is Timer 1, output 1
            Timer2Output0 = 0x04,  // Output is Timer 2, output 0
            Timer2Output1 = 0x05,  // Output is Timer 2, output 1
            Timer3Output0 = 0x06,  // Output is Timer 3, output 0
            Timer3Output1 = 0x07,  // Output is Timer 3, output 1
            Timer4Output0 = 0x08,  // Output is Timer 4, output 0
            Timer4Output1 = 0x09,  // Output is Timer 4, output 1
            Timer5Output0 = 0x0A,  // Output is Timer 5, output 0
            Timer5Output1 = 0x0B,  // Output is Timer 5, output 1
            Timer6Output0 = 0x0C,  // Output is Timer 6, output 0
            Timer6Output1 = 0x0D,  // Output is Timer 6, output 1
            Timer7Output0 = 0x0E,  // Output is Timer 7, output 0
            Timer7Output1 = 0x0F,  // Output is Timer 7, output 1
            Timer8Output0 = 0x10,  // Output is Timer 8, output 0
            Timer8Output1 = 0x11,  // Output is Timer 8, output 1
            Timer9Output0 = 0x12,  // Output is Timer 9, output 0
            Timer9Output1 = 0x13,  // Output is Timer 9, output 1
            Timer10Output0 = 0x14, // Output is Timer 10, output 0
            Timer10Output1 = 0x15, // Output is Timer 10, output 1
            Timer11Output0 = 0x16, // Output is Timer 11, output 0
            Timer11Output1 = 0x17, // Output is Timer 11, output 1
            Timer12Output0 = 0x18, // Output is Timer 12, output 0
            Timer12Output1 = 0x19, // Output is Timer 12, output 1
            Timer13Output0 = 0x1A, // Output is Timer 13, output 0
            Timer13Output1 = 0x1B, // Output is Timer 13, output 1
            Timer14Output0 = 0x1C, // Output is Timer 14, output 0
            Timer14Output1 = 0x1D, // Output is Timer 14, output 1
            Timer15Output0 = 0x1E, // Output is Timer 15, output 0
            Timer15Output1 = 0x1F, // Output is Timer 15, output 1
            STimer0 = 0x20,        // Output is STimer 0
            STimer1 = 0x21,        // Output is STimer 1
            STimer2 = 0x22,        // Output is STimer 2
            STimer3 = 0x23,        // Output is STimer 3
            STimer4 = 0x24,        // Output is STimer 4
            STimer5 = 0x25,        // Output is STimer 5
            STimer6 = 0x26,        // Output is STimer 6
            STimer7 = 0x27,        // Output is STimer 7
            Pattern0 = 0x20,       // Output is Pattern Output 0
            Pattern1 = 0x21,       // Output is Pattern Output 1
            Pattern2 = 0x22,       // Output is Pattern Output 2
            Pattern3 = 0x23,       // Output is Pattern Output 3
            Pattern4 = 0x24,       // Output is Pattern Output 4
            Pattern5 = 0x25,       // Output is Pattern Output 5
            Pattern6 = 0x26,       // Output is Pattern Output 6
            Pattern7 = 0x27,       // Output is Pattern Output 7
            Disabled = 0x3F,       // Output is disabled
        }

        private enum Registers : long
        {
            Control = 0x000,         // Counter/Timer Control
            Status = 0x004,          // Counter/Timer Status
            GlobalEnable = 0x010,    // Counter/Timer Global Enable
            InterruptEnable = 0x060, // Counter/Timer Interrupts: Enable
            InterruptStatus = 0x064, // Counter/Timer Interrupts: Status
            InterruptClear = 0x068,  // Counter/Timer Interrupts: Clear
            InterruptSet = 0x06C,    // Counter/Timer Interrupts: Set
            OutputConfig0 = 0x080,   // Counter/Timer Output Config 0
            OutputConfig1 = 0x084,   // Counter/Timer Output Config 0
            OutputConfig2 = 0x088,   // Counter/Timer Output Config 0
            OutputConfig3 = 0x08C,   // Counter/Timer Output Config 0
            OutputConfig4 = 0x090,   // Counter/Timer Output Config 0
            OutputConfig5 = 0x094,   // Counter/Timer Output Config 0
            OutputConfig6 = 0x098,   // Counter/Timer Output Config 0
            OutputConfig7 = 0x09C,   // Counter/Timer Output Config 0
            OutputConfig8 = 0x0A0,   // Counter/Timer Output Config 0
            OutputConfig9 = 0x0A4,   // Counter/Timer Output Config 0
            OutputConfig10 = 0x0A8,  // Counter/Timer Output Config 0
            OutputConfig11 = 0x0AC,  // Counter/Timer Output Config 0
            OutputConfig12 = 0x0B0,  // Counter/Timer Output Config 0
            OutputConfig13 = 0x0B4,  // Counter/Timer Output Config 0
            OutputConfig14 = 0x0B8,  // Counter/Timer Output Config 0
            OutputConfig15 = 0x0BC,  // Counter/Timer Output Config 0
            OutputConfig16 = 0x0C0,  // Counter/Timer Output Config 0
            OutputConfig17 = 0x0C4,  // Counter/Timer Output Config 0
            OutputConfig18 = 0x0C8,  // Counter/Timer Output Config 0
            OutputConfig19 = 0x0CC,  // Counter/Timer Output Config 0
            OutputConfig20 = 0x0D0,  // Counter/Timer Output Config 0
            OutputConfig21 = 0x0D4,  // Counter/Timer Output Config 0
            OutputConfig22 = 0x0D8,  // Counter/Timer Output Config 0
            OutputConfig23 = 0x0DC,  // Counter/Timer Output Config 0
            OutputConfig24 = 0x0E0,  // Counter/Timer Output Config 0
            OutputConfig25 = 0x0E4,  // Counter/Timer Output Config 0
            OutputConfig26 = 0x0E8,  // Counter/Timer Output Config 0
            OutputConfig27 = 0x0EC,  // Counter/Timer Output Config 0
            OutputConfig28 = 0x0F0,  // Counter/Timer Output Config 0
            OutputConfig29 = 0x0F4,  // Counter/Timer Output Config 0
            OutputConfig30 = 0x0F8,  // Counter/Timer Output Config 0
            OutputConfig31 = 0x0FC,  // Counter/Timer Output Config 0
            PatternAddress = 0x104,  // Pattern Address
            Timer0Control = 0x200,   // Counter/Timer Control
            Timer0 = 0x204,          // Counter/Timer
            Timer0Compare0 = 0x208,  // Counter/Timer 0 Primary Comparator
            Timer0Compare1 = 0x20C,  // Counter/Timer 0 Secondary Compare
            Timer0Mode = 0x210,      // Counter/Timer 0 Mode
            Timer1Control = 0x220,   // Counter/Timer Control
            Timer1 = 0x224,          // Counter/Timer
            Timer1Compare0 = 0x228,  // Counter/Timer 1 Primary Comparator
            Timer1Compare1 = 0x22C,  // Counter/Timer 1 Secondary Compare
            Timer1Mode = 0x230,      // Counter/Timer 1 Mode
            Timer2Control = 0x240,   // Counter/Timer Control
            Timer2 = 0x244,          // Counter/Timer
            Timer2Compare0 = 0x248,  // Counter/Timer 2 Primary Comparator
            Timer2Compare1 = 0x24C,  // Counter/Timer 2 Secondary Compare
            Timer2Mode = 0x250,      // Counter/Timer 2 Mode
            Timer3Control = 0x260,   // Counter/Timer Control
            Timer3 = 0x264,          // Counter/Timer
            Timer3Compare0 = 0x268,  // Counter/Timer 3 Primary Comparator
            Timer3Compare1 = 0x26C,  // Counter/Timer 3 Secondary Compare
            Timer3Mode = 0x270,      // Counter/Timer 3 Mode
            Timer4Control = 0x280,   // Counter/Timer Control
            Timer4 = 0x284,          // Counter/Timer
            Timer4Compare0 = 0x288,  // Counter/Timer 4 Primary Comparator
            Timer4Compare1 = 0x28C,  // Counter/Timer 4 Secondary Compare
            Timer4Mode = 0x290,      // Counter/Timer 4 Mode
            Timer5Control = 0x2A0,   // Counter/Timer Control
            Timer5 = 0x2A4,          // Counter/Timer
            Timer5Compare0 = 0x2A8,  // Counter/Timer 5 Primary Comparator
            Timer5Compare1 = 0x2AC,  // Counter/Timer 5 Secondary Compare
            Timer5Mode = 0x2B0,      // Counter/Timer 5 Mode
            Timer6Control = 0x2C0,   // Counter/Timer Control
            Timer6 = 0x2C4,          // Counter/Timer
            Timer6Compare0 = 0x2C8,  // Counter/Timer 6 Primary Comparator
            Timer6Compare1 = 0x2CC,  // Counter/Timer 6 Secondary Compare
            Timer6Mode = 0x2D0,      // Counter/Timer 6 Mode
            Timer7Control = 0x2E0,   // Counter/Timer Control
            Timer7 = 0x2E4,          // Counter/Timer
            Timer7Compare0 = 0x2E8,  // Counter/Timer 7 Primary Comparator
            Timer7Compare1 = 0x2EC,  // Counter/Timer 7 Secondary Compare
            Timer7Mode = 0x2F0,      // Counter/Timer 7 Mode
            Timer8Control = 0x300,   // Counter/Timer Control
            Timer8 = 0x304,          // Counter/Timer
            Timer8Compare0 = 0x308,  // Counter/Timer 8 Primary Comparator
            Timer8Compare1 = 0x30C,  // Counter/Timer 8 Secondary Compare
            Timer8Mode = 0x310,      // Counter/Timer 8 Mode
            Timer9Control = 0x320,   // Counter/Timer Control
            Timer9 = 0x324,          // Counter/Timer
            Timer9Compare0 = 0x328,  // Counter/Timer 9 Primary Comparator
            Timer9Compare1 = 0x32C,  // Counter/Timer 9 Secondary Compare
            Timer9Mode = 0x330,      // Counter/Timer 9 Mode
            Timer10Control = 0x340,  // Counter/Timer Control
            Timer10 = 0x344,         // Counter/Timer
            Timer10Compare0 = 0x348, // Counter/Timer 10 Primary Comparator
            Timer10Compare1 = 0x34C, // Counter/Timer 10 Secondary Compare
            Timer10Mode = 0x350,     // Counter/Timer 10 Mode
            Timer11Control = 0x360,  // Counter/Timer Control
            Timer11 = 0x364,         // Counter/Timer
            Timer11Compare0 = 0x368, // Counter/Timer 11 Primary Comparator
            Timer11Compare1 = 0x36C, // Counter/Timer 11 Secondary Compare
            Timer11Mode = 0x370,     // Counter/Timer 11 Mode
            Timer12Control = 0x380,  // Counter/Timer Control
            Timer12 = 0x384,         // Counter/Timer
            Timer12Compare0 = 0x388, // Counter/Timer 12 Primary Comparator
            Timer12Compare1 = 0x38C, // Counter/Timer 12 Secondary Compare
            Timer12Mode = 0x390,     // Counter/Timer 12 Mode
            Timer13Control = 0x3A0,  // Counter/Timer Control
            Timer13 = 0x3A4,         // Counter/Timer
            Timer13Compare0 = 0x3A8, // Counter/Timer 13 Primary Comparator
            Timer13Compare1 = 0x3AC, // Counter/Timer 13 Secondary Compare
            Timer13Mode = 0x3B0,     // Counter/Timer 13 Mode
            Timer14Control = 0x3C0,  // Counter/Timer Control
            Timer14 = 0x3C4,         // Counter/Timer
            Timer14Compare0 = 0x3C8, // Counter/Timer 14 Primary Comparator
            Timer14Compare1 = 0x3CC, // Counter/Timer 14 Secondary Compare
            Timer14Mode = 0x3D0,     // Counter/Timer 14 Mode
            Timer15Control = 0x3E0,  // Counter/Timer Control
            Timer15 = 0x3E4,         // Counter/Timer
            Timer15Compare0 = 0x3E8, // Counter/Timer 15 Primary Comparator
            Timer15Compare1 = 0x3EC, // Counter/Timer 15 Secondary Compare
            Timer15Mode = 0x3F0,     // Counter/Timer 15 Mode
        }
    }
}
namespace Antmicro.Renode.Peripherals.Miscellaneous
{
    using System;
    using Antmicro.Renode.Core;
    using Antmicro.Renode.Peripherals.Timers;
    // Shared engine; optional Timer7 requires the explicit PWM engine candidate.
    public sealed class BlackwallTimer14 : IBlackwallTimer14
    {
        public BlackwallTimer14(IMachine machine,string profile,string timer0Profile="none",string timer7Profile="none")
        {
            if(profile!="nominal-xt-lfrc")throw new ArgumentException("Explicit Timer14 profile required");
            if(timer0Profile!="none" && timer0Profile!="nominal-hfrc96-upcount")throw new ArgumentException("Explicit nominal Timer0 profile required");
            Timer0Enabled=timer0Profile!="none";
            if(timer7Profile!="none" && timer7Profile!="nominal-hfrc96-pwm")throw new ArgumentException("Explicit nominal Timer7 profile required");
            Timer7Enabled=timer7Profile!="none";
            engine=new BlackwallApolloTimerEngine(machine);Reset();
        }
        public bool Owns(ulong a)=>a==0x40008010 || (a>=0x40008060 && a<=0x4000806c && (a&3)==0) || (a>=0x400083c0 && a<=0x400083d0 && (a&3)==0) || (Timer0Enabled && a>=0x40008200 && a<=0x40008210 && (a&3)==0) || (Timer7Enabled && (a==0x40008110 || (a>=0x400082e0 && a<=0x400082f0 && (a&3)==0)));
        public bool TryRead(ulong a,out uint value)
        {
            value=0;if(!Owns(a) || a==0x40008068 || a==0x4000806c)return false;
            value=a==0x400083c0 ? Control : a==0x40008200 ? Timer0Control : a==0x400082e0 ? Timer7Control : a==0x40008110 ? Timer7OutputConfig : engine.ReadDoubleWord((long)(a-0x40008000));Reads++;return true;
        }
        public bool TryWrite(ulong a,uint value)
        {
            if(!Owns(a))return false;
            var offset=(long)(a-0x40008000);
            if(Timer7Enabled && offset==0x110)
            {
                if((value&~0x7f00u)!=(Timer7OutputConfig&~0x7f00u) || (((value>>8)&0x7f)!=14 && ((value>>8)&0x7f)!=63))return false;
                Timer7OutputConfig=value;Writes++;return true;
            }
            if(Timer7Enabled && offset>=0x2e0 && offset<=0x2f0)
            {
                if(!TryWriteTimer7(offset,value))return false;
                Writes++;return true;
            }
            if(Timer0Enabled && offset>=0x200 && offset<=0x210)
            {
                if(!TryWriteTimer0(offset,value))return false;
                Writes++;return true;
            }
            if(offset==0x3c0)
            {
                var clock=(value>>8)&0x1ff;var fn=(value>>4)&15;
                if(value!=0 && ((value&~0x1ff13u)!=0 || fn!=1 || (clock!=6 && clock!=10)))return false;
                if((value&1)!=0 && !Timer14ConfigurationValid)return false;
                if(Running && clock!=((Control>>8)&0x1ff) && (value&3)!=2 && (value&3)!=3)return false;
                Control=value;
                var effective=value&~2u;if((value&2)!=0)effective&=~1u;
                engine.WriteDoubleWord(offset,effective);
                if((value&2)!=0)engine.WriteDoubleWord(0x3c4,0);
            }
            else if(offset==0x3c4)
            {
                if(Running || (Control&2)!=0)return false;
                engine.WriteDoubleWord(offset,value);
            }
            else if(offset==0x3c8)
            {
                if(Running && value!=0xffffffffu)return false;
                engine.WriteDoubleWord(offset,value);
            }
            else if(offset==0x3cc)
            {
                if(Running && value==0)return false;
                engine.WriteDoubleWord(offset,value);
            }
            else if(offset==0x3d0)
            {if(value!=0)return false;engine.WriteDoubleWord(offset,0);}
            else if(offset==0x10)
            {
                var mask=0x4000u | (Timer0Enabled ? 1u:0u) | (Timer7Enabled ? 0x80u:0u);
                if((value&~mask)!=(0xffffu&~mask))return false;
                if(Timer0Enabled && (value&1)!=0 && (Timer0Control&3)==1 && !Timer0ConfigurationValid)return false;
                if((value&0x4000)!=0 && (Control&3)==1 && !Timer14ConfigurationValid)return false;
                if(Timer7Enabled && (value&0x80)!=0 && (Timer7Control&3)==1 && !Timer7ConfigurationValid)return false;
                engine.WriteDoubleWord(offset,value);
            }
            else
            {var mask=0x30000000u | (Timer0Enabled ? 3u:0u) | (Timer7Enabled ? 0xc000u:0u);if((value&~mask)!=0 || offset==0x64)return false;engine.WriteDoubleWord(offset,value);}
            Writes++;return true;
        }
        private bool TryWriteTimer0(long offset,uint value)
        {
            if(offset==0x200)
            {
                if(value!=0 && (value<0x120 || value>0x123))return false;
                if(value==0 && Timer0Running)return false;
                if((value&1)!=0 && !Timer0ConfigurationValid)return false;
                Timer0Control=value;
                var effective=value&~2u;if((value&2)!=0)effective&=~1u;
                engine.WriteDoubleWord(offset,effective);
                if((value&2)!=0)engine.WriteDoubleWord(0x204,0);
                return true;
            }
            if(offset==0x204) {if(Timer0Running || (Timer0Control&2)!=0)return false;}
            else if(offset==0x208) {if((value!=0 && value!=6000) || (Timer0Running && value!=6000))return false;}
            else if(offset==0x20c) {if((value!=0 && value!=0xffffffff) || (Timer0Running && value!=0xffffffff))return false;}
            else if(offset==0x210) {if((value!=0 && value!=0x100) || (Timer0Running && value!=Timer0Mode))return false;}
            else return false;
            engine.WriteDoubleWord(offset,value);return true;
        }
        private bool TryWriteTimer7(long offset,uint value)
        {
            if(offset==0x2e0)
            {
                if(value!=0 && (value<0x40 || value>0x43))return false;
                if(value==0 && Timer7Running)return false;
                if((value&3)==1 && !Timer7ConfigurationValid)return false;
                Timer7Control=value;
                var effective=value&~2u;if((value&2)!=0)effective&=~1u;
                engine.WriteDoubleWord(offset,effective);
                if((value&2)!=0)engine.WriteDoubleWord(0x2e4,0);
                return true;
            }
            if(offset==0x2e4) {if(Timer7Running || (Timer7Control&2)!=0)return false;}
            else if(offset==0x2e8) {if(Timer7Running && value!=Timer7Compare0)return false;}
            else if(offset==0x2ec) {if(Timer7Running && value!=Timer7Compare1)return false;}
            else if(offset==0x2f0) {if((value!=0 && value!=0x100) || (Timer7Running && value!=Timer7Mode))return false;}
            else return false;
            engine.WriteDoubleWord(offset,value);return true;
        }
        public void Reset() {engine.Reset();Control=Timer0Control=Timer7Control=0;Timer7OutputConfig=0x3f3f3f3f;Reads=Writes=0;}
        private bool Timer7ConfigurationValid=>Timer7Compare0>0 && Timer7Compare0<0xffffffffu && Timer7Compare1>0 && Timer7Compare1<Timer7Compare0 && Timer7Mode==0x100 && Timer7Counter<Timer7Compare0;
        public bool Timer7Enabled {get;}
        public uint Timer7Control {get;private set;}
        public uint Timer7Counter=>engine.ReadDoubleWord(0x2e4);
        public uint Timer7Compare0=>engine.ReadDoubleWord(0x2e8);
        public uint Timer7Compare1=>engine.ReadDoubleWord(0x2ec);
        public uint Timer7Mode=>engine.ReadDoubleWord(0x2f0);
        public uint Timer7OutputConfig {get;private set;}
        public uint Timer7Pad145Selector=>(Timer7OutputConfig>>8)&0x7f;
        public bool Timer7Running=>(Timer7Control&3)==1 && (GlobalEnable&0x80)!=0;
        // Sampled logical phase only; no physical pin/electrical signal is modeled.
        public bool Timer7Output0=>Timer7Running && Timer7Counter>=Timer7Compare1;
        public bool Timer7Output1=>Timer7Running && !Timer7Output0;
        public ulong Timer7Frequency=>((Timer7Control>>4)&15)==4 ? 24000000UL:0UL;
        public GPIO Timer7IRQ=>(GPIO)engine.Connections[7];
        private bool Timer0ConfigurationValid=>Timer0Compare0==6000 && Timer0Compare1==0xffffffff && Timer0Mode==0x100;
        private bool Timer14ConfigurationValid=>Compare0==0xffffffffu && Compare1!=0;
        public bool Timer0Enabled {get;}
        public uint Timer0Control {get;private set;}
        public uint Timer0Counter=>engine.ReadDoubleWord(0x204);
        public uint Timer0Compare0=>engine.ReadDoubleWord(0x208);
        public uint Timer0Compare1=>engine.ReadDoubleWord(0x20c);
        public uint Timer0Mode=>engine.ReadDoubleWord(0x210);
        public bool Timer0Running=>(Timer0Control&3)==1 && (GlobalEnable&1)!=0;
        public ulong Timer0Frequency=>((Timer0Control>>8)&0x1ff)==1 ? 6000000UL:0UL;
        public GPIO Timer0IRQ=>(GPIO)engine.Connections[0];
        public uint Control {get;private set;}
        public uint Counter=>engine.ReadDoubleWord(0x3c4);
        public uint Compare0=>engine.ReadDoubleWord(0x3c8);
        public uint Compare1=>engine.ReadDoubleWord(0x3cc);
        public uint GlobalEnable=>engine.ReadDoubleWord(0x10);
        public uint Enable=>engine.ReadDoubleWord(0x60);
        public uint Status=>engine.ReadDoubleWord(0x64);
        public ulong Frequency=>((Control>>8)&0x1ff)==6 ? 900UL : ((Control>>8)&0x1ff)==10 ? 32768UL : 0UL;
        public bool Running=>(Control&3)==1 && (GlobalEnable&0x4000)!=0;
        public GPIO IRQ=>(GPIO)engine.Connections[14];
        public uint Reads {get;private set;}
        public uint Writes {get;private set;}
        private readonly BlackwallApolloTimerEngine engine;
    }
}

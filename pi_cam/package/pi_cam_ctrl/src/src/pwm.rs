use std::fs::{self, OpenOptions};
use std::io::{self, Write};
use std::path::PathBuf;
use std::thread;
use std::time::Duration;

/// Hardware abstraction for a PWM channel (real Linux sysfs or mock for tests).
pub trait PwmChannel: Send {
    fn set_duty_ns(&mut self, duty_ns: u64) -> io::Result<()>;
    fn set_enabled(&mut self, enabled: bool) -> io::Result<()>;
}

/// Zero-overhead Linux hardware PWM driver via /sys/class/pwm/pwmchip<N>/pwm<M>.
/// Driven directly by BCM2835 hardware PWM peripheral (GPIO 12 = PWM0, GPIO 13 = PWM1).
pub struct SysfsPwm {
    duty_path: PathBuf,
    enable_path: PathBuf,
    period_ns: u64,
    last_duty_ns: u64,
    enabled: bool,
}

impl SysfsPwm {
    pub fn open(chip: u32, channel: u32, period_ns: u64) -> io::Result<Self> {
        let chip_dir = PathBuf::from(format!("/sys/class/pwm/pwmchip{}", chip));
        let pwm_dir = chip_dir.join(format!("pwm{}", channel));

        if !pwm_dir.exists() {
            let export_path = chip_dir.join("export");
            let _ = fs::write(&export_path, channel.to_string());
            // Wait briefly for udev/kernel to create sysfs attributes
            for _ in 0..20 {
                if pwm_dir.join("period").exists() {
                    break;
                }
                thread::sleep(Duration::from_millis(25));
            }
        }

        let period_path = pwm_dir.join("period");
        let duty_path = pwm_dir.join("duty_cycle");
        let enable_path = pwm_dir.join("enable");

        // Disable first before changing period (required by Linux PWM framework)
        let _ = write_sysfs(&enable_path, "0");
        write_sysfs(&period_path, &period_ns.to_string())?;
        write_sysfs(&duty_path, "0")?;

        Ok(Self {
            duty_path,
            enable_path,
            period_ns,
            last_duty_ns: 0,
            enabled: false,
        })
    }
}

impl PwmChannel for SysfsPwm {
    fn set_duty_ns(&mut self, duty_ns: u64) -> io::Result<()> {
        let clamped = duty_ns.min(self.period_ns.saturating_sub(1_000));
        if clamped == self.last_duty_ns {
            return Ok(());
        }
        write_sysfs(&self.duty_path, &clamped.to_string())?;
        self.last_duty_ns = clamped;
        Ok(())
    }

    fn set_enabled(&mut self, enabled: bool) -> io::Result<()> {
        if enabled == self.enabled {
            return Ok(());
        }
        write_sysfs(&self.enable_path, if enabled { "1" } else { "0" })?;
        self.enabled = enabled;
        Ok(())
    }
}

impl Drop for SysfsPwm {
    fn drop(&mut self) {
        let _ = write_sysfs(&self.enable_path, "0");
    }
}

fn write_sysfs(path: &PathBuf, value: &str) -> io::Result<()> {
    let mut f = OpenOptions::new().write(true).open(path)?;
    f.write_all(value.as_bytes())
}

/// Fallback no-op PWM channel when running on non-Pi hosts or if PWM overlay is absent.
pub struct MockPwm {
    pub duty_ns: u64,
    pub enabled: bool,
}

impl MockPwm {
    pub fn new() -> Self {
        Self {
            duty_ns: 0,
            enabled: false,
        }
    }
}

impl PwmChannel for MockPwm {
    fn set_duty_ns(&mut self, duty_ns: u64) -> io::Result<()> {
        self.duty_ns = duty_ns;
        Ok(())
    }

    fn set_enabled(&mut self, enabled: bool) -> io::Result<()> {
        self.enabled = enabled;
        Ok(())
    }
}

use std::sync::{Arc, Mutex};
use std::thread;
use std::time::{Duration, Instant};

use crate::config::{AppConfig, AxisConfig};
use crate::pwm::{MockPwm, PwmChannel, SysfsPwm};

const TICK_MS: u64 = 20; // 50 Hz update rate aligned with hobby servo PWM period
const JOG_WATCHDOG_MS: u64 = 400; // Auto-stop continuous jog if client disconnects

#[derive(Debug, Clone, Copy)]
pub struct ServoSnapshot {
    pub pan_deg: f32,
    pub tilt_deg: f32,
    pub target_pan: f32,
    pub target_tilt: f32,
    pub moving: bool,
    pub engaged: bool,
    pub hardware_pwm: bool,
}

struct AxisState {
    cfg: AxisConfig,
    current_deg: f32,
    target_deg: f32,
    velocity_dps: f32,
    jog_dps: f32,
    pwm: Box<dyn PwmChannel>,
}

impl AxisState {
    fn new(cfg: AxisConfig, pwm: Box<dyn PwmChannel>) -> Self {
        let home = cfg.home_deg.clamp(cfg.min_deg, cfg.max_deg);
        Self {
            cfg,
            current_deg: home,
            target_deg: home,
            velocity_dps: 0.0,
            jog_dps: 0.0,
            pwm,
        }
    }

    fn angle_to_duty_ns(&self, deg: f32) -> u64 {
        let clamped = deg.clamp(self.cfg.min_deg, self.cfg.max_deg);
        let span = (self.cfg.max_deg - self.cfg.min_deg).max(0.001);
        let mut norm = (clamped - self.cfg.min_deg) / span;
        if self.cfg.invert {
            norm = 1.0 - norm;
        }
        let us = self.cfg.min_us as f32 + norm * (self.cfg.max_us - self.cfg.min_us) as f32;
        (us.round() as u64) * 1_000
    }

    /// Advances axis motion by dt seconds using smooth trapezoidal velocity/acceleration profile.
    /// Returns true if the axis is actively moving.
    fn step(&mut self, dt: f32, max_speed: f32, accel: f32, jog_active: bool) -> bool {
        if jog_active && self.jog_dps.abs() > 0.01 {
            let desired_vel = self.jog_dps.clamp(-max_speed, max_speed);
            let dv = (desired_vel - self.velocity_dps).clamp(-accel * dt, accel * dt);
            self.velocity_dps += dv;
            self.current_deg = (self.current_deg + self.velocity_dps * dt)
                .clamp(self.cfg.min_deg, self.cfg.max_deg);
            self.target_deg = self.current_deg;
            if (self.current_deg <= self.cfg.min_deg && self.velocity_dps < 0.0)
                || (self.current_deg >= self.cfg.max_deg && self.velocity_dps > 0.0)
            {
                self.velocity_dps = 0.0;
            }
            return true;
        }

        let err = self.target_deg - self.current_deg;
        if err.abs() < 0.05 && self.velocity_dps.abs() < 1.0 {
            self.current_deg = self.target_deg;
            self.velocity_dps = 0.0;
            return false;
        }

        // Compute max safe speed that can still decelerate cleanly to target without overshoot
        let stop_speed = (2.0 * accel * err.abs()).sqrt().min(max_speed);
        let desired_vel = err.signum() * stop_speed;
        let dv = (desired_vel - self.velocity_dps).clamp(-accel * dt, accel * dt);
        self.velocity_dps += dv;

        let next = self.current_deg + self.velocity_dps * dt;
        // Prevent overshoot across target
        if (err > 0.0 && next >= self.target_deg) || (err < 0.0 && next <= self.target_deg) {
            self.current_deg = self.target_deg;
            self.velocity_dps = 0.0;
            return false;
        }

        self.current_deg = next.clamp(self.cfg.min_deg, self.cfg.max_deg);
        true
    }

    fn apply_pwm(&mut self, engaged: bool) {
        let duty = self.angle_to_duty_ns(self.current_deg);
        let _ = self.pwm.set_duty_ns(duty);
        let _ = self.pwm.set_enabled(engaged);
    }
}

struct SharedMotion {
    pan: AxisState,
    tilt: AxisState,
    max_speed_dps: f32,
    accel_dps2: f32,
    idle_detach_ms: u64,
    last_command_at: Instant,
    last_jog_at: Instant,
    jog_active: bool,
    engaged: bool,
    moving: bool,
    hardware_pwm: bool,
}

#[derive(Clone)]
pub struct ServoController {
    inner: Arc<Mutex<SharedMotion>>,
}

impl ServoController {
    pub fn start(cfg: &AppConfig) -> Self {
        let mut hw_ok = true;
        let pan_pwm: Box<dyn PwmChannel> =
            match SysfsPwm::open(cfg.pwm_chip, cfg.pan.pwm_channel, cfg.pwm_period_ns) {
                Ok(p) => Box::new(p),
                Err(e) => {
                    eprintln!(
                        "[SERVO] Hardware PWM chip{} ch{} unavailable ({}); using mock PWM",
                        cfg.pwm_chip, cfg.pan.pwm_channel, e
                    );
                    hw_ok = false;
                    Box::new(MockPwm::new())
                }
            };
        let tilt_pwm: Box<dyn PwmChannel> =
            match SysfsPwm::open(cfg.pwm_chip, cfg.tilt.pwm_channel, cfg.pwm_period_ns) {
                Ok(p) => Box::new(p),
                Err(e) => {
                    eprintln!(
                        "[SERVO] Hardware PWM chip{} ch{} unavailable ({}); using mock PWM",
                        cfg.pwm_chip, cfg.tilt.pwm_channel, e
                    );
                    hw_ok = false;
                    Box::new(MockPwm::new())
                }
            };

        let controller = Self::from_backends(cfg, pan_pwm, tilt_pwm, hw_ok);

        // Spawn 50 Hz deterministic motion loop
        let loop_inner = Arc::clone(&controller.inner);
        thread::Builder::new()
            .name("servo-50hz".to_string())
            .spawn(move || {
                let tick = Duration::from_millis(TICK_MS);
                let dt = TICK_MS as f32 / 1000.0;
                loop {
                    let started = Instant::now();
                    {
                        let mut st = loop_inner.lock().unwrap();
                        let now = Instant::now();
                        if st.jog_active
                            && now.duration_since(st.last_jog_at)
                                > Duration::from_millis(JOG_WATCHDOG_MS)
                        {
                            st.jog_active = false;
                            st.pan.jog_dps = 0.0;
                            st.tilt.jog_dps = 0.0;
                        }

                        let max_speed = st.max_speed_dps;
                        let accel = st.accel_dps2;
                        let jog_active = st.jog_active;

                        let pan_moving = st.pan.step(dt, max_speed, accel, jog_active);
                        let tilt_moving = st.tilt.step(dt, max_speed, accel, jog_active);
                        st.moving = pan_moving || tilt_moving;

                        if st.moving {
                            st.engaged = true;
                            st.last_command_at = now;
                        } else if st.engaged
                            && st.idle_detach_ms > 0
                            && now.duration_since(st.last_command_at)
                                >= Duration::from_millis(st.idle_detach_ms)
                        {
                            st.engaged = false;
                        }

                        let engaged = st.engaged;
                        st.pan.apply_pwm(engaged);
                        st.tilt.apply_pwm(engaged);
                    }
                    let elapsed = started.elapsed();
                    if elapsed < tick {
                        thread::sleep(tick - elapsed);
                    }
                }
            })
            .expect("failed to spawn servo motion thread");

        controller
    }

    pub fn from_backends(
        cfg: &AppConfig,
        pan_pwm: Box<dyn PwmChannel>,
        tilt_pwm: Box<dyn PwmChannel>,
        hardware_pwm: bool,
    ) -> Self {
        let mut pan = AxisState::new(cfg.pan.clone(), pan_pwm);
        let mut tilt = AxisState::new(cfg.tilt.clone(), tilt_pwm);
        pan.apply_pwm(true);
        tilt.apply_pwm(true);

        let now = Instant::now();
        Self {
            inner: Arc::new(Mutex::new(SharedMotion {
                pan,
                tilt,
                max_speed_dps: cfg.max_speed_dps,
                accel_dps2: cfg.accel_dps2,
                idle_detach_ms: cfg.idle_detach_ms,
                last_command_at: now,
                last_jog_at: now,
                jog_active: false,
                engaged: true,
                moving: false,
                hardware_pwm,
            })),
        }
    }

    pub fn set_target(&self, pan_deg: Option<f32>, tilt_deg: Option<f32>) -> ServoSnapshot {
        let mut st = self.inner.lock().unwrap();
        st.jog_active = false;
        st.pan.jog_dps = 0.0;
        st.tilt.jog_dps = 0.0;
        if let Some(p) = pan_deg {
            st.pan.target_deg = p.clamp(st.pan.cfg.min_deg, st.pan.cfg.max_deg);
        }
        if let Some(t) = tilt_deg {
            st.tilt.target_deg = t.clamp(st.tilt.cfg.min_deg, st.tilt.cfg.max_deg);
        }
        st.engaged = true;
        st.last_command_at = Instant::now();
        snapshot_locked(&st)
    }

    pub fn nudge(&self, d_pan: f32, d_tilt: f32) -> ServoSnapshot {
        let mut st = self.inner.lock().unwrap();
        let next_pan = (st.pan.target_deg + d_pan).clamp(st.pan.cfg.min_deg, st.pan.cfg.max_deg);
        let next_tilt =
            (st.tilt.target_deg + d_tilt).clamp(st.tilt.cfg.min_deg, st.tilt.cfg.max_deg);
        st.jog_active = false;
        st.pan.target_deg = next_pan;
        st.tilt.target_deg = next_tilt;
        st.engaged = true;
        st.last_command_at = Instant::now();
        snapshot_locked(&st)
    }

    pub fn set_jog(&self, pan_dps: f32, tilt_dps: f32) -> ServoSnapshot {
        let mut st = self.inner.lock().unwrap();
        st.pan.jog_dps = pan_dps;
        st.tilt.jog_dps = tilt_dps;
        st.jog_active = pan_dps.abs() > 0.01 || tilt_dps.abs() > 0.01;
        let now = Instant::now();
        st.last_jog_at = now;
        st.last_command_at = now;
        if st.jog_active {
            st.engaged = true;
        }
        snapshot_locked(&st)
    }

    pub fn home(&self) -> ServoSnapshot {
        let mut st = self.inner.lock().unwrap();
        let pan_home = st.pan.cfg.home_deg;
        let tilt_home = st.tilt.cfg.home_deg;
        st.jog_active = false;
        st.pan.jog_dps = 0.0;
        st.tilt.jog_dps = 0.0;
        st.pan.target_deg = pan_home.clamp(st.pan.cfg.min_deg, st.pan.cfg.max_deg);
        st.tilt.target_deg = tilt_home.clamp(st.tilt.cfg.min_deg, st.tilt.cfg.max_deg);
        st.engaged = true;
        st.last_command_at = Instant::now();
        snapshot_locked(&st)
    }

    pub fn stop(&self) -> ServoSnapshot {
        let mut st = self.inner.lock().unwrap();
        st.jog_active = false;
        st.pan.jog_dps = 0.0;
        st.tilt.jog_dps = 0.0;
        st.pan.target_deg = st.pan.current_deg;
        st.tilt.target_deg = st.tilt.current_deg;
        st.pan.velocity_dps = 0.0;
        st.tilt.velocity_dps = 0.0;
        st.moving = false;
        snapshot_locked(&st)
    }

    pub fn snapshot(&self) -> ServoSnapshot {
        let st = self.inner.lock().unwrap();
        snapshot_locked(&st)
    }

    pub fn bounds(&self) -> (f32, f32, f32, f32) {
        let st = self.inner.lock().unwrap();
        (
            st.pan.cfg.min_deg,
            st.pan.cfg.max_deg,
            st.tilt.cfg.min_deg,
            st.tilt.cfg.max_deg,
        )
    }
}

fn snapshot_locked(st: &SharedMotion) -> ServoSnapshot {
    ServoSnapshot {
        pan_deg: st.pan.current_deg,
        tilt_deg: st.tilt.current_deg,
        target_pan: st.pan.target_deg,
        target_tilt: st.tilt.target_deg,
        moving: st.moving,
        engaged: st.engaged,
        hardware_pwm: st.hardware_pwm,
    }
}

#[cfg(test)]
mod tests {
    use super::*;

    #[test]
    fn angle_to_duty_ns_maps_and_inverts_correctly() {
        let cfg = AxisConfig {
            pwm_channel: 0,
            min_us: 500,
            max_us: 2500,
            min_deg: 0.0,
            max_deg: 180.0,
            home_deg: 90.0,
            invert: false,
        };
        let mut axis = AxisState::new(cfg, Box::new(MockPwm::new()));
        assert_eq!(axis.angle_to_duty_ns(0.0), 500_000);
        assert_eq!(axis.angle_to_duty_ns(90.0), 1_500_000);
        assert_eq!(axis.angle_to_duty_ns(180.0), 2_500_000);
        // Out of range clamps safely
        assert_eq!(axis.angle_to_duty_ns(250.0), 2_500_000);

        axis.cfg.invert = true;
        assert_eq!(axis.angle_to_duty_ns(0.0), 2_500_000);
        assert_eq!(axis.angle_to_duty_ns(180.0), 500_000);
    }

    #[test]
    fn smooth_motion_converges_without_overshoot() {
        let cfg = AxisConfig {
            pwm_channel: 0,
            min_us: 500,
            max_us: 2500,
            min_deg: 0.0,
            max_deg: 180.0,
            home_deg: 90.0,
            invert: false,
        };
        let mut axis = AxisState::new(cfg, Box::new(MockPwm::new()));
        axis.target_deg = 150.0;
        for _ in 0..100 {
            let moving = axis.step(0.02, 120.0, 360.0, false);
            assert!(axis.current_deg <= 150.01);
            if !moving {
                break;
            }
        }
        assert!((axis.current_deg - 150.0).abs() < 0.05);
    }
}

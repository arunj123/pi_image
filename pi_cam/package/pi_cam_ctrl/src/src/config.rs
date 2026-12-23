use std::collections::HashMap;
use std::fs;
use std::path::Path;

#[derive(Debug, Clone, Copy, PartialEq, Eq)]
pub enum StreamMode {
    /// Mode A (default): Hardware H.264 -> RTSP/WebRTC/HLS via MediaMTX
    WebRtc,
    /// Mode B: Pure-Rust hardware MJPEG over HTTP (/stream.mjpeg)
    Mjpeg,
}

impl StreamMode {
    pub fn as_str(&self) -> &'static str {
        match self {
            StreamMode::WebRtc => "webrtc",
            StreamMode::Mjpeg => "mjpeg",
        }
    }

    pub fn from_str(s: &str) -> Option<Self> {
        match s.trim().to_ascii_lowercase().as_str() {
            "webrtc" | "rtsp" | "h264" | "a" => Some(StreamMode::WebRtc),
            "mjpeg" | "http" | "b" => Some(StreamMode::Mjpeg),
            _ => None,
        }
    }
}

#[derive(Debug, Clone)]
pub struct AxisConfig {
    pub pwm_channel: u32,
    pub min_us: u32,
    pub max_us: u32,
    pub min_deg: f32,
    pub max_deg: f32,
    pub home_deg: f32,
    pub invert: bool,
}

#[derive(Debug, Clone)]
pub struct CameraConfig {
    pub mode: StreamMode,
    pub width: u32,
    pub height: u32,
    pub fps: u32,
    pub bitrate: u32,
    pub quality: u32,
    pub rotation: u32,
    pub hflip: bool,
    pub vflip: bool,
    /// Libcamera tuning mode: "" / "default", "auto_noir", or explicit .json path
    pub tuning: String,
    /// Night Vision B&W mode: monochrome (saturation=0) + greyworld AWB for 850nm IR LEDs
    pub night_mode: bool,
    /// Optional AWB mode override (e.g. "greyworld", "daylight", "tungsten")
    pub awb: String,
    /// Exposure compensation in EV stops (-4.0..=4.0)
    pub ev: f32,
}

#[derive(Debug, Clone)]
pub struct AppConfig {
    pub http_port: u16,
    pub rtsp_port: u16,
    pub webrtc_port: u16,
    pub hls_port: u16,
    pub rtsp_path: String,
    pub pwm_chip: u32,
    pub pwm_period_ns: u64,
    pub pan: AxisConfig,
    pub tilt: AxisConfig,
    pub max_speed_dps: f32,
    pub accel_dps2: f32,
    pub idle_detach_ms: u64,
    pub camera: CameraConfig,
    pub presets_path: String,
}

impl Default for AppConfig {
    fn default() -> Self {
        Self {
            http_port: 80,
            rtsp_port: 8554,
            webrtc_port: 8889,
            hls_port: 8888,
            rtsp_path: "cam".to_string(),
            pwm_chip: 0,
            pwm_period_ns: 20_000_000, // 50 Hz standard hobby servo period
            pan: AxisConfig {
                pwm_channel: 0, // GPIO 12 (PWM0)
                min_us: 500,
                max_us: 2500,
                min_deg: 0.0,
                max_deg: 180.0,
                home_deg: 90.0,
                invert: false,
            },
            tilt: AxisConfig {
                pwm_channel: 1, // GPIO 13 (PWM1)
                min_us: 500,
                max_us: 2500,
                min_deg: 20.0,
                max_deg: 160.0,
                home_deg: 90.0,
                invert: false,
            },
            max_speed_dps: 120.0,
            accel_dps2: 360.0,
            idle_detach_ms: 1500,
            camera: CameraConfig {
                mode: StreamMode::WebRtc,
                width: 1280,
                height: 720,
                fps: 30,
                bitrate: 2_500_000,
                quality: 80,
                rotation: 0,
                hflip: false,
                vflip: false,
                tuning: String::new(),
                night_mode: false,
                awb: String::new(),
                ev: 0.0,
            },
            presets_path: "/tmp/presets.json".to_string(),
        }
    }
}

impl AppConfig {
    pub fn load_from_file<P: AsRef<Path>>(path: P) -> Self {
        let mut cfg = Self::default();
        let Ok(content) = fs::read_to_string(path) else {
            return cfg;
        };
        let map = parse_kv(&content);

        if let Some(v) = get_u16(&map, "HTTP_PORT") {
            cfg.http_port = v;
        }
        if let Some(v) = get_u16(&map, "RTSP_PORT") {
            cfg.rtsp_port = v;
        }
        if let Some(v) = get_u16(&map, "WEBRTC_PORT") {
            cfg.webrtc_port = v;
        }
        if let Some(v) = get_u16(&map, "HLS_PORT") {
            cfg.hls_port = v;
        }
        if let Some(v) = map.get("RTSP_PATH") {
            if !v.is_empty() {
                cfg.rtsp_path = v.trim_start_matches('/').to_string();
            }
        }
        if let Some(v) = get_u32(&map, "PWM_CHIP") {
            cfg.pwm_chip = v;
        }
        if let Some(v) = get_u64(&map, "PWM_PERIOD_NS") {
            if v >= 5_000_000 && v <= 50_000_000 {
                cfg.pwm_period_ns = v;
            }
        }

        // Pan axis
        if let Some(v) = get_u32(&map, "PAN_PWM_CH") {
            cfg.pan.pwm_channel = v;
        }
        if let Some(v) = get_u32(&map, "PAN_MIN_US") {
            cfg.pan.min_us = v;
        }
        if let Some(v) = get_u32(&map, "PAN_MAX_US") {
            cfg.pan.max_us = v;
        }
        if let Some(v) = get_f32(&map, "PAN_MIN_DEG") {
            cfg.pan.min_deg = v;
        }
        if let Some(v) = get_f32(&map, "PAN_MAX_DEG") {
            cfg.pan.max_deg = v;
        }
        if let Some(v) = get_f32(&map, "PAN_HOME_DEG") {
            cfg.pan.home_deg = v;
        }
        if let Some(v) = get_bool(&map, "PAN_INVERT") {
            cfg.pan.invert = v;
        }

        // Tilt axis
        if let Some(v) = get_u32(&map, "TILT_PWM_CH") {
            cfg.tilt.pwm_channel = v;
        }
        if let Some(v) = get_u32(&map, "TILT_MIN_US") {
            cfg.tilt.min_us = v;
        }
        if let Some(v) = get_u32(&map, "TILT_MAX_US") {
            cfg.tilt.max_us = v;
        }
        if let Some(v) = get_f32(&map, "TILT_MIN_DEG") {
            cfg.tilt.min_deg = v;
        }
        if let Some(v) = get_f32(&map, "TILT_MAX_DEG") {
            cfg.tilt.max_deg = v;
        }
        if let Some(v) = get_f32(&map, "TILT_HOME_DEG") {
            cfg.tilt.home_deg = v;
        }
        if let Some(v) = get_bool(&map, "TILT_INVERT") {
            cfg.tilt.invert = v;
        }

        // Motion dynamics
        if let Some(v) = get_f32(&map, "SERVO_MAX_SPEED_DPS") {
            cfg.max_speed_dps = v.clamp(10.0, 600.0);
        }
        if let Some(v) = get_f32(&map, "SERVO_ACCEL_DPS2") {
            cfg.accel_dps2 = v.clamp(20.0, 2000.0);
        }
        if let Some(v) = get_u64(&map, "SERVO_IDLE_DETACH_MS") {
            cfg.idle_detach_ms = v;
        }

        // Camera settings
        if let Some(v) = map.get("STREAM_MODE").and_then(|s| StreamMode::from_str(s)) {
            cfg.camera.mode = v;
        }
        if let Some(v) = get_u32(&map, "CAM_WIDTH") {
            cfg.camera.width = v.clamp(320, 1920);
        }
        if let Some(v) = get_u32(&map, "CAM_HEIGHT") {
            cfg.camera.height = v.clamp(240, 1080);
        }
        if let Some(v) = get_u32(&map, "CAM_FPS") {
            cfg.camera.fps = v.clamp(5, 60);
        }
        if let Some(v) = get_u32(&map, "CAM_BITRATE") {
            cfg.camera.bitrate = v.clamp(250_000, 15_000_000);
        }
        if let Some(v) = get_u32(&map, "CAM_QUALITY") {
            cfg.camera.quality = v.clamp(20, 95);
        }
        if let Some(v) = get_u32(&map, "CAM_ROTATION") {
            if v == 0 || v == 180 {
                cfg.camera.rotation = v;
            }
        }
        if let Some(v) = get_bool(&map, "CAM_HFLIP") {
            cfg.camera.hflip = v;
        }
        if let Some(v) = get_bool(&map, "CAM_VFLIP") {
            cfg.camera.vflip = v;
        }
        if let Some(v) = map.get("CAM_TUNING") {
            cfg.camera.tuning = v.trim().to_string();
        }
        if let Some(v) = get_bool(&map, "CAM_NIGHT_MODE") {
            cfg.camera.night_mode = v;
        }
        if let Some(v) = map.get("CAM_AWB") {
            cfg.camera.awb = v.trim().to_ascii_lowercase();
        }
        if let Some(v) = get_f32(&map, "CAM_EV") {
            cfg.camera.ev = v.clamp(-4.0, 4.0);
        }
        if let Some(v) = map.get("PRESETS_FILE") {
            if !v.is_empty() {
                cfg.presets_path = v.clone();
            }
        }

        cfg
    }
}

pub fn parse_kv(content: &str) -> HashMap<String, String> {
    let mut map = HashMap::new();
    for raw_line in content.lines() {
        let line = raw_line.trim();
        if line.is_empty() || line.starts_with('#') {
            continue;
        }
        if let Some((k, v)) = line.split_once('=') {
            let key = k.trim().to_string();
            // Strip inline comments not inside quotes
            let val_raw = v.split('#').next().unwrap_or("").trim();
            let val = val_raw
                .trim_matches('"')
                .trim_matches('\'')
                .to_string();
            if !key.is_empty() {
                map.insert(key, val);
            }
        }
    }
    map
}

fn get_u16(m: &HashMap<String, String>, k: &str) -> Option<u16> {
    m.get(k)?.parse().ok()
}

fn get_u32(m: &HashMap<String, String>, k: &str) -> Option<u32> {
    m.get(k)?.parse().ok()
}

fn get_u64(m: &HashMap<String, String>, k: &str) -> Option<u64> {
    m.get(k)?.parse().ok()
}

fn get_f32(m: &HashMap<String, String>, k: &str) -> Option<f32> {
    m.get(k)?.parse().ok()
}

fn get_bool(m: &HashMap<String, String>, k: &str) -> Option<bool> {
    match m.get(k)?.trim().to_ascii_lowercase().as_str() {
        "1" | "true" | "yes" | "on" => Some(true),
        "0" | "false" | "no" | "off" => Some(false),
        _ => None,
    }
}

#[cfg(test)]
mod tests {
    use super::*;

    #[test]
    fn parse_kv_handles_comments_and_quotes() {
        let input = r#"
            # Comment line
            STREAM_MODE=mjpeg # inline comment
            CAM_WIDTH="1920"
            PAN_INVERT=1
        "#;
        let map = parse_kv(input);
        assert_eq!(map.get("STREAM_MODE").unwrap(), "mjpeg");
        assert_eq!(map.get("CAM_WIDTH").unwrap(), "1920");
        assert_eq!(get_bool(&map, "PAN_INVERT"), Some(true));
    }

    #[test]
    fn stream_mode_parsing() {
        assert_eq!(StreamMode::from_str("webrtc"), Some(StreamMode::WebRtc));
        assert_eq!(StreamMode::from_str("mjpeg"), Some(StreamMode::Mjpeg));
        assert_eq!(StreamMode::from_str("invalid"), None);
    }
}

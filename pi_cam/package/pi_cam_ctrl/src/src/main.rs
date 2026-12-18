mod camera;
mod config;
mod h264_rtsp;
mod presets;
mod pwm;
mod server;
mod servo;
mod telemetry;
mod ws;

use std::env;
use std::sync::Arc;

use camera::CameraManager;
use config::AppConfig;
use presets::PresetStore;
use server::AppState;
use servo::ServoController;

fn main() {
    let mut config_path = "/tmp/cam.conf".to_string();
    let mut port_override: Option<u16> = None;

    let mut args = env::args().skip(1);
    while let Some(arg) = args.next() {
        match arg.as_str() {
            "--config" | "-c" => {
                if let Some(p) = args.next() {
                    config_path = p;
                }
            }
            "--port" | "-p" => {
                if let Some(v) = args.next().and_then(|s| s.parse().ok()) {
                    port_override = Some(v);
                }
            }
            "--help" | "-h" => {
                println!("pi-cam-ctrl [--config /tmp/cam.conf] [--port 80]");
                return;
            }
            _ => {}
        }
    }

    let mut cfg = AppConfig::load_from_file(&config_path);
    if let Some(p) = port_override {
        cfg.http_port = p;
    }

    eprintln!(
        "[PI-CAM] Starting pi-cam-ctrl (mode={}, {}x{}@{}fps, pwm=chip{}:ch{}/ch{})",
        cfg.camera.mode.as_str(),
        cfg.camera.width,
        cfg.camera.height,
        cfg.camera.fps,
        cfg.pwm_chip,
        cfg.pan.pwm_channel,
        cfg.tilt.pwm_channel
    );

    let servo = ServoController::start(&cfg);
    let camera = CameraManager::start(&cfg);
    let presets = PresetStore::load(&cfg.presets_path);

    let state = AppState {
        cfg: Arc::new(cfg),
        servo,
        camera,
        presets,
    };

    if let Err(e) = server::serve(state) {
        eprintln!("[PI-CAM] Fatal HTTP server error: {}", e);
        std::process::exit(1);
    }
}

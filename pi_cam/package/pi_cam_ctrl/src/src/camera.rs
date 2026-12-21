use std::io::{BufRead, BufReader, Read};
use std::path::Path;
use std::process::{Child, Command, Stdio};
use std::sync::atomic::{AtomicBool, AtomicU64, Ordering};
use std::sync::{Arc, Condvar, Mutex};
use std::thread;
use std::time::{Duration, Instant};

use crate::config::{AppConfig, CameraConfig, StreamMode};
use crate::h264_rtsp::stream_h264_to_rtsp;

/// Zero-copy MJPEG frame hub: holds latest JPEG frame in Arc<Vec<u8>>
/// so N HTTP clients stream directly from the same allocation without copying.
pub struct MjpegHub {
    state: Mutex<(u64, Option<Arc<Vec<u8>>>)>,
    notify: Condvar,
}

impl MjpegHub {
    pub fn new() -> Self {
        Self {
            state: Mutex::new((0, None)),
            notify: Condvar::new(),
        }
    }

    pub fn publish(&self, frame: Vec<u8>) {
        let mut guard = self.state.lock().unwrap();
        guard.0 = guard.0.wrapping_add(1);
        guard.1 = Some(Arc::new(frame));
        self.notify.notify_all();
    }

    pub fn clear(&self) {
        let mut guard = self.state.lock().unwrap();
        guard.1 = None;
    }

    pub fn latest(&self) -> Option<(u64, Arc<Vec<u8>>)> {
        let guard = self.state.lock().unwrap();
        guard.1.as_ref().map(|f| (guard.0, Arc::clone(f)))
    }

    pub fn wait_next(&self, last_seq: u64, timeout: Duration) -> Option<(u64, Arc<Vec<u8>>)> {
        let guard = self.state.lock().unwrap();
        let (guard, _) = self
            .notify
            .wait_timeout_while(guard, timeout, |s| s.0 == last_seq)
            .unwrap();
        if guard.0 != last_seq {
            guard.1.as_ref().map(|f| (guard.0, Arc::clone(f)))
        } else {
            None
        }
    }
}

#[derive(Clone)]
pub struct CameraManager {
    config: Arc<Mutex<CameraConfig>>,
    rtsp_port: u16,
    rtsp_path: String,
    pub mjpeg_hub: Arc<MjpegHub>,
    generation: Arc<AtomicU64>,
    running: Arc<AtomicBool>,
    frame_counter: Arc<AtomicU64>,
    last_error: Arc<Mutex<Option<String>>>,
}

impl CameraManager {
    pub fn start(cfg: &AppConfig) -> Self {
        let mgr = Self {
            config: Arc::new(Mutex::new(cfg.camera.clone())),
            rtsp_port: cfg.rtsp_port,
            rtsp_path: cfg.rtsp_path.clone(),
            mjpeg_hub: Arc::new(MjpegHub::new()),
            generation: Arc::new(AtomicU64::new(1)),
            running: Arc::new(AtomicBool::new(false)),
            frame_counter: Arc::new(AtomicU64::new(0)),
            last_error: Arc::new(Mutex::new(None)),
        };

        let bg = mgr.clone();
        thread::Builder::new()
            .name("cam-supervisor".to_string())
            .spawn(move || bg.supervisor_loop())
            .expect("failed to spawn camera supervisor thread");

        mgr
    }

    pub fn config(&self) -> CameraConfig {
        self.config.lock().unwrap().clone()
    }

    pub fn update_config<F: FnOnce(&mut CameraConfig)>(&self, f: F) -> CameraConfig {
        let updated = {
            let mut guard = self.config.lock().unwrap();
            f(&mut guard);
            guard.clone()
        };
        self.mjpeg_hub.clear();
        self.set_error(None);
        self.generation.fetch_add(1, Ordering::SeqCst);
        updated
    }

    pub fn is_running(&self) -> bool {
        self.running.load(Ordering::Relaxed)
    }

    pub fn frame_count(&self) -> u64 {
        self.frame_counter.load(Ordering::Relaxed)
    }

    pub fn last_error(&self) -> Option<String> {
        self.last_error.lock().unwrap().clone()
    }

    fn set_error(&self, err: Option<String>) {
        *self.last_error.lock().unwrap() = err;
    }

    fn sleep_interruptible(&self, secs: u64, gen: u64) {
        let deadline = Instant::now() + Duration::from_secs(secs);
        while Instant::now() < deadline {
            if self.generation.load(Ordering::SeqCst) != gen {
                break;
            }
            thread::sleep(Duration::from_millis(200));
        }
    }

    fn supervisor_loop(&self) {
        let mut backoff_secs: u64 = 2;

        loop {
            let gen = self.generation.load(Ordering::SeqCst);
            let cfg = self.config();

            let Some(bin) = find_camera_binary() else {
                self.running.store(false, Ordering::Relaxed);
                let msg = "Camera binary (rpicam-vid/libcamera-vid) not found".to_string();
                eprintln!("[CAM] {} (retrying in {}s)", msg, backoff_secs);
                self.set_error(Some(msg));
                self.sleep_interruptible(backoff_secs, gen);
                backoff_secs = (backoff_secs * 2).min(30);
                continue;
            };

            let mut cmd = Command::new(bin);
            cmd.args([
                "-t",
                "0",
                "--nopreview",
                "--flush",
                "--width",
                &cfg.width.to_string(),
                "--height",
                &cfg.height.to_string(),
                "--framerate",
                &cfg.fps.to_string(),
                "--rotation",
                &cfg.rotation.to_string(),
                "-o",
                "-",
            ]);

            if cfg.hflip {
                cmd.arg("--hflip");
            }
            if cfg.vflip {
                cmd.arg("--vflip");
            }

            match cfg.mode {
                StreamMode::WebRtc => {
                    cmd.args([
                        "--codec",
                        "h264",
                        "--profile",
                        "baseline",
                        "--level",
                        "4.1",
                        "--inline",
                        "--intra",
                        &cfg.fps.to_string(),
                        "--bitrate",
                        &cfg.bitrate.to_string(),
                    ]);
                }
                StreamMode::Mjpeg => {
                    cmd.args(["--codec", "mjpeg", "--quality", &cfg.quality.to_string()]);
                }
            }

            cmd.stdout(Stdio::piped()).stderr(Stdio::piped());

            let mut child: Child = match cmd.spawn() {
                Ok(c) => c,
                Err(e) => {
                    let msg = format!("Failed to spawn {}: {}", bin, e);
                    eprintln!("[CAM] {} (retrying in {}s)", msg, backoff_secs);
                    self.running.store(false, Ordering::Relaxed);
                    self.set_error(Some(msg));
                    self.sleep_interruptible(backoff_secs, gen);
                    backoff_secs = (backoff_secs * 2).min(30);
                    continue;
                }
            };

            let started_at = Instant::now();
            let frames_before = self.frame_counter.load(Ordering::Relaxed);
            self.running.store(true, Ordering::Relaxed);
            eprintln!(
                "[CAM] Started {} ({} {}x{}@{}fps)",
                bin,
                cfg.mode.as_str(),
                cfg.width,
                cfg.height,
                cfg.fps
            );

            // Capture and log stderr lines from rpicam-vid so failures are visible in logs & /api/status
            let stderr_handle = child.stderr.take().map(|stderr| {
                thread::Builder::new()
                    .name("cam-stderr".to_string())
                    .spawn(move || {
                        let reader = BufReader::new(stderr);
                        let mut best_err: Option<String> = None;
                        let mut last_line: Option<String> = None;
                        for line in reader.lines().map_while(Result::ok) {
                            let trimmed = line.trim();
                            if trimmed.is_empty() {
                                continue;
                            }
                            eprintln!("[CAM-ERR] {}", trimmed);
                            let lower = trimmed.to_ascii_lowercase();
                            if lower.contains("error") || lower.contains("no cameras available") {
                                best_err = Some(trimmed.to_string());
                            }
                            last_line = Some(trimmed.to_string());
                        }
                        best_err.or(last_line)
                    })
                    .ok()
            }).flatten();

            let stop_flag = Arc::new(AtomicBool::new(false));
            let gen_ref = Arc::clone(&self.generation);
            let stop_watcher = Arc::clone(&stop_flag);
            let frames_ref = Arc::clone(&self.frame_counter);
            let err_ref = Arc::clone(&self.last_error);
            let child_id = child.id();

            // Watchdog thread kills child immediately on config/mode change and clears last_error once frames flow
            let watcher = thread::spawn(move || {
                let mut cleared = false;
                while !stop_watcher.load(Ordering::Relaxed) {
                    if !cleared && frames_ref.load(Ordering::Relaxed) > frames_before {
                        *err_ref.lock().unwrap() = None;
                        cleared = true;
                    }
                    if gen_ref.load(Ordering::SeqCst) != gen {
                        stop_watcher.store(true, Ordering::SeqCst);
                        let _ = Command::new("kill")
                            .args(["-TERM", &child_id.to_string()])
                            .status();
                        break;
                    }
                    thread::sleep(Duration::from_millis(100));
                }
            });

            if let Some(stdout) = child.stdout.take() {
                match cfg.mode {
                    StreamMode::WebRtc => {
                        let _ = stream_h264_to_rtsp(
                            stdout,
                            self.rtsp_port,
                            &self.rtsp_path,
                            cfg.fps,
                            &stop_flag,
                            &self.frame_counter,
                        );
                    }
                    StreamMode::Mjpeg => {
                        stream_mjpeg_to_hub(
                            stdout,
                            &self.mjpeg_hub,
                            &stop_flag,
                            &self.frame_counter,
                        );
                    }
                }
            }

            stop_flag.store(true, Ordering::SeqCst);
            let config_changed = self.generation.load(Ordering::SeqCst) != gen;
            if config_changed {
                let _ = child.kill();
            }
            let exit_code = match child.wait() {
                Ok(status) => status.code(),
                Err(_) => {
                    let _ = child.kill();
                    let _ = child.wait();
                    None
                }
            };
            let _ = watcher.join();
            let stderr_summary = stderr_handle.and_then(|h| h.join().ok()).flatten();

            self.running.store(false, Ordering::Relaxed);
            self.mjpeg_hub.clear();

            if config_changed {
                backoff_secs = 2;
                continue;
            }

            let frames_produced = self.frame_counter.load(Ordering::Relaxed) > frames_before;
            if frames_produced || started_at.elapsed() >= Duration::from_secs(10) {
                backoff_secs = 2;
            }

            let err_msg = format_camera_error(exit_code, stderr_summary.as_deref());
            eprintln!(
                "[CAM] {} stopped: {} (retrying in {}s)",
                bin, err_msg, backoff_secs
            );
            self.set_error(Some(err_msg));

            self.sleep_interruptible(backoff_secs, gen);
            backoff_secs = (backoff_secs * 2).min(30);
        }
    }
}

pub fn format_camera_error(exit_code: Option<i32>, stderr_line: Option<&str>) -> String {
    if let Some(line) = stderr_line.map(str::trim).filter(|s| !s.is_empty()) {
        if line.to_ascii_lowercase().contains("no cameras available") {
            return "No camera detected (no cameras available)".to_string();
        }
        return match exit_code {
            Some(code) => format!("{} (exit {})", line, code),
            None => line.to_string(),
        };
    }
    match exit_code {
        Some(code) => format!("Camera process exited (code {})", code),
        None => "Camera stream stopped unexpectedly".to_string(),
    }
}

fn find_camera_binary() -> Option<&'static str> {
    for candidate in [
        "/usr/bin/rpicam-vid",
        "/usr/bin/libcamera-vid",
        "/usr/local/bin/rpicam-vid",
        "/usr/local/bin/libcamera-vid",
    ] {
        if Path::new(candidate).exists() {
            return Some(candidate);
        }
    }
    None
}

/// Extracts complete JPEG frames (SOI 0xFFD8 .. EOI 0xFFD9) from `rpicam-vid --codec mjpeg`
/// and publishes each frame into `MjpegHub` for zero-copy multi-client fanout.
pub fn stream_mjpeg_to_hub<R: Read>(
    mut reader: R,
    hub: &MjpegHub,
    stop: &Arc<AtomicBool>,
    frame_counter: &Arc<AtomicU64>,
) {
    let mut read_buf = vec![0u8; 64 * 1024];
    let mut acc = Vec::with_capacity(256 * 1024);

    while !stop.load(Ordering::Relaxed) {
        let Ok(n) = reader.read(&mut read_buf) else {
            break;
        };
        if n == 0 {
            break;
        }
        acc.extend_from_slice(&read_buf[..n]);

        while let Some((soi, eoi)) = find_jpeg_frame(&acc) {
            let frame = acc[soi..eoi].to_vec();
            hub.publish(frame);
            frame_counter.fetch_add(1, Ordering::Relaxed);
            acc.drain(..eoi);
        }

        if acc.len() > 2 * 1024 * 1024 {
            acc.clear();
        }
    }
}

pub fn find_jpeg_frame(buf: &[u8]) -> Option<(usize, usize)> {
    let soi = buf.windows(2).position(|w| w == [0xFF, 0xD8])?;
    let rel_eoi = buf[soi + 2..].windows(2).position(|w| w == [0xFF, 0xD9])?;
    Some((soi, soi + 2 + rel_eoi + 2))
}

#[cfg(test)]
mod tests {
    use super::*;

    #[test]
    fn extracts_jpeg_frames_from_stream() {
        let data = [
            0x00, 0xFF, 0xD8, 0x01, 0x02, 0xFF, 0xD9, // frame 1
            0xFF, 0xD8, 0xAA, 0xBB, 0xFF, 0xD9, // frame 2
        ];
        let (s1, e1) = find_jpeg_frame(&data).unwrap();
        assert_eq!(&data[s1..e1], &[0xFF, 0xD8, 0x01, 0x02, 0xFF, 0xD9]);
        let (s2, e2) = find_jpeg_frame(&data[e1..]).unwrap();
        assert_eq!(&data[e1 + s2..e1 + e2], &[0xFF, 0xD8, 0xAA, 0xBB, 0xFF, 0xD9]);
    }

    #[test]
    fn formats_camera_errors_cleanly() {
        assert_eq!(
            format_camera_error(Some(255), Some("ERROR: *** no cameras available ***")),
            "No camera detected (no cameras available)"
        );
        assert_eq!(
            format_camera_error(Some(1), Some("ERROR: failed to open device")),
            "ERROR: failed to open device (exit 1)"
        );
        assert_eq!(
            format_camera_error(Some(255), None),
            "Camera process exited (code 255)"
        );
    }

    #[test]
    fn mjpeg_hub_clears_stale_frame() {
        let hub = MjpegHub::new();
        hub.publish(vec![0xFF, 0xD8, 0xFF, 0xD9]);
        assert!(hub.latest().is_some());
        hub.clear();
        assert!(hub.latest().is_none());
    }
}

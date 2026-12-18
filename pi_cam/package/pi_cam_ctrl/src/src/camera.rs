use std::io::Read;
use std::path::Path;
use std::process::{Child, Command, Stdio};
use std::sync::atomic::{AtomicBool, AtomicU64, Ordering};
use std::sync::{Arc, Condvar, Mutex};
use std::thread;
use std::time::Duration;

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

    pub fn latest(&self) -> Option<Arc<Vec<u8>>> {
        self.state.lock().unwrap().1.clone()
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
        self.generation.fetch_add(1, Ordering::SeqCst);
        updated
    }

    pub fn is_running(&self) -> bool {
        self.running.load(Ordering::Relaxed)
    }

    pub fn frame_count(&self) -> u64 {
        self.frame_counter.load(Ordering::Relaxed)
    }

    fn supervisor_loop(&self) {
        loop {
            let gen = self.generation.load(Ordering::SeqCst);
            let cfg = self.config();

            let Some(bin) = find_camera_binary() else {
                self.running.store(false, Ordering::Relaxed);
                thread::sleep(Duration::from_secs(3));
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

            cmd.stdout(Stdio::piped()).stderr(Stdio::null());

            let mut child: Child = match cmd.spawn() {
                Ok(c) => c,
                Err(e) => {
                    eprintln!("[CAM] Failed to spawn {}: {}", bin, e);
                    self.running.store(false, Ordering::Relaxed);
                    thread::sleep(Duration::from_secs(2));
                    continue;
                }
            };

            self.running.store(true, Ordering::Relaxed);
            eprintln!(
                "[CAM] Started {} ({} {}x{}@{}fps)",
                bin,
                cfg.mode.as_str(),
                cfg.width,
                cfg.height,
                cfg.fps
            );

            let stop_flag = Arc::new(AtomicBool::new(false));
            let gen_ref = Arc::clone(&self.generation);
            let stop_watcher = Arc::clone(&stop_flag);
            let child_id = child.id();

            // Watchdog thread kills child immediately on config/mode change
            let watcher = thread::spawn(move || {
                while !stop_watcher.load(Ordering::Relaxed) {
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
            let _ = child.kill();
            let _ = child.wait();
            let _ = watcher.join();
            self.running.store(false, Ordering::Relaxed);

            // Fast restart on config change, gentle backoff on error/no camera
            if self.generation.load(Ordering::SeqCst) == gen {
                thread::sleep(Duration::from_secs(2));
            }
        }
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
}

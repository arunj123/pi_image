use std::collections::HashMap;
use std::io::{self, BufRead, BufReader, Read, Write};
use std::net::{TcpListener, TcpStream};
use std::sync::Arc;
use std::thread;
use std::time::Duration;

use crate::camera::CameraManager;
use crate::config::{AppConfig, StreamMode};
use crate::presets::PresetStore;
use crate::servo::ServoController;
use crate::telemetry::read_telemetry;
use crate::ws::{compute_accept_key, read_frame, write_pong_frame, write_text_frame, WsFrame};

const INDEX_HTML: &str = include_str!("web/index.html");

#[derive(Clone)]
pub struct AppState {
    pub cfg: Arc<AppConfig>,
    pub servo: ServoController,
    pub camera: CameraManager,
    pub presets: PresetStore,
}

pub fn serve(state: AppState) -> io::Result<()> {
    let addr = format!("0.0.0.0:{}", state.cfg.http_port);
    let listener = TcpListener::bind(&addr)?;
    eprintln!("[HTTP] Listening on http://{}", addr);

    for stream in listener.incoming() {
        let Ok(stream) = stream else { continue };
        let st = state.clone();
        thread::spawn(move || {
            let _ = handle_connection(stream, st);
        });
    }
    Ok(())
}

fn handle_connection(mut stream: TcpStream, state: AppState) -> io::Result<()> {
    stream.set_nodelay(true)?;
    stream.set_read_timeout(Some(Duration::from_secs(10)))?;
    stream.set_write_timeout(Some(Duration::from_secs(10)))?;

    let mut reader = BufReader::new(stream.try_clone()?);
    let mut req_line = String::new();
    if reader.read_line(&mut req_line)? == 0 {
        return Ok(());
    }

    let parts: Vec<&str> = req_line.split_whitespace().collect();
    if parts.len() < 2 {
        return write_response(&mut stream, "400 Bad Request", "text/plain", b"Bad Request");
    }
    let method = parts[0];
    let raw_path = parts[1];
    let path = raw_path.split('?').next().unwrap_or(raw_path);

    let mut headers = HashMap::new();
    loop {
        let mut line = String::new();
        let n = reader.read_line(&mut line)?;
        if n == 0 || line == "\r\n" || line == "\n" {
            break;
        }
        if let Some((k, v)) = line.split_once(':') {
            headers.insert(k.trim().to_ascii_lowercase(), v.trim().to_string());
        }
    }

    // WebSocket upgrade on /ws/control
    if path == "/ws/control" {
        if let Some(ws_key) = headers.get("sec-websocket-key") {
            let accept = compute_accept_key(ws_key);
            let resp = format!(
                "HTTP/1.1 101 Switching Protocols\r\n\
                 Upgrade: websocket\r\n\
                 Connection: Upgrade\r\n\
                 Sec-WebSocket-Accept: {}\r\n\
                 \r\n",
                accept
            );
            stream.write_all(resp.as_bytes())?;
            stream.flush()?;
            return handle_websocket(reader, stream, state);
        }
        return write_response(&mut stream, "400 Bad Request", "text/plain", b"Missing WS key");
    }

    // Read body if present
    let content_len = headers
        .get("content-length")
        .and_then(|v| v.parse::<usize>().ok())
        .unwrap_or(0)
        .min(32 * 1024);
    let mut body = vec![0u8; content_len];
    if content_len > 0 {
        reader.read_exact(&mut body)?;
    }
    let body_str = String::from_utf8_lossy(&body);

    match (method, path) {
        ("GET", "/") | ("GET", "/index.html") => {
            write_response(&mut stream, "200 OK", "text/html; charset=utf-8", INDEX_HTML.as_bytes())
        }
        ("GET", "/api/status") => {
            let json = build_status_json(&state);
            write_response(&mut stream, "200 OK", "application/json", json.as_bytes())
        }
        ("POST", "/api/servo") => {
            apply_servo_json(&state.servo, &body_str);
            let json = build_status_json(&state);
            write_response(&mut stream, "200 OK", "application/json", json.as_bytes())
        }
        ("POST", "/api/home") => {
            state.servo.home();
            let json = build_status_json(&state);
            write_response(&mut stream, "200 OK", "application/json", json.as_bytes())
        }
        ("POST", "/api/stop") => {
            state.servo.stop();
            let json = build_status_json(&state);
            write_response(&mut stream, "200 OK", "application/json", json.as_bytes())
        }
        ("POST", "/api/camera") => {
            apply_camera_json(&state.camera, &body_str);
            let json = build_status_json(&state);
            write_response(&mut stream, "200 OK", "application/json", json.as_bytes())
        }
        ("GET", "/api/presets") => {
            let json = build_presets_json(&state.presets);
            write_response(&mut stream, "200 OK", "application/json", json.as_bytes())
        }
        ("POST", "/api/presets") => {
            if let Some(name) = json_get_str(&body_str, "name") {
                let snap = state.servo.snapshot();
                let pan = json_get_f32(&body_str, "pan").unwrap_or(snap.pan_deg);
                let tilt = json_get_f32(&body_str, "tilt").unwrap_or(snap.tilt_deg);
                state.presets.upsert(&name, pan, tilt);
            }
            let json = build_presets_json(&state.presets);
            write_response(&mut stream, "200 OK", "application/json", json.as_bytes())
        }
        ("DELETE", "/api/presets") => {
            if let Some(name) = json_get_str(&body_str, "name") {
                state.presets.remove(&name);
            }
            let json = build_presets_json(&state.presets);
            write_response(&mut stream, "200 OK", "application/json", json.as_bytes())
        }
        ("GET", "/stream.mjpeg") => handle_mjpeg_stream(stream, state),
        ("GET", "/snapshot.jpg") => {
            if let Some((_, frame)) = state.camera.mjpeg_hub.latest() {
                write_response(&mut stream, "200 OK", "image/jpeg", &frame)
            } else {
                let msg = state
                    .camera
                    .last_error()
                    .unwrap_or_else(|| "Snapshot available in MJPEG mode once camera starts".to_string());
                write_response(&mut stream, "503 Service Unavailable", "text/plain", msg.as_bytes())
            }
        }
        _ => write_response(&mut stream, "404 Not Found", "text/plain", b"Not Found"),
    }
}

fn handle_mjpeg_stream(mut stream: TcpStream, state: AppState) -> io::Result<()> {
    // Wait briefly for the first JPEG frame before committing to HTTP 200 OK.
    // If no camera is attached or rpicam-vid reports an error, fail fast with 503.
    let deadline = std::time::Instant::now() + Duration::from_secs(3);
    let initial = loop {
        if let Some(item) = state.camera.mjpeg_hub.latest() {
            break Some(item);
        }
        if state.camera.config().mode != StreamMode::Mjpeg {
            return write_response(
                &mut stream,
                "503 Service Unavailable",
                "text/plain",
                b"Camera is not in MJPEG mode",
            );
        }
        if !state.camera.is_running() {
            if let Some(err) = state.camera.last_error() {
                return write_response(
                    &mut stream,
                    "503 Service Unavailable",
                    "text/plain",
                    err.as_bytes(),
                );
            }
        }
        if std::time::Instant::now() >= deadline {
            break None;
        }
        if let Some(item) = state.camera.mjpeg_hub.wait_next(0, Duration::from_millis(200)) {
            break Some(item);
        }
    };

    let Some((mut seq, first_frame)) = initial else {
        let msg = state
            .camera
            .last_error()
            .unwrap_or_else(|| "No MJPEG frames available from camera".to_string());
        return write_response(
            &mut stream,
            "503 Service Unavailable",
            "text/plain",
            msg.as_bytes(),
        );
    };

    stream.set_write_timeout(Some(Duration::from_secs(5)))?;
    let header = "HTTP/1.1 200 OK\r\n\
                  Content-Type: multipart/x-mixed-replace; boundary=frame\r\n\
                  Cache-Control: no-store, no-cache, must-revalidate\r\n\
                  Connection: close\r\n\
                  \r\n";
    stream.write_all(header.as_bytes())?;

    let write_frame = |s: &mut TcpStream, frame: &[u8]| -> io::Result<()> {
        let part_hdr = format!(
            "--frame\r\nContent-Type: image/jpeg\r\nContent-Length: {}\r\n\r\n",
            frame.len()
        );
        s.write_all(part_hdr.as_bytes())?;
        s.write_all(frame)?;
        s.write_all(b"\r\n")?;
        s.flush()
    };

    write_frame(&mut stream, &first_frame)?;

    loop {
        if state.camera.config().mode != StreamMode::Mjpeg {
            break;
        }
        if let Some((next_seq, frame)) =
            state.camera.mjpeg_hub.wait_next(seq, Duration::from_secs(2))
        {
            seq = next_seq;
            write_frame(&mut stream, &frame)?;
        } else if !state.camera.is_running() && state.camera.last_error().is_some() {
            break;
        }
    }
    Ok(())
}

fn handle_websocket(
    mut reader: BufReader<TcpStream>,
    mut writer: TcpStream,
    state: AppState,
) -> io::Result<()> {
    let _ = writer.set_read_timeout(None);
    let _ = reader.get_ref().set_read_timeout(Some(Duration::from_millis(250)));

    // Push initial status immediately
    let _ = write_text_frame(&mut writer, &build_status_json(&state));

    let mut last_push = std::time::Instant::now();
    loop {
        match read_frame(&mut reader) {
            Ok(Some(WsFrame::Text(txt))) => {
                apply_ws_command(&state, &txt);
                let _ = write_text_frame(&mut writer, &build_status_json(&state));
                last_push = std::time::Instant::now();
            }
            Ok(Some(WsFrame::Ping(p))) => {
                write_pong_frame(&mut writer, &p)?;
            }
            Ok(Some(WsFrame::Pong(_))) => {}
            Ok(Some(WsFrame::Close)) | Ok(None) => break,
            Err(e)
                if e.kind() == io::ErrorKind::WouldBlock
                    || e.kind() == io::ErrorKind::TimedOut =>
            {
                // Periodic telemetry + servo state push at ~4 Hz
                if last_push.elapsed() >= Duration::from_millis(250) {
                    if write_text_frame(&mut writer, &build_status_json(&state)).is_err() {
                        break;
                    }
                    last_push = std::time::Instant::now();
                }
            }
            Err(_) => break,
        }
    }
    Ok(())
}

fn apply_ws_command(state: &AppState, msg: &str) {
    if let Some(cmd) = json_get_str(msg, "cmd") {
        match cmd.as_str() {
            "home" => {
                state.servo.home();
                return;
            }
            "stop" => {
                state.servo.stop();
                return;
            }
            "jog" => {
                let pan_v = json_get_f32(msg, "pan_vel").unwrap_or(0.0);
                let tilt_v = json_get_f32(msg, "tilt_vel").unwrap_or(0.0);
                state.servo.set_jog(pan_v, tilt_v);
                return;
            }
            "nudge" => {
                let dp = json_get_f32(msg, "d_pan").unwrap_or(0.0);
                let dt = json_get_f32(msg, "d_tilt").unwrap_or(0.0);
                state.servo.nudge(dp, dt);
                return;
            }
            "camera" => {
                apply_camera_json(&state.camera, msg);
                return;
            }
            _ => {}
        }
    }
    apply_servo_json(&state.servo, msg);
}

fn apply_servo_json(servo: &ServoController, body: &str) {
    if json_get_f32(body, "pan_vel").is_some() || json_get_f32(body, "tilt_vel").is_some() {
        let pv = json_get_f32(body, "pan_vel").unwrap_or(0.0);
        let tv = json_get_f32(body, "tilt_vel").unwrap_or(0.0);
        servo.set_jog(pv, tv);
        return;
    }
    if json_get_f32(body, "d_pan").is_some() || json_get_f32(body, "d_tilt").is_some() {
        let dp = json_get_f32(body, "d_pan").unwrap_or(0.0);
        let dt = json_get_f32(body, "d_tilt").unwrap_or(0.0);
        servo.nudge(dp, dt);
        return;
    }
    let pan = json_get_f32(body, "pan");
    let tilt = json_get_f32(body, "tilt");
    if pan.is_some() || tilt.is_some() {
        servo.set_target(pan, tilt);
    }
}

fn apply_camera_json(camera: &CameraManager, body: &str) {
    camera.update_config(|c| {
        if let Some(m) = json_get_str(body, "mode").and_then(|s| StreamMode::from_str(&s)) {
            c.mode = m;
        }
        if let Some(w) = json_get_f32(body, "width") {
            c.width = (w as u32).clamp(320, 1920);
        }
        if let Some(h) = json_get_f32(body, "height") {
            c.height = (h as u32).clamp(240, 1080);
        }
        if let Some(f) = json_get_f32(body, "fps") {
            c.fps = (f as u32).clamp(5, 60);
        }
        if let Some(b) = json_get_f32(body, "bitrate") {
            c.bitrate = (b as u32).clamp(250_000, 15_000_000);
        }
        if let Some(q) = json_get_f32(body, "quality") {
            c.quality = (q as u32).clamp(20, 95);
        }
        if let Some(r) = json_get_f32(body, "rotation") {
            let rv = r as u32;
            if rv == 0 || rv == 180 {
                c.rotation = rv;
            }
        }
        if let Some(hf) = json_get_bool(body, "hflip") {
            c.hflip = hf;
        }
        if let Some(vf) = json_get_bool(body, "vflip") {
            c.vflip = vf;
        }
        if let Some(t) = json_get_str(body, "tuning") {
            c.tuning = t.trim().to_string();
        }
        if let Some(nm) = json_get_bool(body, "night_mode") {
            c.night_mode = nm;
        }
        if let Some(awb) = json_get_str(body, "awb") {
            c.awb = awb.trim().to_ascii_lowercase();
        }
        if let Some(ev) = json_get_f32(body, "ev") {
            c.ev = ev.clamp(-4.0, 4.0);
        }
    });
}

fn build_status_json(state: &AppState) -> String {
    let s = state.servo.snapshot();
    let (pan_min, pan_max, tilt_min, tilt_max) = state.servo.bounds();
    let c = state.camera.config();
    let t = read_telemetry();
    let last_error_json = match state.camera.last_error() {
        Some(err) => format!("\"{}\"", escape_json(&err)),
        None => "null".to_string(),
    };

    format!(
        "{{\"servo\":{{\"pan\":{:.1},\"tilt\":{:.1},\"target_pan\":{:.1},\"target_tilt\":{:.1},\"moving\":{},\"engaged\":{},\"hardware_pwm\":{},\"pan_min\":{:.0},\"pan_max\":{:.0},\"tilt_min\":{:.0},\"tilt_max\":{:.0}}},\
        \"camera\":{{\"mode\":\"{}\",\"width\":{},\"height\":{},\"fps\":{},\"bitrate\":{},\"quality\":{},\"rotation\":{},\"hflip\":{},\"vflip\":{},\"tuning\":\"{}\",\"night_mode\":{},\"awb\":\"{}\",\"ev\":{:.2},\"running\":{},\"frames\":{},\"last_error\":{},\"webrtc_port\":{},\"rtsp_port\":{},\"hls_port\":{},\"rtsp_path\":\"{}\"}},\
        \"telemetry\":{{\"hostname\":\"{}\",\"temp_c\":{:.1},\"mem_used_mb\":{},\"mem_total_mb\":{},\"uptime_s\":{},\"wifi_rssi_dbm\":{}}}}}",
        s.pan_deg,
        s.tilt_deg,
        s.target_pan,
        s.target_tilt,
        s.moving,
        s.engaged,
        s.hardware_pwm,
        pan_min,
        pan_max,
        tilt_min,
        tilt_max,
        c.mode.as_str(),
        c.width,
        c.height,
        c.fps,
        c.bitrate,
        c.quality,
        c.rotation,
        c.hflip,
        c.vflip,
        escape_json(&c.tuning),
        c.night_mode,
        escape_json(&c.awb),
        c.ev,
        state.camera.is_running(),
        state.camera.frame_count(),
        last_error_json,
        state.cfg.webrtc_port,
        state.cfg.rtsp_port,
        state.cfg.hls_port,
        state.cfg.rtsp_path,
        escape_json(&t.hostname),
        t.temp_c,
        t.mem_used_mb,
        t.mem_total_mb,
        t.uptime_s,
        t.wifi_rssi_dbm
    )
}

fn build_presets_json(store: &PresetStore) -> String {
    let list = store.list();
    let mut out = String::from("{\"presets\":[");
    for (idx, p) in list.iter().enumerate() {
        if idx > 0 {
            out.push(',');
        }
        out.push_str(&format!(
            "{{\"name\":\"{}\",\"pan\":{:.1},\"tilt\":{:.1}}}",
            escape_json(&p.name),
            p.pan,
            p.tilt
        ));
    }
    out.push_str("]}");
    out
}

fn escape_json(s: &str) -> String {
    s.replace('\\', "\\\\")
        .replace('"', "\\\"")
        .replace('\n', "\\n")
        .replace('\r', "\\r")
        .replace('\t', "\\t")
}

fn write_response(
    stream: &mut TcpStream,
    status: &str,
    content_type: &str,
    body: &[u8],
) -> io::Result<()> {
    let header = format!(
        "HTTP/1.1 {}\r\n\
         Content-Type: {}\r\n\
         Content-Length: {}\r\n\
         Cache-Control: no-store\r\n\
         Connection: close\r\n\
         \r\n",
        status,
        content_type,
        body.len()
    );
    stream.write_all(header.as_bytes())?;
    stream.write_all(body)?;
    stream.flush()
}

// --- Lightweight zero-dependency flat JSON field extractors ---

pub fn json_get_f32(json: &str, key: &str) -> Option<f32> {
    let rest = find_json_value(json, key)?;
    let end = rest
        .find(|c: char| !(c.is_ascii_digit() || c == '-' || c == '+' || c == '.'))
        .unwrap_or(rest.len());
    rest[..end].parse::<f32>().ok()
}

pub fn json_get_bool(json: &str, key: &str) -> Option<bool> {
    let rest = find_json_value(json, key)?;
    if rest.starts_with("true") {
        Some(true)
    } else if rest.starts_with("false") {
        Some(false)
    } else {
        None
    }
}

pub fn json_get_str(json: &str, key: &str) -> Option<String> {
    let rest = find_json_value(json, key)?;
    if !rest.starts_with('"') {
        return None;
    }
    let inner = &rest[1..];
    let mut out = String::new();
    let mut chars = inner.chars();
    while let Some(c) = chars.next() {
        if c == '"' {
            return Some(out);
        }
        if c == '\\' {
            if let Some(esc) = chars.next() {
                out.push(esc);
            }
        } else {
            out.push(c);
        }
    }
    None
}

fn find_json_value<'a>(json: &'a str, key: &str) -> Option<&'a str> {
    let pattern = format!("\"{}\"", key);
    let idx = json.find(&pattern)?;
    let after_key = &json[idx + pattern.len()..];
    let colon = after_key.find(':')?;
    Some(after_key[colon + 1..].trim_start())
}

#[cfg(test)]
mod tests {
    use super::*;

    #[test]
    fn parses_flat_json_fields() {
        let payload = r#"{"cmd":"jog","pan_vel":45.5,"tilt_vel":-30,"hflip":true}"#;
        assert_eq!(json_get_str(payload, "cmd").as_deref(), Some("jog"));
        assert_eq!(json_get_f32(payload, "pan_vel"), Some(45.5));
        assert_eq!(json_get_f32(payload, "tilt_vel"), Some(-30.0));
        assert_eq!(json_get_bool(payload, "hflip"), Some(true));
    }
}

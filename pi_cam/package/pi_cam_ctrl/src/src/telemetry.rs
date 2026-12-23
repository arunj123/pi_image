use std::fs;

#[derive(Debug, Clone)]
pub struct Telemetry {
    pub hostname: String,
    pub temp_c: f32,
    pub mem_used_mb: u32,
    pub mem_total_mb: u32,
    pub uptime_s: u64,
    pub wifi_rssi_dbm: i32,
}

pub fn read_telemetry() -> Telemetry {
    let hostname = fs::read_to_string("/proc/sys/kernel/hostname")
        .or_else(|_| fs::read_to_string("/etc/hostname"))
        .ok()
        .map(|s| s.trim().to_string())
        .filter(|s| !s.is_empty())
        .unwrap_or_else(|| "pi-cam".to_string());

    let temp_c = fs::read_to_string("/sys/class/thermal/thermal_zone0/temp")
        .ok()
        .and_then(|s| s.trim().parse::<f32>().ok())
        .map(|milli| milli / 1000.0)
        .unwrap_or(0.0);

    let (mem_total_mb, mem_used_mb) = read_meminfo();

    let uptime_s = fs::read_to_string("/proc/uptime")
        .ok()
        .and_then(|s| s.split_whitespace().next()?.parse::<f64>().ok())
        .map(|v| v as u64)
        .unwrap_or(0);

    let wifi_rssi_dbm = read_wifi_rssi();

    Telemetry {
        hostname,
        temp_c,
        mem_used_mb,
        mem_total_mb,
        uptime_s,
        wifi_rssi_dbm,
    }
}

fn read_meminfo() -> (u32, u32) {
    let Ok(content) = fs::read_to_string("/proc/meminfo") else {
        return (0, 0);
    };
    let mut total_kb = 0u64;
    let mut avail_kb = 0u64;
    for line in content.lines() {
        if let Some(rest) = line.strip_prefix("MemTotal:") {
            total_kb = rest
                .split_whitespace()
                .next()
                .and_then(|v| v.parse().ok())
                .unwrap_or(0);
        } else if let Some(rest) = line.strip_prefix("MemAvailable:") {
            avail_kb = rest
                .split_whitespace()
                .next()
                .and_then(|v| v.parse().ok())
                .unwrap_or(0);
        }
    }
    let total_mb = (total_kb / 1024) as u32;
    let used_mb = (total_kb.saturating_sub(avail_kb) / 1024) as u32;
    (total_mb, used_mb)
}

fn read_wifi_rssi() -> i32 {
    let Ok(content) = fs::read_to_string("/proc/net/wireless") else {
        return 0;
    };
    for line in content.lines().skip(2) {
        if line.contains("wlan0") {
            let parts: Vec<&str> = line.split_whitespace().collect();
            if parts.len() >= 4 {
                if let Ok(v) = parts[3].trim_end_matches('.').parse::<f32>() {
                    return v as i32;
                }
            }
        }
    }
    0
}

use std::fs;
use std::path::Path;
use std::sync::{Arc, Mutex};

#[derive(Debug, Clone)]
pub struct Preset {
    pub name: String,
    pub pan: f32,
    pub tilt: f32,
}

#[derive(Clone)]
pub struct PresetStore {
    path: String,
    items: Arc<Mutex<Vec<Preset>>>,
}

impl PresetStore {
    pub fn load(path: &str) -> Self {
        let mut items = Vec::new();
        if let Ok(text) = fs::read_to_string(path) {
            for line in text.lines() {
                let t = line.trim();
                if t.is_empty() || t.starts_with('#') {
                    continue;
                }
                let parts: Vec<&str> = t.split('|').collect();
                if parts.len() == 3 {
                    if let (Ok(pan), Ok(tilt)) = (parts[1].parse::<f32>(), parts[2].parse::<f32>()) {
                        items.push(Preset {
                            name: parts[0].to_string(),
                            pan,
                            tilt,
                        });
                    }
                }
            }
        }
        Self {
            path: path.to_string(),
            items: Arc::new(Mutex::new(items)),
        }
    }

    pub fn list(&self) -> Vec<Preset> {
        self.items.lock().unwrap().clone()
    }

    pub fn upsert(&self, name: &str, pan: f32, tilt: f32) -> Vec<Preset> {
        let clean: String = name
            .trim()
            .chars()
            .filter(|c| c.is_ascii_alphanumeric() || matches!(c, ' ' | '-' | '_'))
            .take(24)
            .collect();
        if clean.is_empty() {
            return self.list();
        }

        let mut guard = self.items.lock().unwrap();
        if let Some(existing) = guard
            .iter_mut()
            .find(|p| p.name.eq_ignore_ascii_case(&clean))
        {
            existing.pan = pan;
            existing.tilt = tilt;
        } else if guard.len() < 16 {
            guard.push(Preset {
                name: clean,
                pan,
                tilt,
            });
        }
        self.persist_locked(&guard);
        guard.clone()
    }

    pub fn remove(&self, name: &str) -> Vec<Preset> {
        let mut guard = self.items.lock().unwrap();
        guard.retain(|p| !p.name.eq_ignore_ascii_case(name.trim()));
        self.persist_locked(&guard);
        guard.clone()
    }

    fn persist_locked(&self, items: &[Preset]) {
        let mut out = String::new();
        for p in items {
            out.push_str(&format!("{}|{:.1}|{:.1}\n", p.name, p.pan, p.tilt));
        }
        let _ = fs::write(&self.path, &out);
        // Best-effort mirror to /mnt/data if mounted rw
        if Path::new("/mnt/data/cam.conf").exists() {
            let _ = fs::write("/mnt/data/presets.txt", &out);
        }
    }
}

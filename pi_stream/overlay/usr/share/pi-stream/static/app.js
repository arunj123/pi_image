/* Frontend controller for Pi 4 Stream Hub & Controls */
let btPollTimer = null;
let updatePollTimer = null;
let currentMuted = false;

function showToast(msg, isError = false) {
  const el = document.getElementById("toast");
  el.textContent = msg;
  el.className = isError ? "toast error" : "toast";
  setTimeout(() => {
    if (el.textContent === msg) el.className = "toast hidden";
  }, 4500);
}

async function api(path, method = "GET", body = null) {
  const opts = { method, headers: {} };
  if (body !== null) {
    opts.headers["Content-Type"] = "application/json";
    opts.body = JSON.stringify(body);
  }
  const resp = await fetch(path, opts);
  const data = await resp.json().catch(() => ({}));
  if (!resp.ok) {
    throw new Error(data.error || `HTTP ${resp.status}`);
  }
  return data;
}

document.querySelectorAll(".tab").forEach((btn) => {
  btn.addEventListener("click", () => {
    document.querySelectorAll(".tab").forEach((t) => t.classList.remove("active"));
    document.querySelectorAll(".panel").forEach((p) => p.classList.remove("active"));
    btn.classList.add("active");
    const tab = btn.dataset.tab;
    document.getElementById(`tab-${tab}`).classList.add("active");
    if (tab === "wifi") scanWifi(false);
    if (tab === "bluetooth") loadBluetooth();
    if (tab === "media") {
      loadAudio();
      loadDisplay();
    }
    if (tab === "system") refreshStatus();
  });
});

async function refreshStatus() {
  try {
    const s = await api("/api/status");
    const ipList = Object.values(s.wifi.ips || {});
    const wifiText = s.wifi.ssid
      ? `Wi-Fi: ${s.wifi.ssid} (${s.wifi.signal}%)`
      : ipList.length
      ? `LAN: ${ipList[0]}`
      : "Offline";
    document.getElementById("pill-wifi").textContent = wifiText;
    document.getElementById("pill-browser").textContent = `Engine: ${s.browser}`;
    document.getElementById("pill-temp").textContent =
      s.cpu_temp_c !== null ? `CPU: ${s.cpu_temp_c}°C` : "CPU: --";

    const healthEl = document.getElementById("pill-health");
    if (s.throttled && !s.throttled.ok) {
      healthEl.textContent = "Power/Thermal Warn";
      healthEl.className = "pill warn";
    } else {
      healthEl.textContent = "Power: OK";
      healthEl.className = "pill good";
    }

    document.getElementById("lan-url").textContent = `http://${s.hostname}.local:8080`;

    const chrBtn = document.getElementById("quick-chromium");
    const ggBtn = document.getElementById("quick-chrome");
    chrBtn.classList.toggle("selected", s.browser === "chromium");
    ggBtn.classList.toggle("selected", s.browser === "chrome");
    chrBtn.disabled = !s.installed_browsers.includes("chromium");
    ggBtn.disabled = !s.installed_browsers.includes("chrome");

    const bleBadge = document.getElementById("ble-status-badge");
    if (bleBadge) {
      bleBadge.textContent = `BLE: ${s.ble.state} (${s.ble.mode})`;
    }

    const stats = document.getElementById("system-stats");
    if (stats) {
      stats.innerHTML = `
        <div class="stat"><div class="stat-label">Hostname / IP</div><div class="stat-val">${s.hostname} (${ipList[0] || "no IP"})</div></div>
        <div class="stat"><div class="stat-label">RAM Used</div><div class="stat-val">${s.memory.ram_used_mb || 0} / ${s.memory.ram_total_mb || 0} MB</div></div>
        <div class="stat"><div class="stat-label">zram Swap</div><div class="stat-val">${s.memory.zram_used_mb || 0} / ${s.memory.zram_total_mb || 0} MB</div></div>
        <div class="stat"><div class="stat-label">Storage Free</div><div class="stat-val">${s.disk.free_gb} / ${s.disk.total_gb} GB</div></div>
        <div class="stat"><div class="stat-label">CPU Temp</div><div class="stat-val">${s.cpu_temp_c ?? "--"} °C</div></div>
        <div class="stat"><div class="stat-label">Uptime</div><div class="stat-val">${s.uptime || "--"}</div></div>
      `;
    }

    const warnBox = document.getElementById("throttle-warnings");
    if (warnBox) {
      const msgs = [
        ...(s.throttled.active || []).map((x) => `ACTIVE: ${x.description}`),
        ...(s.throttled.history || []).map((x) => `PAST: ${x.description}`),
      ];
      if (msgs.length) {
        warnBox.textContent = msgs.join(" | ");
        warnBox.classList.remove("hidden");
      } else {
        warnBox.classList.add("hidden");
      }
    }

    if (s.update) {
      const logEl = document.getElementById("update-log");
      const btnEl = document.getElementById("update-btn");
      if (s.update.state !== "idle") {
        logEl.textContent = s.update.log || "";
        logEl.classList.remove("hidden");
      }
      btnEl.disabled = s.update.state === "running";
      btnEl.textContent = s.update.state === "running" ? "Updating..." : "Update Browsers & Widevine (apt)";
      if (s.update.state === "running" && !updatePollTimer) {
        updatePollTimer = setInterval(refreshStatus, 2500);
      } else if (s.update.state !== "running" && updatePollTimer) {
        clearInterval(updatePollTimer);
        updatePollTimer = null;
      }
    }
  } catch (err) {
    // Ignore transient reload error during browser switch
  }
}

async function switchBrowser(browser) {
  try {
    showToast(`Switching browser to ${browser}...`);
    await api("/api/browser", "POST", { browser });
    setTimeout(refreshStatus, 1500);
  } catch (err) {
    showToast(err.message, true);
  }
}

async function scanWifi(rescan = true) {
  const listEl = document.getElementById("wifi-list");
  listEl.innerHTML = `<div class="muted">${rescan ? "Scanning nearby Wi-Fi networks..." : "Loading Wi-Fi networks..."}</div>`;
  try {
    const data = await api(`/api/wifi/scan?rescan=${rescan ? "1" : "0"}`);
    if (!data.networks.length) {
      listEl.innerHTML = `<div class="muted">No Wi-Fi networks found yet. Try clicking Scan Wi-Fi.</div>`;
    } else {
      listEl.innerHTML = "";
      data.networks.forEach((n, idx) => {
        const row = document.createElement("div");
        row.className = "list-item";

        const info = document.createElement("div");
        const title = document.createElement("div");
        title.className = "item-title";
        title.textContent = `${n.ssid}${n.in_use ? " ✓ (Connected)" : ""}`;
        const meta = document.createElement("div");
        meta.className = "item-meta";
        meta.textContent = `Signal: ${n.signal}% • Security: ${n.security}`;
        info.append(title, meta);

        const toggleBtn = document.createElement("button");
        toggleBtn.className = `btn ${n.in_use ? "" : "btn-primary"}`;
        toggleBtn.textContent = n.in_use ? "Reconnect" : "Connect";

        const form = document.createElement("div");
        form.id = `wf-${idx}`;
        form.className = "inline-form hidden";
        const passInput = document.createElement("input");
        passInput.type = "password";
        passInput.id = `wp-${idx}`;
        passInput.placeholder = n.security === "Open" ? "Open network (leave blank)" : "Wi-Fi Password";
        const joinBtn = document.createElement("button");
        joinBtn.className = "btn btn-primary";
        joinBtn.textContent = "Join";
        joinBtn.addEventListener("click", () => connectWifi(n.ssid, passInput.id));
        form.append(passInput, joinBtn);

        toggleBtn.addEventListener("click", () => toggleWifiForm(form.id));
        row.append(info, toggleBtn, form);
        listEl.appendChild(row);
      });
    }

    const savedEl = document.getElementById("saved-wifi-list");
    savedEl.innerHTML = "";
    if (!data.saved.length) {
      savedEl.innerHTML = `<div class="muted">No saved Wi-Fi profiles.</div>`;
    } else {
      data.saved.forEach((c) => {
        const row = document.createElement("div");
        row.className = "list-item";

        const info = document.createElement("div");
        const title = document.createElement("div");
        title.className = "item-title";
        title.textContent = c.name;
        const meta = document.createElement("div");
        meta.className = "item-meta";
        meta.textContent = c.active ? "Currently Active" : "Saved";
        info.append(title, meta);

        const forgetBtn = document.createElement("button");
        forgetBtn.className = "btn";
        forgetBtn.textContent = "Forget";
        forgetBtn.addEventListener("click", () => forgetWifi(c.name));
        row.append(info, forgetBtn);
        savedEl.appendChild(row);
      });
    }
  } catch (err) {
    showToast(err.message, true);
  }
}

function toggleWifiForm(id) {
  document.getElementById(id).classList.toggle("hidden");
}

async function connectWifi(ssid, inputId) {
  const password = document.getElementById(inputId).value;
  try {
    showToast(`Connecting to ${ssid}...`);
    await api("/api/wifi/connect", "POST", { ssid, password });
    showToast(`Connected to ${ssid}!`);
    refreshStatus();
    scanWifi(false);
  } catch (err) {
    showToast(err.message, true);
  }
}

async function forgetWifi(name) {
  try {
    await api("/api/wifi/forget", "POST", { name });
    showToast(`Removed ${name}`);
    scanWifi(false);
  } catch (err) {
    showToast(err.message, true);
  }
}

async function setBleProv(action) {
  try {
    await api("/api/bluetooth/ble-prov", "POST", { action });
    showToast(action === "start" ? "BLE setup enabled as PiStream-Setup" : "BLE advertising stopped");
    setTimeout(refreshStatus, 500);
  } catch (err) {
    showToast(err.message, true);
  }
}

function renderBtDevices(data) {
  const listEl = document.getElementById("bt-device-list");
  const banner = document.getElementById("bt-pin-banner");
  const scanBtn = document.getElementById("bt-scan-btn");

  scanBtn.disabled = Boolean(data.scanning);
  scanBtn.textContent = data.scanning ? "Scanning..." : "Scan Devices (8s)";

  if (data.prompt) {
    banner.classList.remove("hidden");
    document.getElementById("bt-pin-code").textContent = data.prompt.code || "------";
    document.getElementById("bt-pin-title").textContent = `Pairing ${data.prompt.mac}`;
    document.getElementById("bt-pin-desc").textContent =
      data.prompt.type === "confirm_passkey"
        ? "Confirm this passkey matches your device:"
        : "Type this code on your Bluetooth keyboard and press Enter:";
  } else {
    banner.classList.add("hidden");
  }

  if (!data.devices.length) {
    listEl.innerHTML = `<div class="muted">No Bluetooth devices discovered yet. Put device in pairing mode and click Scan Devices.</div>`;
    return;
  }

  const icons = { keyboard: "⌨️", mouse: "🖱️", audio: "🎧", other: "📶" };
  listEl.innerHTML = "";
  data.devices.forEach((d) => {
    const row = document.createElement("div");
    row.className = "list-item";
    const statusParts = [d.category.toUpperCase(), d.mac];
    if (d.connected) statusParts.push("Connected");
    else if (d.paired) statusParts.push("Paired");
    if (d.battery !== null && d.battery !== undefined) statusParts.push(`Battery: ${d.battery}%`);

    const info = document.createElement("div");
    const title = document.createElement("div");
    title.className = "item-title";
    title.textContent = `${icons[d.category] || "📶"} ${d.name}`;
    const meta = document.createElement("div");
    meta.className = "item-meta";
    meta.textContent = statusParts.join(" • ");
    info.append(title, meta);

    const actions = document.createElement("div");
    actions.className = "btn-row";
    actions.style.marginTop = "0";

    if (d.connected) {
      const b = document.createElement("button");
      b.className = "btn";
      b.textContent = "Disconnect";
      b.addEventListener("click", () => btAction("disconnect", d.mac));
      actions.appendChild(b);
    } else if (d.paired) {
      const b = document.createElement("button");
      b.className = "btn btn-primary";
      b.textContent = "Connect";
      b.addEventListener("click", () => btAction("connect", d.mac));
      actions.appendChild(b);
    } else {
      const b = document.createElement("button");
      b.className = "btn btn-primary";
      b.textContent = "Pair & Connect";
      b.addEventListener("click", () => btAction("pair", d.mac));
      actions.appendChild(b);
    }
    if (d.paired) {
      const rm = document.createElement("button");
      rm.className = "btn";
      rm.textContent = "Forget";
      rm.addEventListener("click", () => btAction("remove", d.mac));
      actions.appendChild(rm);
    }

    row.append(info, actions);
    listEl.appendChild(row);
  });
}

async function loadBluetooth() {
  try {
    const data = await api("/api/bluetooth/devices");
    renderBtDevices(data);
    if (data.scanning || (data.pairing && data.pairing.state === "pairing")) {
      scheduleBtPoll();
    }
  } catch (err) {
    showToast(err.message, true);
  }
}

function scheduleBtPoll() {
  if (btPollTimer) return;
  let ticks = 0;
  btPollTimer = setInterval(async () => {
    ticks += 1;
    try {
      const data = await api("/api/bluetooth/devices");
      renderBtDevices(data);
      const stillBusy = data.scanning || (data.pairing && data.pairing.state === "pairing");
      if (!stillBusy || ticks > 30) {
        clearInterval(btPollTimer);
        btPollTimer = null;
        if (data.pairing && data.pairing.message) {
          showToast(data.pairing.message, data.pairing.state === "error");
        }
      }
    } catch (_) {
      clearInterval(btPollTimer);
      btPollTimer = null;
    }
  }, 1500);
}

async function scanBluetooth() {
  try {
    const data = await api("/api/bluetooth/scan", "POST", {});
    renderBtDevices(data);
    scheduleBtPoll();
  } catch (err) {
    showToast(err.message, true);
  }
}

async function btAction(action, mac) {
  try {
    await api(`/api/bluetooth/${action}`, "POST", { mac });
    if (action === "pair") {
      showToast(`Pairing ${mac}... Watch above for keyboard PIN if requested.`);
      scheduleBtPoll();
    } else {
      showToast(`Bluetooth ${action} completed`);
      loadBluetooth();
    }
  } catch (err) {
    showToast(err.message, true);
  }
}

async function loadAudio() {
  const listEl = document.getElementById("audio-sinks");
  try {
    const data = await api("/api/audio/sinks");
    if (!data.sinks.length) {
      listEl.innerHTML = `<div class="muted">No active PipeWire audio outputs found (login session may still be starting).</div>`;
      return;
    }
    listEl.innerHTML = "";
    data.sinks.forEach((s) => {
      if (s.default) {
        document.getElementById("vol-slider").value = s.volume;
        document.getElementById("vol-pct").textContent = s.volume;
        currentMuted = s.muted;
        document.getElementById("mute-btn").textContent = s.muted ? "Unmute" : "Mute";
      }
      const row = document.createElement("div");
      row.className = "list-item";
      const info = document.createElement("div");
      const title = document.createElement("div");
      title.className = "item-title";
      title.textContent = `${s.name}${s.default ? " ✓ (Active)" : ""}`;
      const meta = document.createElement("div");
      meta.className = "item-meta";
      meta.textContent = `Volume: ${s.volume}%${s.muted ? " • MUTED" : ""}`;
      info.append(title, meta);

      const selBtn = document.createElement("button");
      selBtn.className = `btn ${s.default ? "" : "btn-primary"}`;
      selBtn.textContent = s.default ? "Active" : "Use Output";
      selBtn.addEventListener("click", () => selectAudio(s.id));
      row.append(info, selBtn);
      listEl.appendChild(row);
    });
  } catch (err) {
    showToast(err.message, true);
  }
}

async function selectAudio(id) {
  try {
    await api("/api/audio/select", "POST", { id });
    showToast("Audio output updated");
    loadAudio();
  } catch (err) {
    showToast(err.message, true);
  }
}

function previewVol(val) {
  document.getElementById("vol-pct").textContent = val;
}

async function applyVolume() {
  const volume = Number(document.getElementById("vol-slider").value);
  try {
    await api("/api/audio/volume", "POST", { volume });
  } catch (err) {
    showToast(err.message, true);
  }
}

async function toggleMute() {
  try {
    currentMuted = !currentMuted;
    await api("/api/audio/volume", "POST", { muted: currentMuted });
    loadAudio();
  } catch (err) {
    showToast(err.message, true);
  }
}

async function loadDisplay() {
  const wrap = document.getElementById("display-modes");
  try {
    const data = await api("/api/display/modes");
    const options = ["1920x1080@60", "1280x720@60", "auto", ...data.modes].filter(
      (v, i, a) => a.indexOf(v) === i
    );
    wrap.innerHTML = "";
    options.forEach((mode) => {
      const btn = document.createElement("button");
      btn.className = `btn ${data.saved === mode || data.current === mode ? "btn-primary" : ""}`;
      btn.textContent = mode === "auto" ? "Auto (EDID)" : mode;
      btn.onclick = async () => {
        try {
          await api("/api/display/set", "POST", { mode });
          showToast(`Display set to ${mode}`);
          loadDisplay();
        } catch (err) {
          showToast(err.message, true);
        }
      };
      wrap.appendChild(btn);
    });
  } catch (err) {
    showToast(err.message, true);
  }
}

async function updateBrowsers() {
  try {
    await api("/api/system/update", "POST", {});
    showToast("Browser & Widevine update started...");
    refreshStatus();
  } catch (err) {
    showToast(err.message, true);
  }
}

async function systemAction(action) {
  if ((action === "reboot" || action === "poweroff") && !confirm(`Confirm ${action}?`)) {
    return;
  }
  try {
    await api("/api/system/action", "POST", { action });
    showToast(`Action '${action}' triggered`);
  } catch (err) {
    showToast(err.message, true);
  }
}

refreshStatus();
setInterval(refreshStatus, 10000);

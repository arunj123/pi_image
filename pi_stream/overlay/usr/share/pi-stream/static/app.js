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

function switchTab(tab) {
  document.querySelectorAll(".tab").forEach((t) => {
    t.classList.toggle("active", t.dataset.tab === tab);
  });
  document.querySelectorAll(".panel").forEach((p) => {
    p.classList.toggle("active", p.id === `tab-${tab}`);
  });
  if (tab === "wifi") scanWifi(false);
  if (tab === "vpn") loadVpn(false);
  if (tab === "bluetooth") loadBluetooth();
  if (tab === "media") {
    loadAudio();
    loadDisplay();
  }
  if (tab === "system") refreshStatus();
}

document.querySelectorAll(".tab").forEach((btn) => {
  btn.addEventListener("click", () => switchTab(btn.dataset.tab));
});

function renderStatGrid(container, items) {
  container.innerHTML = "";
  items.forEach(([label, val]) => {
    const card = document.createElement("div");
    card.className = "stat";
    const lbl = document.createElement("div");
    lbl.className = "stat-label";
    lbl.textContent = label;
    const v = document.createElement("div");
    v.className = "stat-val";
    v.textContent = val;
    card.append(lbl, v);
    container.appendChild(card);
  });
}

async function refreshStatus() {
  try {
    const s = await api("/api/status");
    const ipList = Object.values(s.wifi.ips || {});
    const lanIp = s.wifi.lan_ip || ipList[0] || "";
    const wifiText = s.wifi.ssid
      ? `Wi-Fi: ${s.wifi.ssid} (${s.wifi.signal}%)`
      : lanIp
      ? `LAN: ${lanIp}`
      : "Offline";
    document.getElementById("pill-wifi").textContent = wifiText;

    const vpnPill = document.getElementById("pill-vpn");
    if (vpnPill) {
      if (s.vpn && s.vpn.connected) {
        const cc = (s.vpn.region && s.vpn.region.country_code) || "";
        vpnPill.textContent = `VPN: ${s.vpn.active_profile}${cc ? ` (${cc})` : ""}`;
        vpnPill.className = "pill good";
      } else {
        vpnPill.textContent = "VPN: Off";
        vpnPill.className = "pill";
      }
    }

    const audioPill = document.getElementById("pill-audio");
    const aInfo = s.audio || {};
    if (audioPill) {
      if (aInfo.active_category === "bluetooth") {
        const shortName = (aInfo.active_name || "Bluetooth").slice(0, 18);
        audioPill.textContent = `Audio: BT (${shortName})`;
      } else if (aInfo.active_category === "hdmi") {
        audioPill.textContent = "Audio: HDMI";
      } else if (aInfo.active_category === "jack") {
        audioPill.textContent = "Audio: Jack";
      } else {
        audioPill.textContent = "Audio: --";
      }
    }

    const qHdmi = document.getElementById("quick-audio-hdmi");
    const qBt = document.getElementById("quick-audio-bt");
    const qJack = document.getElementById("quick-audio-jack");
    if (qHdmi && qBt && qJack) {
      qHdmi.classList.toggle("selected", aInfo.active_category === "hdmi");
      qBt.classList.toggle("selected", aInfo.active_category === "bluetooth");
      qJack.classList.toggle("selected", aInfo.active_category === "jack");
      qJack.classList.toggle("hidden", !aInfo.has_jack);
    }

    const homeVpnBar = document.getElementById("home-vpn-bar");
    if (homeVpnBar) {
      const profiles = (s.vpn && s.vpn.profiles) || [];
      if (!profiles.length) {
        homeVpnBar.classList.add("hidden");
        homeVpnBar.innerHTML = "";
      } else {
        homeVpnBar.classList.remove("hidden");
        homeVpnBar.innerHTML = "";
        const lbl = document.createElement("span");
        lbl.className = "muted";
        lbl.textContent = "VPN:";
        homeVpnBar.appendChild(lbl);

        const offBtn = document.createElement("button");
        offBtn.className = `chip ${!s.vpn.connected ? "selected" : ""}`;
        offBtn.textContent = "Off";
        offBtn.addEventListener("click", () => disconnectVpn());
        homeVpnBar.appendChild(offBtn);

        profiles.forEach((p) => {
          const chip = document.createElement("button");
          chip.className = `chip ${p.active ? "selected vpn-on" : ""}`;
          chip.textContent = p.name;
          if (p.label) chip.title = p.label;
          chip.addEventListener("click", () => connectVpn(p.name));
          homeVpnBar.appendChild(chip);
        });
      }
    }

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
      renderStatGrid(stats, [
        ["Hostname / IP", `${s.hostname} (${lanIp || "no IP"})`],
        ["Timezone", s.timezone || "--"],
        ["RAM Used", `${s.memory.ram_used_mb || 0} / ${s.memory.ram_total_mb || 0} MB`],
        ["zram Swap", `${s.memory.zram_used_mb || 0} / ${s.memory.zram_total_mb || 0} MB`],
        ["Storage Free", `${s.disk.free_gb} / ${s.disk.total_gb} GB`],
        ["CPU Temp", `${s.cpu_temp_c ?? "--"} °C`],
        ["Uptime", s.uptime || "--"],
      ]);
    }

    const vpnPanel = document.getElementById("tab-vpn");
    if (vpnPanel && vpnPanel.classList.contains("active") && s.vpn) {
      renderVpn(s.vpn);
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
    const activeCat = data.active_category || "none";
    const pref = data.preferred || "auto";
    ["hdmi", "bluetooth", "jack", "auto"].forEach((m) => {
      const btn = document.getElementById(`audio-mode-${m}`);
      if (!btn) return;
      const isSelected = m === "auto" ? pref === "auto" : activeCat === m;
      btn.classList.toggle("btn-primary", isSelected);
    });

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
      if (s.category && s.category !== "other") {
        const tag = document.createElement("span");
        tag.className = "badge-tag";
        tag.textContent = (s.kind || s.category).toUpperCase();
        title.appendChild(tag);
      }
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

async function setAudioMode(mode) {
  try {
    if (mode === "bluetooth") {
      showToast("Switching audio to Bluetooth...");
    }
    const res = await api("/api/audio/mode", "POST", { mode });
    showToast(`Audio output set to ${res.active_name || mode}`);
    refreshStatus();
    if (document.getElementById("tab-media").classList.contains("active")) {
      loadAudio();
    }
  } catch (err) {
    showToast(err.message, true);
  }
}

async function selectAudio(id) {
  try {
    await api("/api/audio/select", "POST", { id });
    showToast("Audio output updated");
    refreshStatus();
    loadAudio();
  } catch (err) {
    showToast(err.message, true);
  }
}

let vpnSyncTzEnabled = true;

function formatBytes(n) {
  if (!n || n <= 0) return "0 B";
  if (n < 1024) return `${n} B`;
  if (n < 1024 * 1024) return `${(n / 1024).toFixed(1)} KB`;
  if (n < 1024 ** 3) return `${(n / (1024 * 1024)).toFixed(1)} MB`;
  return `${(n / 1024 ** 3).toFixed(2)} GB`;
}

function renderVpn(data) {
  vpnSyncTzEnabled = data.sync_timezone !== false;
  const badge = document.getElementById("vpn-status-badge");
  const stats = document.getElementById("vpn-stats");
  const syncBtn = document.getElementById("vpn-sync-tz-btn");
  const discBtn = document.getElementById("vpn-disconnect-btn");
  const checkBtn = document.getElementById("vpn-check-ip-btn");
  const listEl = document.getElementById("vpn-profile-list");
  if (!badge || !stats || !listEl) return;

  if (data.connected) {
    badge.textContent = `Connected: ${data.active_profile}`;
    badge.className = "pill good";
  } else if (data.desired_profile && data.desired_profile !== "off") {
    badge.textContent = `Waiting Wi-Fi (${data.desired_profile})`;
    badge.className = "pill warn";
  } else {
    badge.textContent = "Disconnected";
    badge.className = "pill";
  }

  if (syncBtn) {
    syncBtn.textContent = `Auto-sync Timezone & Locale: ${vpnSyncTzEnabled ? "ON" : "OFF"}`;
    syncBtn.classList.toggle("btn-primary", vpnSyncTzEnabled);
  }
  if (discBtn) discBtn.disabled = !data.connected && data.desired_profile === "off";
  if (checkBtn) checkBtn.disabled = !data.connected;

  const reg = data.region || {};
  const exitLoc = [reg.city, reg.country].filter(Boolean).join(", ") || "--";
  const exitText = reg.ip ? `${reg.ip} (${exitLoc})` : data.connected ? exitLoc : "Direct (No VPN)";
  const tr = data.transfer || {};
  const hsAgo =
    tr.latest_handshake && tr.latest_handshake > 0
      ? `${Math.max(0, Math.round(Date.now() / 1000 - tr.latest_handshake))}s ago`
      : "--";
  const xferText = data.connected
    ? `↓ ${formatBytes(tr.rx_bytes)} / ↑ ${formatBytes(tr.tx_bytes)} (${hsAgo})`
    : "--";
  const leakText = data.connected
    ? data.ipv6_blocked
      ? "DNS Exclusive + IPv6/WebRTC Blocked"
      : "DNS Exclusive + WebRTC Restricted"
    : "Inactive";

  renderStatGrid(stats, [
    ["Active Profile", data.active_profile || "Off"],
    ["Exit IP & Location", exitText],
    ["System Timezone", `${data.timezone || "--"} (Base: ${data.base_timezone || "--"})`],
    ["Handshake & Traffic", xferText],
    ["Leak Protection", leakText],
  ]);

  const profiles = data.profiles || [];
  listEl.innerHTML = "";
  if (!profiles.length) {
    const empty = document.createElement("div");
    empty.className = "muted";
    empty.textContent =
      "No WireGuard profiles found. Drop .conf files into PI_BOOT/wireguard/ or upload one below.";
    listEl.appendChild(empty);
    return;
  }

  profiles.forEach((p) => {
    const row = document.createElement("div");
    row.className = "list-item";

    const info = document.createElement("div");
    const title = document.createElement("div");
    title.className = "item-title";
    title.textContent = `${p.name}${p.label ? ` — ${p.label}` : ""}${p.active ? " ✓ (Active)" : ""}`;
    const srcTag = document.createElement("span");
    srcTag.className = "badge-tag";
    srcTag.textContent = p.source === "uploaded" ? "UPLOADED" : "PI_BOOT";
    title.appendChild(srcTag);

    const meta = document.createElement("div");
    meta.className = "item-meta";
    const metaParts = [p.endpoint || "WireGuard"];
    if (p.timezone) metaParts.push(`TZ: ${p.timezone}`);
    meta.textContent = metaParts.join(" • ");
    info.append(title, meta);

    const actions = document.createElement("div");
    actions.className = "btn-row";
    actions.style.marginTop = "0";

    if (p.active) {
      const disc = document.createElement("button");
      disc.className = "btn";
      disc.textContent = "Disconnect";
      disc.addEventListener("click", () => disconnectVpn());
      actions.appendChild(disc);
    } else {
      const conn = document.createElement("button");
      conn.className = "btn btn-primary";
      conn.textContent = "Connect";
      conn.addEventListener("click", () => connectVpn(p.name));
      actions.appendChild(conn);
    }

    if (p.source === "uploaded") {
      const delBtn = document.createElement("button");
      delBtn.className = "btn";
      delBtn.textContent = "Delete";
      delBtn.addEventListener("click", () => deleteVpnProfile(p.name));
      actions.appendChild(delBtn);
    }

    row.append(info, actions);
    listEl.appendChild(row);
  });
}

async function loadVpn(refreshGeoip = false) {
  try {
    const data = await api(`/api/vpn/status${refreshGeoip ? "?refresh=1" : ""}`);
    renderVpn(data);
    refreshStatus();
  } catch (err) {
    showToast(err.message, true);
  }
}

async function connectVpn(profile) {
  try {
    showToast(`Connecting WireGuard profile '${profile}'...`);
    const data = await api("/api/vpn/connect", "POST", { profile });
    renderVpn(data);
    refreshStatus();
    if (data.pending) {
      showToast(`Saved '${profile}' — will connect as soon as Wi-Fi is online`);
    } else {
      showToast(`VPN connected: ${data.active_profile}`);
      setTimeout(() => {
        if (document.getElementById("tab-vpn").classList.contains("active")) {
          loadVpn(false);
        } else {
          refreshStatus();
        }
      }, 3500);
    }
  } catch (err) {
    showToast(err.message, true);
  }
}

async function disconnectVpn() {
  try {
    const data = await api("/api/vpn/disconnect", "POST", {});
    renderVpn(data);
    refreshStatus();
    showToast("VPN disconnected — timezone restored");
  } catch (err) {
    showToast(err.message, true);
  }
}

async function toggleVpnSyncTz() {
  try {
    const data = await api("/api/vpn/settings", "POST", { sync_timezone: !vpnSyncTzEnabled });
    renderVpn(data);
    refreshStatus();
    showToast(`Timezone & locale auto-sync ${data.sync_timezone ? "enabled" : "disabled"}`);
  } catch (err) {
    showToast(err.message, true);
  }
}

async function rescanVpn() {
  try {
    const data = await api("/api/vpn/rescan", "POST", {});
    renderVpn(data);
    refreshStatus();
    showToast(`Found ${(data.profiles || []).length} WireGuard profile(s)`);
  } catch (err) {
    showToast(err.message, true);
  }
}

async function uploadVpnFile() {
  const input = document.getElementById("vpn-file-input");
  const file = input && input.files && input.files[0];
  if (!file) {
    showToast("Please select a .conf file first", true);
    return;
  }
  try {
    const content = await file.text();
    const data = await api("/api/vpn/upload", "POST", { filename: file.name, content });
    input.value = "";
    renderVpn(data);
    refreshStatus();
    showToast(`Imported WireGuard profile '${file.name}'`);
  } catch (err) {
    showToast(err.message, true);
  }
}

async function deleteVpnProfile(profile) {
  try {
    const data = await api("/api/vpn/delete", "POST", { profile });
    renderVpn(data);
    refreshStatus();
    showToast(`Deleted WireGuard profile '${profile}'`);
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

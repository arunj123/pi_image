This FAT32 DATA partition stores persistent router configuration and boot entropy:
- router.conf : Wi-Fi Router / AP / WAN / LAN / DHCP configuration (auto-created on build/boot)
- wifi.conf   : Optional WPA supplicant config (only used when MODE=client in router.conf)
- seedrng/    : Persistent RNG seed across reboots

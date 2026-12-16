# Device & Platform Setup Guides

Athan Caster is a lightweight Python service that can run on almost any always-on device on the same local network as your Samsung Smart TV.

* [Windows 10 / 11 PC](#windows-10--11-pc)
* [Raspberry Pi & Linux (Ubuntu / Debian / Mini-PC)](#raspberry-pi--linux-ubuntu--debian--mini-pc)
* [macOS (Mac mini / MacBook)](#macos-mac-mini--macbook)
* [Docker / NAS (Synology, TrueNAS, Unraid, Home Server)](#docker--nas-synology-truenas-unraid-home-server)
* [Router Static IP / DHCP Reservation Guide](#router-static-ip--dhcp-reservation-guide)

---

## Windows 10 / 11 PC

### 1. Install & Run
1. Install **Python 3.10+** from [python.org](https://www.python.org/downloads/) (check **Add Python to PATH** during installation).
2. Clone or download this repository and install dependencies:
   ```powershell
   git clone https://github.com/iD7m1/samsung-tv-athan-caster.git
   cd samsung-tv-athan-caster
   pip install -r requirements.txt
   ```
3. Copy your Athan `.mp3` or `.mp4` file into the folder.
4. Double-click **`start_athan.bat`** (console window) or **`run_silent.vbs`** (invisible background daemon with taskbar tray icon).

### 2. Windows Firewall (Port `8089`)
When prompted by Windows Defender Firewall, allow Python on **Private networks**. Or run this in an **Administrator PowerShell**:
```powershell
New-NetFirewallRule -DisplayName "Athan Caster (TCP 8089)" -Direction Inbound -Protocol TCP -LocalPort 8089 -Profile Private -Action Allow
```

### 3. Auto-Start on Windows Login
1. Press `Win + R`, type `shell:startup`, and press **Enter**.
2. Right-click **`run_silent.vbs`** → **Create shortcut**, and move the shortcut into the Startup folder.

*(Athan Caster automatically prevents Windows system sleep while allowing your monitor to turn off normally.)*

---

## Raspberry Pi & Linux (Ubuntu / Debian / Mini-PC)

A Raspberry Pi (Zero 2 W, Pi 3, Pi 4, Pi 5) or any Linux mini-PC is ideal for running Athan Caster 24/7 with low power usage.

### 1. Install Dependencies
```bash
sudo apt update
sudo apt install -y python3 python3-venv python3-pip iproute2
git clone https://github.com/iD7m1/samsung-tv-athan-caster.git
cd samsung-tv-athan-caster
python3 -m venv .venv
.venv/bin/pip install -r requirements.txt
```
Copy your Athan `.mp3` or `.mp4` file into the `samsung-tv-athan-caster` folder.

### 2. Test Headless
```bash
.venv/bin/python athan_caster.py --no-tray
```
Open `http://<PI_LAN_IP>:8089/` from any browser on your network to configure your TV, prayer source, and notifications.

### 3. Allow Firewall Port (if using `ufw`)
```bash
sudo ufw allow 8089/tcp comment "Athan Caster"
```

### 4. Auto-Start with `systemd`
Create `/etc/systemd/system/athan-caster.service` (replace `pi` and the path with your username/directory):
```ini
[Unit]
Description=Athan Caster for Samsung Smart TV
After=network-online.target
Wants=network-online.target

[Service]
Type=simple
User=pi
WorkingDirectory=/home/pi/samsung-tv-athan-caster
ExecStart=/home/pi/samsung-tv-athan-caster/.venv/bin/python /home/pi/samsung-tv-athan-caster/athan_caster.py --no-tray
Restart=on-failure
RestartSec=5

[Install]
WantedBy=multi-user.target
```
Enable and start the service:
```bash
sudo systemctl daemon-reload
sudo systemctl enable --now athan-caster
sudo systemctl status athan-caster
```

---

## macOS (Mac mini / MacBook)

### 1. Install & Test
```bash
git clone https://github.com/iD7m1/samsung-tv-athan-caster.git
cd samsung-tv-athan-caster
python3 -m venv .venv
.venv/bin/pip install -r requirements.txt
```
Place your Athan `.mp3` or `.mp4` file in the project folder and test:
```bash
.venv/bin/python athan_caster.py --no-tray
```
If macOS prompts *"Do you want the application Python to accept incoming network connections?"*, click **Allow**.

### 2. Prevent Sleep & Auto-Start with `launchd`
macOS does not use Windows' sleep API, so wrap execution with built-in `caffeinate -s` to prevent system sleep while on AC power.

Create `~/Library/LaunchAgents/com.athancaster.daemon.plist` (replace `/Users/YOUR_USER/samsung-tv-athan-caster` with your actual path):
```xml
<?xml version="1.0" encoding="UTF-8"?>
<!DOCTYPE plist PUBLIC "-//Apple//DTD PLIST 1.0//EN" "http://www.apple.com/DTDs/PropertyList-1.0.dtd">
<plist version="1.0">
<dict>
    <key>Label</key>
    <string>com.athancaster.daemon</string>
    <key>ProgramArguments</key>
    <array>
        <string>/usr/bin/caffeinate</string>
        <string>-s</string>
        <string>/Users/YOUR_USER/samsung-tv-athan-caster/.venv/bin/python</string>
        <string>/Users/YOUR_USER/samsung-tv-athan-caster/athan_caster.py</string>
        <string>--no-tray</string>
    </array>
    <key>WorkingDirectory</key>
    <string>/Users/YOUR_USER/samsung-tv-athan-caster</string>
    <key>RunAtLoad</key>
    <true/>
    <key>KeepAlive</key>
    <true/>
</dict>
</plist>
```
Load it:
```bash
launchctl load ~/Library/LaunchAgents/com.athancaster.daemon.plist
```

---

## Docker / NAS (Synology, TrueNAS, Unraid, Home Server)

> **Important**: Docker containers **must** use `network_mode: host` on Linux/NAS hosts so UPnP/SSDP multicast discovery, ARP lookup, Wake-on-LAN broadcasts, and DLNA streaming advertise your real LAN IP instead of an internal Docker bridge IP. *(Note: Docker Desktop on Windows/macOS isolates host networking; run Python natively on Windows/macOS instead.)*

### Example `Dockerfile`
```dockerfile
FROM python:3.12-slim
WORKDIR /app
RUN apt-get update && apt-get install -y --no-install-recommends iproute2 && rm -rf /var/lib/apt/lists/*
COPY requirements.txt .
RUN pip install --no-cache-dir -r requirements.txt
COPY athan_caster.py dashboard.html config.example.json ./
CMD ["python", "athan_caster.py", "--no-tray"]
```

### Example `docker-compose.yml`
```yaml
services:
  athan-caster:
    build: .
    container_name: athan-caster
    network_mode: host
    restart: unless-stopped
    volumes:
      - ./config.json:/app/config.json
      - ./tv_token.txt:/app/tv_token.txt
      - ./athan.mp3:/app/athan.mp3:ro
```
Before starting the container for the first time, create empty/initial files so Docker mounts them as files instead of directories:
```bash
cp config.example.json config.json
touch tv_token.txt
docker compose up -d
```

---

## Router Static IP / DHCP Reservation Guide

Assigning a fixed local IP (DHCP Reservation) to your Samsung TV and host device prevents your router from changing their IP addresses after a power outage or reboot.

Because every router brand uses different menu names (*Address Reservation*, *Static DHCP*, *DHCP Binding*, *LAN Setup*), use these free brand-by-brand databases to find exact screenshots for your router model:

* **[PortForward.com](https://portforward.com)** — Step-by-step static IP / DHCP reservation and router login walkthroughs for thousands of router models (TP-Link, ASUS, Netgear, Linksys, Huawei, ZTE, D-Link, MikroTik, Eero, etc.).
* **[SetupRouter.com](https://setuprouter.com)** — Router admin login IPs, default credentials, and visual guides by brand and model.

### General Steps
1. Find your router's **Default Gateway IP** (commonly `192.168.1.1` or `192.168.0.1`):
   * **Windows**: run `ipconfig` and check **Default Gateway**.
   * **Linux / Raspberry Pi**: run `ip route | grep default`.
   * **macOS**: check **System Settings → Network → Details → Router**.
2. Open that IP in a browser and log in to your router admin page.
3. Look up your router model on **[PortForward.com](https://portforward.com)** or **[SetupRouter.com](https://setuprouter.com)** to find the **DHCP Reservation / Static IP** page.
4. Bind your Samsung TV's **MAC address** (shown in the **TV & Power** tab after scanning) to a fixed local IP (e.g., `192.168.1.100`).
5. *(Optional)* Do the same for your host PC / Raspberry Pi so your phone bookmark (`http://<HOST_IP>:8089/`) never changes.
6. **Do not set up Port Forwarding** for port `8089`—Athan Caster should stay strictly on your private home LAN.

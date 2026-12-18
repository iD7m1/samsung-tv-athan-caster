# Athan Caster for Samsung Smart TV

Automatically cast Athan audio or video (`.mp3`, `.mp4`, `.m4a`, `.wav`, `.aac`) to your Samsung Smart TV at every prayer time—with Wake-on-LAN standby support, automatic volume/mute restoration, multiple prayer timing sources, mobile-friendly web controls, and configurable notifications.

![Desktop Dashboard](docs/screenshots/dashboard-desktop.png)

## Features

* **Audio & Video DLNA Casting + Separate Fajr Athan**: Built-in HTTP 206 Byte-Range DLNA server supporting `.mp3`, `.mp4`, `.m4a`, `.wav`, and `.aac`, with an optional dedicated **Fajr Athan** file (falling back to the main file if unset) and in-browser **media upload & management** from your phone or PC.
* **Multi-TV Parallel Casting**: Cast Athan to one or multiple Samsung Smart TVs simultaneously (e.g., Living Room + Majlis), with per-TV Wake-on-LAN, standby restore, volume offset (`-30` to `+30`), fallback HDMI key, and per-TV quick test controls.
* **Smart TV State Restoration**:
  * Pauses currently playing TV content before casting.
  * Changes TV volume & unmutes only **after** Athan playback begins (preventing loud spikes on whatever was playing before).
  * Restores your original volume, mute state, and previous screen/app when finished.
* **Wake-on-LAN & Per-Prayer Controls**: Detects deep and soft standby, wakes the TV via directed broadcast Wake-on-LAN, waits for UPnP services to boot, plays Athan, and puts the TV back to standby afterward. Enable/disable casting or Wake-on-LAN **per prayer** (e.g., skip waking the TV at Fajr unless it is already ON).
* **Multiple Prayer Timing Sources**:
  * **Offline (`adhanpy`)**: 11 calculation authorities (Umm al-Qura, MWL, Egyptian, Karachi, ISNA, Dubai, Kuwait, Qatar, Singapore, Moonsighting Committee, UOIF) + Shafi/Hanafi Madhab.
  * **Online (AlAdhan API)**: 19 calculation authorities by coordinates or by City & Country, with automatic offline fallback.
  * **Manual Fixed Times** + per-prayer minute offsets (`-60` to `+60` min) and live **Preview Times** before saving.
* **Responsive Bilingual Web Dashboard (`EN | العربية` with full RTL)**:
  * **Live Countdown Timer & Hijri Date** (Gregorian + Hijri date in English & Arabic) plus a **Now Playing / ⏹ Stop Athan** banner to stop playback and restore all TVs immediately.
  * Edit all configuration live (persisted to `config.json`).
  * **One-Click TV Auto-Discovery** (SSDP/UPnP + ARP + Samsung REST API) and IP lookup to set your primary TV or add additional TVs.
  * **In-App Log Viewer & GitHub Issue Helper**: View recent `athan_caster.log` lines, download the full or **auto-redacted** log file, or open a pre-filled GitHub bug report with system info and scrubbed logs.
  * **Do Not Disturb (DND)**: Pause for 1h/3h, skip only the next prayer, or resume anytime.
  * **Service Control**: Restart or shut down the daemon directly from the web UI or taskbar tray.
* **Configurable Multi-Channel Notifications**:
  * Windows taskbar tray notifications, in-page browser alerts & chime, and mobile lock-screen push via **ntfy.sh**, **Discord**, or generic **JSON webhooks**.
  * Granular toggles for pre-prayer reminders (customizable lead time), Athan start/finish, DND skips, TV wake/standby, errors, and per-prayer filters.
* **Windows Daemon Ready**: Prevents Windows system sleep (while letting the monitor sleep), includes a silent background launcher (`run_silent.vbs`), and shows a live system tray icon.

### Screenshots

<p align="center">
  <img src="docs/screenshots/dashboard-mobile.png" alt="Mobile Dashboard" width="260" />
  <img src="docs/screenshots/tv-discovery.png" alt="TV Discovery" width="260" />
  <img src="docs/screenshots/prayer-settings.png" alt="Prayer Settings" width="260" />
</p>

---

## Prerequisites & Compatibility

* **Python 3.10+** (tested on Python 3.12 on Windows)
* A **Samsung Smart TV (Tizen, 2016 or newer)** on the same local network/subnet as the host PC, supporting WebSocket remote control (port `8002`) and UPnP `AVTransport` / `RenderingControl`
* Your own Athan audio or video file (e.g., `athan.mp3` or `athan.mp4`) — make sure you have the right/permission to use any media files you supply

---

## Quick Start

1. **Clone the repository**
   ```bash
   git clone https://github.com/iD7m1/samsung-tv-athan-caster.git
   cd samsung-tv-athan-caster
   ```

2. **Install dependencies**
   ```bash
   pip install -r requirements.txt
   ```

3. **Add your Athan media file**
   Place your audio or video file (e.g., `athan.mp3` or `athan.mp4`) inside the project folder.

4. **Start Athan Caster**
   ```bash
   python athan_caster.py
   ```
   *(Or double-click `start_athan.bat` on Windows.)*

   On first run, `config.json` is created automatically. Open the dashboard in your browser at **`http://localhost:8089/`** (or from your phone on the same Wi-Fi at `http://<PC_LAN_IP>:8089/`).

5. **Configure your TV & Prayer Times from the Website**
   * Go to **TV & Power** → click **📡 Scan Network** (make sure the TV is ON the first time) → click **Set Primary** (or **➕ Add TV** for additional TVs) → **Save TV & Power Settings**.
   * Go to **Prayer Times** → pick your timing source, method, location, timezone, and per-prayer enable/WoL toggles → **Save Prayer Settings**.
   * Go to **Audio & Media** → pick or upload your main Athan file (and optional Fajr Athan file) and set per-prayer volumes → **Save Audio & Media**.

---

## Samsung TV & Network Setup

1. **Enable Wake-on-LAN (for waking from standby)**:
   On your TV remote, go to:
   `Settings` → `Connection` (or `General & Privacy`) → `Network` → `Expert Settings` → turn **Power On with Mobile** (and **IP Remote**, if listed) **ON**.
   *(Tip: Wake-on-LAN is most reliable when the TV is connected over wired Ethernet; some models power down Wi-Fi in deep standby.)*
2. **Approve Pairing Prompt (First Cast Only)**:
   The first time Athan Caster sends a WebSocket remote command (`KEY_PAUSE` / `KEY_RETURN`), your TV will display a prompt asking to allow **AthanCasterPC**. Select **Allow**—the token is saved automatically to `tv_token.txt`.
3. **Allow Port `8089` Through Windows Firewall**:
   * When Windows Defender Firewall prompts on first run, allow Python on **Private networks** so your TV can stream the Athan file and your phone can reach the dashboard.
   * Alternatively, open an **Administrator PowerShell** and allow TCP port `8089` explicitly:
     ```powershell
     New-NetFirewallRule -DisplayName "Athan Caster (TCP 8089)" -Direction Inbound -Protocol TCP -LocalPort 8089 -Profile Private -Action Allow
     ```
4. **Recommended: Reserve Static LAN IPs (DHCP Reservation)**:
   In your router settings, assign a fixed LAN IP (DHCP reservation) to your Samsung TV—and optionally your host PC—so IP changes after a router reboot don't break casting, Wake-on-LAN, or saved phone bookmarks.
   * Not sure where DHCP Reservation is on your router? Look up your router brand and model on **[PortForward.com](https://portforward.com)** or **[SetupRouter.com](https://setuprouter.com)** for step-by-step guides (use DHCP Reservation only—do **not** forward port `8089` to the internet).

---

## Running on Other Devices (Windows, Raspberry Pi / Linux, macOS, Docker)

Athan Caster runs on Windows, Raspberry Pi / Linux (`systemd`), macOS (`launchd`), and Linux/NAS Docker containers (`network_mode: host`).

See **[docs/SETUP_GUIDES.md](docs/SETUP_GUIDES.md)** for full step-by-step guides for every platform and router configuration tips.

---

## Mobile Lock-Screen Notifications (`ntfy`)

Mobile browsers block OS web push notifications on plain LAN HTTP (`http://192.168.x.x:8089`). For reliable lock-screen alerts on Android and iPhone even when the browser is closed:

1. Open the **Notifications** tab on the dashboard.
2. Click **✨ Generate Phone ntfy Topic** and **📋 Copy Topic**.
3. Click **💾 Save Notification Settings**.
4. Install the free **ntfy** app (Google Play / App Store), tap **`+`**, and subscribe to your copied topic.
5. Click **🔔 Send Test Notification** to verify delivery.

Discord webhooks and generic JSON POST webhooks are also supported in the same tab.

---

## Running Silently on Windows Boot

* Double-click **`run_silent.vbs`** to run Athan Caster invisibly in the background with a Windows system tray icon (no console window).
* To start automatically on login: press `Win + R`, type `shell:startup`, and drop a shortcut to `run_silent.vbs` into that folder.

---

## CLI Options

```bash
python athan_caster.py              # Run daemon + web dashboard + tray icon
python athan_caster.py --no-tray    # Run headless without system tray icon
python athan_caster.py --times      # Print today's prayer schedule and exit
python athan_caster.py --test       # Trigger an immediate test cast
python athan_caster.py --wake       # Test Wake-on-LAN against the configured TV
python athan_caster.py --volume 8   # Test UPnP volume control
```

---

## Troubleshooting

| Symptom | Likely Cause & Fix |
| :--- | :--- |
| **TV does not appear in Scan Network** | Make sure the TV is powered **ON** and on the same subnet/VLAN as the PC. You can also enter the TV IP in **Lookup by IP Address** on the **TV & Power** tab. |
| **TV wakes up or switches to media player, but nothing plays** | Windows Firewall is likely blocking inbound TCP port `8089`. Allow Python on **Private networks** (see Firewall step above), and confirm your media file is selected in **Audio & Media**. |
| **TV won't wake from standby** | Verify **Power On with Mobile** is enabled in the TV's Network Expert Settings, double-check the MAC address in **TV & Power**, and test with `python athan_caster.py --wake`. Wired Ethernet is recommended over Wi-Fi. |
| **Remote keys (`KEY_PAUSE` / `KEY_RETURN` / `KEY_POWER`) are ignored** | Delete `tv_token.txt`, run a test cast, and select **Allow** on the TV's pairing prompt. Check `athan_caster.log` for WebSocket errors. |
| **Online prayer times fail to load** | If the PC is offline or the AlAdhan API is unreachable, Athan Caster automatically falls back to offline `adhanpy` calculations. Check `athan_caster.log` for details. |

---

## Privacy & Security Notes

* `config.json`, `tv_token*.txt`, `*.log`, and media files are excluded via `.gitignore` so personal coordinates, TV tokens, MAC addresses, and private webhook URLs are never committed.
* The built-in HTTP server strictly serves only the dashboard, `/api/*`, `/sw.js`, and the configured active media file(s)—sensitive local files (`config.json`, `tv_token*.txt`, `.py`) return `404`.
* The **Download Redacted Log** and **Open GitHub Issue** diagnostics buttons automatically scrub private LAN/Tailscale IP addresses, MAC addresses, and webhook URLs before sharing.
* Because the dashboard is unauthenticated, run Athan Caster only on a trusted private home LAN (do not port-forward port `8089` to the public internet).

---

## Third-Party Libraries & Services

This project relies on the following open-source libraries and optional services:

* [samsungtvws](https://github.com/xchwarze/samsung-tv-ws-api) (LGPL-3.0) — Samsung Smart TV WebSocket & REST API
* [upnpclient](https://github.com/flyte/upnpclient) (MIT) — UPnP/DLNA `AVTransport` & `RenderingControl`
* [adhanpy](https://github.com/alphahm/adhanpy) (MIT) — Offline astronomical prayer time calculations
* [pystray](https://github.com/moses-palmer/pystray) (LGPL-3.0) & [Pillow](https://python-pillow.org/) (MIT-CMU) — System tray icon & notifications
* [schedule](https://github.com/dbader/schedule) (MIT) & [requests](https://requests.readthedocs.io/) (Apache-2.0)
* Optional external APIs: [AlAdhan Prayer Times API](https://aladhan.com/prayer-times-api) and [ntfy.sh](https://ntfy.sh/)

---

## Contributing

Contributions, bug reports, TV model compatibility reports, and pull requests are welcome! See **[CONTRIBUTING.md](CONTRIBUTING.md)** for development setup and guidelines.

---

## Disclaimer

This is an independent, unofficial open-source project and is **not affiliated with, endorsed by, or sponsored by Samsung Electronics Co., Ltd.** Samsung, Tizen, and SmartThings are trademarks of their respective owners. Users are responsible for providing their own audio/video media files.

---

## License

MIT License — see [LICENSE](LICENSE) for details.

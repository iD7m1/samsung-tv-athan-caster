# Contributing to Athan Caster for Samsung Smart TV

Thank you for your interest in contributing! Bug reports, Samsung TV compatibility reports, documentation improvements, and pull requests are all welcome.

## Ways to Contribute

* **Report bugs or TV quirks**: Use the [Bug Report](.github/ISSUE_TEMPLATE/bug_report.md) template and include your OS, Python version, Samsung TV model, and sanitized log lines from `athan_caster.log`.
* **Suggest features**: Open a [Feature Request](.github/ISSUE_TEMPLATE/feature_request.md) describing the problem you're solving and how you'd expect it to behave.
* **Submit code or UI improvements**: Fork the repository, make your changes on a feature branch, and open a pull request.

## Local Development Setup

1. Fork and clone the repository:
   ```bash
   git clone https://github.com/iD7m1/samsung-tv-athan-caster.git
   cd samsung-tv-athan-caster
   ```
2. Create a virtual environment and install dependencies:
   ```bash
   python -m venv .venv
   # Windows:
   .venv\Scripts\activate
   # Linux / macOS:
   source .venv/bin/activate

   pip install -r requirements.txt
   ```
3. Run locally:
   ```bash
   python athan_caster.py
   ```
   Or headless (without the system tray icon):
   ```bash
   python athan_caster.py --no-tray
   ```

## Guidelines & Pull Request Checklist

Before opening a pull request, please check the following:

* **Keep personal data out of commits**: Never commit `config.json`, `tv_token.txt`, `athan_caster.log`, personal IP/MAC addresses, coordinates, private `ntfy`/Discord webhook URLs, or copyrighted `.mp3`/`.mp4` files.
* **Verify syntax & CLI commands**:
  ```bash
  python -m py_compile athan_caster.py
  python athan_caster.py --times
  ```
* **Keep the HTTP server locked down**: Any new routes in `DLNARangeRequestHandler` must not expose arbitrary workspace files (such as `config.json` or `tv_token.txt`) over the LAN.
* **Keep `dashboard.html` responsive & XSS-safe**:
  * Test UI edits on both mobile (`360px` / `412px`) and desktop (`1280px`) viewports with zero horizontal overflow.
  * Escape dynamic strings with `escapeHtml(...)` when rendering into HTML.
* **Preserve cross-platform compatibility**: Guard Windows-only APIs (`ctypes.windll`, `CREATE_NO_WINDOW`, `DETACHED_PROCESS`) behind `os.name == "nt"` so Linux, Raspberry Pi, macOS, and Docker continue working cleanly.
* **Keep PRs focused**: One feature or bug fix per pull request makes review much faster.

## License

By contributing to this repository, you agree that your contributions will be licensed under the project's [MIT License](LICENSE).

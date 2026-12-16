@echo off
title Athan Caster HTTPS Proxy (Caddy)
cd /d "%~dp0"
if not exist caddy.exe (
    echo ERROR: caddy.exe not found. See docs\SETUP_GUIDES.md to download Caddy with the duckdns plugin.
    pause
    exit /b 1
)
if not exist Caddyfile (
    echo ERROR: Caddyfile not found. Copy Caddyfile.example to Caddyfile and configure your domain.
    pause
    exit /b 1
)
if not exist caddy.env (
    echo ERROR: caddy.env not found. Create caddy.env with DUCKDNS_TOKEN=your-token.
    pause
    exit /b 1
)
echo Starting Caddy Local HTTPS Proxy...
caddy.exe run --config Caddyfile --envfile caddy.env
pause

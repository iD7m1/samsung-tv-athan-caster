' Silent launcher for Athan Caster (runs in background without black console window)
' Also starts the optional Caddy local HTTPS proxy if caddy.exe, Caddyfile, and caddy.env exist.
Set WshShell = CreateObject("WScript.Shell")
Set fso = CreateObject("Scripting.FileSystemObject")
scriptDir = fso.GetParentFolderName(WScript.ScriptFullName)
pythonScript = scriptDir & "\athan_caster.py"

WshShell.Run "pythonw.exe """ & pythonScript & """", 0, False

caddyExe = scriptDir & "\caddy.exe"
caddyFile = scriptDir & "\Caddyfile"
caddyEnv = scriptDir & "\caddy.env"

If fso.FileExists(caddyExe) And fso.FileExists(caddyFile) And fso.FileExists(caddyEnv) Then
    WshShell.Run """" & caddyExe & """ run --config """ & caddyFile & """ --envfile """ & caddyEnv & """", 0, False
End If

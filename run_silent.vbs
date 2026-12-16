' Silent launcher for Athan Caster (runs in background without black console window)
Set WshShell = CreateObject("WScript.Shell")
Set fso = CreateObject("Scripting.FileSystemObject")
scriptDir = fso.GetParentFolderName(WScript.ScriptFullName)
pythonScript = scriptDir & "\athan_caster.py"

WshShell.Run "pythonw.exe """ & pythonScript & """", 0, False

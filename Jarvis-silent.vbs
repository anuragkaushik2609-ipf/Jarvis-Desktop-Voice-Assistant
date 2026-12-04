' Jarvis silent launcher - runs Jarvis in the background with NO window.
' Stop it by saying "exit" or "offline", or end pythonw.exe in Task Manager.
Option Explicit
Dim fso, shell, root, pythonw
Set fso = CreateObject("Scripting.FileSystemObject")
Set shell = CreateObject("WScript.Shell")
root = fso.GetParentFolderName(WScript.ScriptFullName)
pythonw = root & "\.venv\Scripts\pythonw.exe"
If Not fso.FileExists(pythonw) Then
    MsgBox "Virtual environment (.venv) not found. Create it first.", 16, "Jarvis"
    WScript.Quit 1
End If
shell.CurrentDirectory = root & "\Jarvis"
shell.Run """" & pythonw & """ jarvis.py", 0, False

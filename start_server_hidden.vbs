' start_server_hidden.vbs
' server_app.py をコンソールウィンドウを表示せずにバックグラウンドで起動する。
' PC起動時に自動実行したい場合は、このファイルのショートカットを
' スタートアップフォルダ (shell:startup) に置く。
'
' Pythonが PATH に無い環境では、下の PYTHON_EXE をフルパスに書き換えること。
' 例: PYTHON_EXE = "C:\Users\あなたの名前\AppData\Local\Programs\Python\Python312\python.exe"

PYTHON_EXE = "python"
SCRIPT_NAME = "server_app.py"

' このvbsファイル自身が置かれているフォルダを作業フォルダにする
Set fso = CreateObject("Scripting.FileSystemObject")
projectFolder = fso.GetParentFolderName(WScript.ScriptFullName)

Set shell = CreateObject("WScript.Shell")
shell.CurrentDirectory = projectFolder

q = Chr(34)
command = q & PYTHON_EXE & q & " " & q & SCRIPT_NAME & q

' 第2引数 0 = ウィンドウ非表示, 第3引数 False = 終了を待たない
shell.Run command, 0, False

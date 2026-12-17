@echo off
rem P01 Showcase - run one editor Python script as a commandlet (no window, no rendering). Media only.
rem Usage: ue_python.bat <script.py>
rem The commandlet reads -Script= itself (PythonScriptCommandlet.cpp:15-38); forward slashes avoid escape handling in the quoted path.
rem The editor plugins the scripts need are enabled for this process only (-EnablePlugins=, PluginManager.cpp:1546); the
rem .uproject does not list them, so the benchmark build, cook and package are exactly as before.
setlocal
set "UE_ROOT=C:\Program Files\Epic Games\UE_5.8"
set "PROJECT=%~dp0..\..\UpdateBudget\UpdateBudget.uproject"
set "SCRIPT=%~f1"
set "SCRIPT=%SCRIPT:\=/%"

"%UE_ROOT%\Engine\Binaries\Win64\UnrealEditor-Cmd.exe" "%PROJECT%" -run=pythonscript -script="%SCRIPT%" -EnablePlugins=PythonScriptPlugin,EditorScriptingUtilities,SequencerScripting,MovieRenderPipeline -unattended -nosplash -nullrhi -nosound
exit /b %ERRORLEVEL%

@echo off
setlocal EnableDelayedExpansion

REM ============================================================
REM  C盘清理工具 v5.0 (Pure WebView2 Liquid Glass) - 一键打包脚本
REM  使用 --onefile 单文件模式：只生成一个 C盘清理工具.exe，拷走即可运行
REM  打包完成后自动把 exe 移到当前目录并清理 dist/build/_internal
REM ============================================================

set "PY="
if defined CONDA_PREFIX if exist "%CONDA_PREFIX%\Scripts\pyinstaller.exe" set "PY=%CONDA_PREFIX%\Scripts\pyinstaller.exe"
if not defined PY for %%D in (C D E F) do if not defined PY if exist "%%D:\miniconda3\Scripts\pyinstaller.exe" set "PY=%%D:\miniconda3\Scripts\pyinstaller.exe"
if not defined PY for %%D in (C D E F) do if not defined PY if exist "%%D:\anaconda3\Scripts\pyinstaller.exe" set "PY=%%D:\anaconda3\Scripts\pyinstaller.exe"
if not defined PY if exist "%LOCALAPPDATA%\miniconda3\Scripts\pyinstaller.exe" set "PY=%LOCALAPPDATA%\miniconda3\Scripts\pyinstaller.exe"
if not defined PY set "PY=pyinstaller"

if exist "%PY%" goto :py_ok
where %PY% >nul 2>nul
if not errorlevel 1 goto :py_ok
echo [错误] 未找到 PyInstaller（%PY%），请先执行: pip install pyinstaller pywebview
pause
exit /b 1
:py_ok

echo [1/3] 使用 PyInstaller: %PY%
echo [2/3] 开始打包单文件版（onefile 单 exe）...
"%PY%" --onefile --windowed --uac-admin --noupx --clean --name "C盘清理工具" --icon "app_icon.ico" --version-file "version_info.txt" --hidden-import webview --hidden-import clr --hidden-import pythonnet --hidden-import bottle --exclude-module tkinter --exclude-module _tkinter --exclude-module customtkinter --exclude-module darkdetect --exclude-module numpy --exclude-module matplotlib --exclude-module PIL --add-data "icons;icons" --add-data "web_ui;web_ui" --add-data "app_icon.ico;." --distpath "dist" --workpath "build" --specpath "." --noconfirm "main.py"
if errorlevel 1 (
  echo [失败] 打包出错，请查看上方报错信息。
  pause
  exit /b 1
)

echo [3/3] 移动产物到当前目录并清理临时目录...
if exist "dist\C盘清理工具.exe" (
  if exist "_internal" rmdir /s /q "_internal"
  move /Y "dist\C盘清理工具.exe" "C盘清理工具.exe" >nul
  rmdir /s /q "dist"
  if exist "build" rmdir /s /q "build"
  if exist "C盘清理工具.spec" del /q "C盘清理工具.spec"
  echo [完成] 已更新当前目录下的 C盘清理工具.exe（单文件）
) else (
  echo [失败] 未生成 exe，请检查上方报错信息。
)
pause

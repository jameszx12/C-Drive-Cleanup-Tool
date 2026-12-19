@echo off
setlocal EnableDelayedExpansion

REM ============================================================
REM  C盘清理工具 v5.0 - 安装程序打包脚本（需要先运行 build.bat 生成 exe）
REM  需要 NSIS 3.x：makensis.exe 在 PATH 或 Program Files\NSIS 中
REM ============================================================

set "NSIS="
where makensis >nul 2>nul && set "NSIS=makensis"
if not defined NSIS if exist "%ProgramFiles(x86)%\NSIS\makensis.exe" set "NSIS=%ProgramFiles(x86)%\NSIS\makensis.exe"
if not defined NSIS if exist "%ProgramFiles%\NSIS\makensis.exe" set "NSIS=%ProgramFiles%\NSIS\makensis.exe"
if not defined NSIS if exist "%~dp0nsis\makensis.exe" set "NSIS=%~dp0nsis\makensis.exe"
if not defined NSIS (
  echo [错误] 未找到 NSIS（makensis.exe），请安装 NSIS 3.x 后重试。
  pause
  exit /b 1
)
if not exist "C盘清理工具.exe" (
  echo [错误] 未找到 C盘清理工具.exe，请先运行 build.bat。
  pause
  exit /b 1
)

echo [1/1] 生成安装程序...
"%NSIS%" /V2 installer.nsi
if errorlevel 1 (
  echo [失败] 安装程序生成失败。
  pause
  exit /b 1
)
echo [完成] 已生成安装程序：C盘清理工具-v5.0.0-安装程序.exe
pause

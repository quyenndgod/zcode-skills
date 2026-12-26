# Chup anh THAT cua mot cua so tren Windows (khong ve/them gi len anh).
# Dung cho cua so terminal (Windows Terminal / cmd / PowerShell) hoac ung dung native
# khi can anh evidence khong phai Burp/browser.
#
# Dung:
#   powershell -ExecutionPolicy Bypass -File shot_window.ps1 -Out "<file.png>" -ProcessName "WindowsTerminal"
#   powershell -ExecutionPolicy Bypass -File shot_window.ps1 -Out "<file.png>" -ProcessName "BurpSuite"   # full-res sau khi CUA chon dung request
#   powershell -ExecutionPolicy Bypass -File shot_window.ps1 -Out "<file.png>" -TitleLike "PowerShell"
#   powershell -ExecutionPolicy Bypass -File shot_window.ps1 -Out "<file.png>" -Hwnd 123456
#
# Chon cua so theo -Hwnd, hoac -ProcessName, hoac -TitleLike (khop chuoi con trong tieu de).
# Luu y: tieu de cua so Windows Terminal la tieu de tab dang active (vd "Windows PowerShell"),
# khong phai "Windows Terminal" -> uu tien -ProcessName "WindowsTerminal" (nhieu cua so -> -Hwnd).
# Script dua cua so len foreground, chup dung vung cua so bang CopyFromScreen -> PNG nguyen ban.
param(
  [Parameter(Mandatory=$true)][string]$Out,
  [string]$TitleLike = "",
  [string]$ProcessName = "",
  [long]$Hwnd = 0,
  [int]$DelayMs = 600
)

Add-Type -AssemblyName System.Drawing
Add-Type @"
using System;
using System.Runtime.InteropServices;
public class W32Shot {
  [DllImport("user32.dll")] public static extern bool SetForegroundWindow(IntPtr hWnd);
  [DllImport("user32.dll")] public static extern bool ShowWindow(IntPtr hWnd, int nCmdShow);
  [DllImport("user32.dll")] public static extern bool GetWindowRect(IntPtr hWnd, out RECT rect);
  [DllImport("user32.dll")] public static extern bool BringWindowToTop(IntPtr hWnd);
  [DllImport("user32.dll")] public static extern bool SetProcessDPIAware();
  [StructLayout(LayoutKind.Sequential)] public struct RECT { public int Left; public int Top; public int Right; public int Bottom; }
}
"@

# DPI-aware: GetWindowRect/CopyFromScreen tra ve pixel vat ly khi man hinh scale != 100% (vd 150%)
[W32Shot]::SetProcessDPIAware() | Out-Null

if ($Hwnd -eq 0 -and $ProcessName -ne "") {
  $p = Get-Process -Name $ProcessName -ErrorAction SilentlyContinue |
       Where-Object { $_.MainWindowHandle -ne 0 -and $_.MainWindowTitle -ne "" } |
       Select-Object -First 1
  if (-not $p) { Write-Error "no window for process $ProcessName"; exit 1 }
  $Hwnd = [long]$p.MainWindowHandle
}
if ($Hwnd -eq 0) {
  if ($TitleLike -eq "") { Write-Error "provide -Hwnd, -ProcessName or -TitleLike"; exit 1 }
  $p = Get-Process |
       Where-Object { $_.MainWindowTitle -like "*$TitleLike*" -and $_.MainWindowHandle -ne 0 } |
       Select-Object -First 1
  if (-not $p) { Write-Error "no window matching title '$TitleLike'"; exit 1 }
  $Hwnd = [long]$p.MainWindowHandle
}

$h = [IntPtr]$Hwnd
[W32Shot]::ShowWindow($h, 9) | Out-Null          # SW_RESTORE
[W32Shot]::SetForegroundWindow($h) | Out-Null
[W32Shot]::BringWindowToTop($h) | Out-Null
Start-Sleep -Milliseconds $DelayMs

$r = New-Object W32Shot+RECT
[W32Shot]::GetWindowRect($h, [ref]$r) | Out-Null
$w = $r.Right - $r.Left
$hh = $r.Bottom - $r.Top
if ($w -le 0 -or $hh -le 0) { Write-Error "bad window rect ${w}x${hh}"; exit 1 }

$dir = Split-Path -Parent $Out
if ($dir -and -not (Test-Path $dir)) { New-Item -ItemType Directory -Force -Path $dir | Out-Null }

$bmp = New-Object System.Drawing.Bitmap($w, $hh)
$g = [System.Drawing.Graphics]::FromImage($bmp)
$g.CopyFromScreen($r.Left, $r.Top, 0, 0, (New-Object System.Drawing.Size($w, $hh)))
$bmp.Save($Out, [System.Drawing.Imaging.ImageFormat]::Png)
$g.Dispose(); $bmp.Dispose()
Write-Output ("saved " + $Out + " " + $w + "x" + $hh)

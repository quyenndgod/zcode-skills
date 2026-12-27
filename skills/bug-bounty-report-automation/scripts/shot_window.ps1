# Chup anh THAT cua mot cua so tren Windows (khong ve/them gi len anh).
# Dung cho cua so terminal (Windows Terminal / cmd / PowerShell) hoac ung dung native
# khi can anh evidence khong phai Burp/browser.
#
# Dung:
#   powershell -ExecutionPolicy Bypass -File shot_window.ps1 -Out "<file.png>" -ProcessName "WindowsTerminal"
#   powershell -ExecutionPolicy Bypass -File shot_window.ps1 -Out "<file.png>" -ProcessName "BurpSuite"   # full-res sau khi CUA chon dung request
#   powershell -ExecutionPolicy Bypass -File shot_window.ps1 -Out "<file.png>" -ProcessName "BurpSuite" -Rect "4,250,1570,990"  # chup thang vung 2 pane (same box as evidence.CROP_BOXES, khong can crop sau)
#   powershell -ExecutionPolicy Bypass -File shot_window.ps1 -Out "<file.png>" -TitleLike "PowerShell"
#   powershell -ExecutionPolicy Bypass -File shot_window.ps1 -Out "<file.png>" -Hwnd 123456
#
# Chon cua so theo -Hwnd, hoac -ProcessName, hoac -TitleLike (khop chuoi con trong tieu de).
# Luu y: tieu de cua so Windows Terminal la tieu de tab dang active (vd "Windows PowerShell"),
# khong phai "Windows Terminal" -> uu tien -ProcessName "WindowsTerminal" (nhieu cua so -> -Hwnd).
# -Rect "x1,y1,x2,y2": toa do (pixel vat ly) tuong doi so voi goc tren-trai cua cua so (giong box cua
# evidence.crop_shot tren anh full-res): chup thang vung pane Request + Response, khong can crop sau. Vd
# history "4,250,1570,990", repeater "4,180,1570,968" (Burp Pro 2026.7.3 maximized 1936x1048).
# -ExpectSize "1936x1048": tu choi chup neu kich thuoc cua so khac (vd canh bao chua maximize dung).
# Script xac minh cua so dich la foreground ngay truoc/sau CopyFromScreen: neu cua so khac chiem focus
# -> bao loi, KHONG luu file PNG sai.
param(
  [Parameter(Mandatory=$true)][string]$Out,
  [string]$TitleLike = "",
  [string]$ProcessName = "",
  [long]$Hwnd = 0,
  [int]$DelayMs = 600,
  [string]$Rect = "",
  [string]$ExpectSize = ""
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
  [DllImport("user32.dll")] public static extern bool IsIconic(IntPtr hWnd);
  [DllImport("user32.dll")] public static extern IntPtr GetForegroundWindow();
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
# Chi restore neu cua so dang minimize; cua so dang maximize thi GIU NGUYEN maximize
# (ShowWindow SW_RESTORE tren cua so maximize se dua ve kich thuoc normal - vd 640x480 - lam hong anh 1936x1048).
if ([W32Shot]::IsIconic($h)) { [W32Shot]::ShowWindow($h, 9) | Out-Null }   # SW_RESTORE
[W32Shot]::SetForegroundWindow($h) | Out-Null
[W32Shot]::BringWindowToTop($h) | Out-Null
Start-Sleep -Milliseconds $DelayMs

# Xac nhan cua so dich la foreground truoc khi chup (cua so khac chiem focus -> khong chup/luu file sai)
$fgOk = $false
for ($i = 0; $i -lt 3; $i++) {
  if ([W32Shot]::GetForegroundWindow() -eq $h) { $fgOk = $true; break }
  [W32Shot]::SetForegroundWindow($h) | Out-Null
  [W32Shot]::BringWindowToTop($h) | Out-Null
  Start-Sleep -Milliseconds 300
}
if (-not $fgOk) { Write-Error "cua so dich khong phai foreground (bi cua so khac chiem focus) - khong chup/luu anh"; exit 1 }

$r = New-Object W32Shot+RECT
[W32Shot]::GetWindowRect($h, [ref]$r) | Out-Null
$w = $r.Right - $r.Left
$hh = $r.Bottom - $r.Top
if ($w -le 0 -or $hh -le 0) { Write-Error "bad window rect ${w}x${hh}"; exit 1 }
if ($ExpectSize -ne "" -and ("${w}x${hh}") -ne $ExpectSize.Trim().ToLower()) {
  Write-Error "cua so ${w}x${hh} != $ExpectSize - khong chup (maximize dung kich thuoc roi chay lai)"; exit 1
}

$dir = Split-Path -Parent $Out
if ($dir -and -not (Test-Path $dir)) { New-Item -ItemType Directory -Force -Path $dir | Out-Null }

# -Rect "x1,y1,x2,y2" (toa do tuong doi so voi cua so): chup thang vung pane, khong crop sau
$rx1 = 0; $ry1 = 0; $rx2 = $w; $ry2 = $hh
if ($Rect -ne "") {
  $parts = @($Rect.Split(",") | ForEach-Object { [int]$_.Trim() })
  if ($parts.Count -ne 4) { Write-Error "-Rect phai co dang x1,y1,x2,y2 (vd 4,250,1570,990)"; exit 1 }
  $rx1 = [Math]::Max(0, $parts[0]); $ry1 = [Math]::Max(0, $parts[1])
  $rx2 = [Math]::Min($w, $parts[2]); $ry2 = [Math]::Min($hh, $parts[3])
  if ($rx2 -le $rx1 -or $ry2 -le $ry1) { Write-Error "bad -Rect $Rect (window ${w}x${hh})"; exit 1 }
}
$outW = $rx2 - $rx1; $outH = $ry2 - $ry1

$bmp = New-Object System.Drawing.Bitmap($outW, $outH)
$g = [System.Drawing.Graphics]::FromImage($bmp)
$g.CopyFromScreen(($r.Left + $rx1), ($r.Top + $ry1), 0, 0, (New-Object System.Drawing.Size($outW, $outH)))
# Kiem tra lai foreground sau khi copy - neu focus bi chiem giua chung -> huy, khong luu anh
if ([W32Shot]::GetForegroundWindow() -ne $h) {
  $g.Dispose(); $bmp.Dispose()
  Write-Error "mat foreground trong luc chup (cua so khac chiem focus) - khong luu anh; chay lai"
  exit 1
}
$bmp.Save($Out, [System.Drawing.Imaging.ImageFormat]::Png)
$g.Dispose(); $bmp.Dispose()
Write-Output ("saved " + $Out + " " + $outW + "x" + $outH)

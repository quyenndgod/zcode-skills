param(
  [ValidateSet("ensure","focus","click","rclick","wheel","shot","history","repeater","batch")]
  [string]$Action = "shot",
  [string]$Out = "",
  [string]$Proc = "BurpSuite",
  [int]$X = -1,
  [int]$Y = -1,
  [int]$WaitMs = 1500,
  [int]$Delta = -600,
  [string]$Search = "",
  [int]$RowIndex = 1,
  [string]$Find = "",
  [string]$Pane = "response",
  [string]$PlanFile = "",
  [switch]$NoFocus,
  [switch]$Restore,
  [switch]$SkipSend
)
# Dieu khien cua so Burp Suite (Windows) + chup anh cua so.
# Toa do X,Y la toa do TUONG DOI so voi goc tren-trai cua cua so Burp khi maximize.
# Hai profile toa do: man 1936x1048 (do tren man hien tai) va 1366x768.
# -Action batch -PlanFile plan.json: chay nhieu anh trong 1 lan (moi task: filter,row,find,pane,out).
# -Find "text" [-Pane response|request]: dung o Search cua message viewer de Burp tu cuon toi dong evidence.
#   Luu y (Burp 2026.7.3): o Search HTTP history chi khop URL/path (KHONG khop header/body) ->
#   dat URL/path substring unique (vd path + tham so dac trung) de loc con dung row; verify lai
#   request trong anh (method/path/x-request-id) truoc khi nhan.
# -Action repeater -SkipSend: chi sang tab Repeater dang mo + Find + chup, KHONG Ctrl+R/Send
#   (dung khi chup lai tab da co response - tranh re-send lam doi response).
# Save-Shot tu kiem tra: cua so Burp phai la foreground + dung 1936x1048, va con foreground sau CopyFromScreen;
#   sai -> throw, KHONG luu anh.

$ErrorActionPreference = "Stop"
Add-Type -AssemblyName System.Drawing
Add-Type -AssemblyName System.Windows.Forms
Add-Type @"
using System;
using System.Runtime.InteropServices;
public class BurpWin {
  [StructLayout(LayoutKind.Sequential)] public struct RECT { public int L, T, R, B; }
  [StructLayout(LayoutKind.Sequential)] public struct POINT { public int X, Y; }
  [StructLayout(LayoutKind.Sequential)] public struct WINDOWPLACEMENT {
    public int length; public int flags; public int showCmd;
    public POINT ptMinPosition; public POINT ptMaxPosition; public RECT rcNormalPosition;
  }
  [DllImport("user32.dll")] public static extern bool GetWindowRect(IntPtr h, out RECT r);
  [DllImport("user32.dll")] public static extern bool SetForegroundWindow(IntPtr h);
  [DllImport("user32.dll")] public static extern bool ShowWindow(IntPtr h, int n);
  [DllImport("user32.dll")] public static extern bool GetWindowPlacement(IntPtr h, ref WINDOWPLACEMENT p);
  [DllImport("user32.dll")] public static extern bool SetWindowPlacement(IntPtr h, ref WINDOWPLACEMENT p);
  [DllImport("user32.dll")] public static extern bool SetCursorPos(int X, int Y);
  [DllImport("user32.dll")] public static extern void mouse_event(uint f, uint dx, uint dy, uint d, UIntPtr e);
  [DllImport("user32.dll")] public static extern bool IsIconic(IntPtr h);
  [DllImport("user32.dll")] public static extern void keybd_event(byte bVk, byte bScan, uint dwFlags, UIntPtr dwExtraInfo);
  [DllImport("user32.dll")] public static extern IntPtr GetForegroundWindow();
  [DllImport("user32.dll")] public static extern uint GetWindowThreadProcessId(IntPtr h, IntPtr pid);
  [DllImport("kernel32.dll")] public static extern uint GetCurrentThreadId();
  [DllImport("user32.dll")] public static extern bool AttachThreadInput(uint idAttach, uint idAttachTo, bool fAttach);
  [DllImport("user32.dll")] public static extern bool BringWindowToTop(IntPtr h);
}
"@

# --- Hai bo toa do (tuong doi theo cua so Burp maximize) ---
$Profiles = @{
  # 1936x1048: SearchBoxY=132, RowY=190 (do lai tren Burp 2026.7.3: o Search y~120-144; header ban y~153-179; row dau bat dau ~180)
  "1936x1048" = @{ ProxyTabX=187; ProxyTabY=54; HttpHistoryX=120; HttpHistoryY=91; RowX=600; RowY=190; RowStep=19; SendX=48; SendY=141; RepeaterTabX=300; RepeaterTabY=55; ViewerBottom=68 }
  "1366x768"  = @{ ProxyTabX=212; ProxyTabY=56; HttpHistoryX=118; HttpHistoryY=128; RowX=300; RowY=207; RowStep=19; SendX=48; SendY=180; RepeaterTabX=378; RepeaterTabY=56; ViewerBottom=68 }
}

function Get-Profile([int]$w, [int]$ht) {
  if ($w -ge 1700) { $p = $Profiles["1936x1048"] } else { $p = $Profiles["1366x768"] }
  $p["SearchBoxX"] = $w - 265      # o Search goc phai tren cua HTTP history
  $p["SearchBoxY"] = if ($w -ge 1700) { 132 } else { 160 }
  # o Search duoi cung cua Request/Response viewer: do tren anh 1936x1048 (buoc-4-burp-history-sql.png)
  # tam o Search y=980 -> cach day 68px; truoc day -35 roi vao hang tab "Event log / All issues".
  # Neu layout/DPI khac: chinh ViewerBottom cua profile tuong ung.
  $p["ViewerY"] = $ht - [int]$p["ViewerBottom"]
  $p["ReqSearchX"] = [int]($w * 0.16)
  $p["RespSearchX"] = [int]($w * 0.52)
  return $p
}

function Force-Foreground([IntPtr]$h) {
  # Dua Burp len foreground chac chan; neu khong duoc thi bao loi (khong click nham cua so khac)
  [BurpWin]::ShowWindow($h, 9) | Out-Null
  Start-Sleep -Milliseconds 400
  [BurpWin]::ShowWindow($h, 3) | Out-Null
  Start-Sleep -Milliseconds 800
  # ShowWindow(3) co the animate cham khi Burp ban -> doi cua so maximize dung 1936x1048 truoc khi click
  $waitUntil = (Get-Date).AddSeconds(4)
  do {
    $rr = Get-Rect $h
    if (($rr.R - $rr.L) -eq 1936 -and ($rr.B - $rr.T) -eq 1048) { break }
    Start-Sleep -Milliseconds 150
  } while ((Get-Date) -lt $waitUntil)
  [BurpWin]::SetForegroundWindow($h) | Out-Null
  Start-Sleep -Milliseconds 300
  $usedAlt = $false
  if ([BurpWin]::GetForegroundWindow() -ne $h) {
    # Windows chan SetForegroundWindow tu process nen -> tap ALT de mo khoa foreground
    [BurpWin]::keybd_event(0x12, 0, 0, [UIntPtr]::Zero)
    [BurpWin]::keybd_event(0x12, 0, 2, [UIntPtr]::Zero)
    Start-Sleep -Milliseconds 150
    $usedAlt = $true
    [BurpWin]::SetForegroundWindow($h) | Out-Null
    Start-Sleep -Milliseconds 300
  }
  if ([BurpWin]::GetForegroundWindow() -ne $h) {
    $fg = [BurpWin]::GetForegroundWindow()
    $tidFg = [BurpWin]::GetWindowThreadProcessId($fg, [IntPtr]::Zero)
    $tidCur = [BurpWin]::GetCurrentThreadId()
    [BurpWin]::AttachThreadInput($tidCur, $tidFg, $true) | Out-Null
    [BurpWin]::BringWindowToTop($h) | Out-Null
    [BurpWin]::SetForegroundWindow($h) | Out-Null
    [BurpWin]::AttachThreadInput($tidCur, $tidFg, $false) | Out-Null
    Start-Sleep -Milliseconds 300
  }
  if ($usedAlt) {
    # Dong menu Burp vua mo boi ALT
    [BurpWin]::keybd_event(0x1B, 0, 0, [UIntPtr]::Zero)
    [BurpWin]::keybd_event(0x1B, 0, 2, [UIntPtr]::Zero)
    Start-Sleep -Milliseconds 250
  }
  if ([BurpWin]::GetForegroundWindow() -ne $h) {
    throw "Khong dua duoc cua so Burp len foreground (cua so khac dang focus). Dong cua so do hoac bam vao Burp roi chay lai."
  }
}
function Get-Burp {
  $p = Get-Process $Proc -ErrorAction SilentlyContinue | Where-Object { $_.MainWindowHandle -ne 0 } | Select-Object -First 1
  if (-not $p) { throw "Khong tim thay cua so $Proc. Mo Burp Suite truoc." }
  return $p
}
function Test-BurpPort {
  try {
    $c = New-Object System.Net.Sockets.TcpClient
    $r = $c.BeginConnect("127.0.0.1", 8080, $null, $null)
    $ok = $r.AsyncWaitHandle.WaitOne(500)
    if ($ok) { $c.EndConnect($r) } else { $ok = $false }
    $c.Close()
    return $ok
  } catch { return $false }
}
function Ensure-Burp {
  if (Test-BurpPort) { return }
  $existing = Get-Process $Proc -ErrorAction SilentlyContinue | Where-Object { $_.MainWindowHandle -ne 0 }
  if (-not $existing) {
    $exe = Join-Path $env:LOCALAPPDATA "Programs\BurpSuite\BurpSuite.exe"
    if (Test-Path $exe) { Start-Process $exe | Out-Null } else { throw "Burp khong chay va khong tim thay $exe" }
  }
  # Khong mo them instance neu Burp da chay: chi cho port 8080 (toi da 45s)
  for ($i = 0; $i -lt 45; $i++) {
    Start-Sleep -Seconds 1
    if (Test-BurpPort) { return }
  }
  if (-not (Test-BurpPort)) {
    throw "Burp dang chay nhung port 8080 chua listen (co the dang o man hinh chon project / chua Start proxy). Chon Temporary project + Start Burp roi chay lai."
  }
}
function Get-Rect([IntPtr]$h) {
  $r = New-Object BurpWin+RECT
  [BurpWin]::GetWindowRect($h, [ref]$r) | Out-Null
  return $r
}
function Save-Shot([string]$path) {
  $p = Get-Burp
  $h2 = $p.MainWindowHandle
  # Xac nhan Burp la foreground + dung 1936x1048 (profile toa do) truoc khi chup
  if ([BurpWin]::GetForegroundWindow() -ne $h2) {
    [BurpWin]::SetForegroundWindow($h2) | Out-Null
    Start-Sleep -Milliseconds 250
  }
  if ([BurpWin]::GetForegroundWindow() -ne $h2) {
    throw "Cua so Burp khong phai foreground khi chup (bi cua so khac chiem focus) - khong luu anh sai. Dua Burp len foreground roi chay lai."
  }
  $r = Get-Rect $h2
  $w = $r.R - $r.L; $ht = $r.B - $r.T
  if ($w -ne 1936 -or $ht -ne 1048) {
    throw "Cua so Burp ${w}x${ht} != 1936x1048 (profile toa do chua calibrate) - maximize cua so roi chay lai."
  }
  $bmp = New-Object System.Drawing.Bitmap($w, $ht)
  $g = [System.Drawing.Graphics]::FromImage($bmp)
  try {
    $g.CopyFromScreen($r.L, $r.T, 0, 0, $bmp.Size)
  } catch {
    throw "Khong chup duoc man hinh (Windows session co the dang bi khoa/lock hoac khong co desktop). Mo khoa man hinh roi chay lai."
  }
  # Kiem tra lai foreground sau khi copy - neu focus bi chiem giua chung -> khong luu anh
  if ([BurpWin]::GetForegroundWindow() -ne $h2) {
    $g.Dispose(); $bmp.Dispose()
    throw "Mat foreground trong luc chup (cua so khac chiem focus) - khong luu anh; chay lai."
  }
  $dir = Split-Path -Parent $path
  if ($dir -and -not (Test-Path $dir)) { New-Item -ItemType Directory -Path $dir -Force | Out-Null }
  $bmp.Save($path, [System.Drawing.Imaging.ImageFormat]::Png)
  $g.Dispose(); $bmp.Dispose()
  return "$path ($w x $ht)"
}
function Send-Combo([int]$vk, [int]$modifier = 0) {
  # Gui phim qua keybd_event (khong bi loi "Access is denied" nhu SendKeys khi focus doi)
  if ($modifier) { [BurpWin]::keybd_event([byte]$modifier, 0, 0, [UIntPtr]::Zero); Start-Sleep -Milliseconds 30 }
  [BurpWin]::keybd_event([byte]$vk, 0, 0, [UIntPtr]::Zero)
  Start-Sleep -Milliseconds 30
  [BurpWin]::keybd_event([byte]$vk, 0, 2, [UIntPtr]::Zero)
  if ($modifier) { [BurpWin]::keybd_event([byte]$modifier, 0, 2, [UIntPtr]::Zero) }
  Start-Sleep -Milliseconds 50
}
function Set-HistoryFilter([string]$text) {
  # Go text vao o Search cua HTTP history (paste qua clipboard cho nhanh/khong loi ky tu)
  Set-Clipboard -Value $text
  Click-Rel $script:C.SearchBoxX $script:C.SearchBoxY
  Start-Sleep -Milliseconds 300
  Send-Combo 0x41 0x11   # Ctrl+A
  Start-Sleep -Milliseconds 100
  Send-Combo 0x56 0x11   # Ctrl+V
  Start-Sleep -Milliseconds 1000
}
function Clear-HistoryFilter {
  Click-Rel $script:C.SearchBoxX $script:C.SearchBoxY
  Start-Sleep -Milliseconds 300
  Send-Combo 0x41 0x11   # Ctrl+A
  Start-Sleep -Milliseconds 100
  Send-Combo 0x08        # Backspace
  Start-Sleep -Milliseconds 500
}
function Set-ViewerSearch([string]$text, [string]$pane) {
  # Go text vao o Search duoi cung cua Request/Response viewer -> Burp highlight + cuon toi match dau tien
  if ($pane -like "req*") { $sx = $script:C.ReqSearchX } else { $sx = $script:C.RespSearchX }
  $sy = $script:C.ViewerY
  Set-Clipboard -Value $text
  Click-Rel $sx $sy
  Start-Sleep -Milliseconds 300
  Send-Combo 0x41 0x11
  Start-Sleep -Milliseconds 100
  Send-Combo 0x56 0x11
  Start-Sleep -Milliseconds 400
  Send-Combo 0x0D        # Enter -> next match
  Start-Sleep -Milliseconds 900
}
function Clear-ViewerSearch([string]$pane) {
  if ($pane -like "req*") { $sx = $script:C.ReqSearchX } else { $sx = $script:C.RespSearchX }
  $sy = $script:C.ViewerY
  Click-Rel $sx $sy
  Start-Sleep -Milliseconds 250
  Send-Combo 0x41 0x11
  Start-Sleep -Milliseconds 100
  Send-Combo 0x08
  Start-Sleep -Milliseconds 300
}
function RClick-Rel([int]$rx, [int]$ry) {
  $p = Get-Burp
  $r = Get-Rect $p.MainWindowHandle
  $ax = $r.L + $rx; $ay = $r.T + $ry
  [BurpWin]::SetCursorPos($ax, $ay) | Out-Null
  Start-Sleep -Milliseconds 120
  [BurpWin]::mouse_event(0x0008, 0, 0, 0, [UIntPtr]::Zero)
  Start-Sleep -Milliseconds 60
  [BurpWin]::mouse_event(0x0010, 0, 0, 0, [UIntPtr]::Zero)
}
function Click-Rel([int]$rx, [int]$ry) {
  $p = Get-Burp
  $r = Get-Rect $p.MainWindowHandle
  $ax = $r.L + $rx; $ay = $r.T + $ry
  [BurpWin]::SetCursorPos($ax, $ay) | Out-Null
  Start-Sleep -Milliseconds 120
  [BurpWin]::mouse_event(0x0002, 0, 0, 0, [UIntPtr]::Zero)
  Start-Sleep -Milliseconds 60
  [BurpWin]::mouse_event(0x0004, 0, 0, 0, [UIntPtr]::Zero)
}

Ensure-Burp
$burpProc = Get-Burp
$h = $burpProc.MainWindowHandle

if ($Action -eq "ensure") {
  Write-Output "Burp OK: PID $($burpProc.Id), port 8080 listening."
  exit 0
}

# Luu vi tri cua so de khoi phuc neu co -Restore; neu dang minimized thi khoi phuc truoc
$wp = New-Object BurpWin+WINDOWPLACEMENT
$wp.length = [System.Runtime.InteropServices.Marshal]::SizeOf($wp)
[BurpWin]::GetWindowPlacement($h, [ref]$wp) | Out-Null
$wasMinimized = [BurpWin]::IsIconic($h)

if ($Action -eq "focus") {
  Force-Foreground $h
  $r = Get-Rect $h
  Write-Output "Burp focused. rect=($($r.L),$($r.T))-($($r.R),$($r.B)) size=$($r.R-$r.L)x$($r.B-$r.T)"
  exit 0
}

# Cac action con lai: restore -> maximize (buoc restore giup Java repaint day du) + foreground
if (-not $NoFocus) {
  Force-Foreground $h
}

# Toa do theo kich thuoc cua so thuc
$rNow = Get-Rect $h
$script:W = $rNow.R - $rNow.L
$script:H = $rNow.B - $rNow.T
if ($script:W -ne 1936 -or $script:H -ne 1048) {
  throw "Cua so Burp $($script:W)x$($script:H) != 1936x1048 (profile toa do chua calibrate) - maximize cua so roi chay lai."
}
$script:C = Get-Profile $script:W $script:H

$defaultOut = Join-Path $PSScriptRoot "..\shots\burp.png"
if (-not $Out) { $Out = $defaultOut }

function Do-HistoryShot([string]$filter, [int]$row, [string]$find, [string]$pane, [string]$outFile) {
  Click-Rel $script:C.ProxyTabX $script:C.ProxyTabY
  Start-Sleep -Milliseconds 700
  Click-Rel $script:C.HttpHistoryX $script:C.HttpHistoryY
  Start-Sleep -Milliseconds 700
  if ($filter) { Set-HistoryFilter $filter }
  $ry = $script:C.RowY + (($row - 1) * $script:C.RowStep)
  Click-Rel $script:C.RowX $ry
  Start-Sleep -Milliseconds $WaitMs
  if ($find) { Set-ViewerSearch $find $pane }
  Start-Sleep -Milliseconds 500
  $res = Save-Shot $outFile
  if ($find) { Clear-ViewerSearch $pane }
  if ($filter) { Clear-HistoryFilter }
  return $res
}

try {
  switch ($Action) {
    "click" {
      if ($X -lt 0 -or $Y -lt 0) { throw "Action click can -X -Y" }
      Click-Rel $X $Y
      Start-Sleep -Milliseconds $WaitMs
      if ($Out) { Write-Output (Save-Shot $Out) }
    }
    "wheel" {
      if ($X -lt 0 -or $Y -lt 0) { throw "Action wheel can -X -Y" }
      $p = Get-Burp
      $r = Get-Rect $p.MainWindowHandle
      [BurpWin]::SetCursorPos($r.L + $X, $r.T + $Y) | Out-Null
      Start-Sleep -Milliseconds 150
      $dw = [BitConverter]::ToUInt32([BitConverter]::GetBytes([int]$Delta), 0)
      [BurpWin]::mouse_event(0x0800, 0, 0, $dw, [UIntPtr]::Zero)
      Start-Sleep -Milliseconds $WaitMs
      if ($Out) { Write-Output (Save-Shot $Out) }
    }
    "rclick" {
      if ($X -lt 0 -or $Y -lt 0) { throw "Action rclick can -X -Y" }
      RClick-Rel $X $Y
      Start-Sleep -Milliseconds $WaitMs
      if ($Out) { Write-Output (Save-Shot $Out) }
    }
    "shot" {
      Start-Sleep -Milliseconds $WaitMs
      Write-Output (Save-Shot $Out)
    }
    "history" {
      # Proxy -> HTTP history -> (loc theo -Search) -> chon dong thu -RowIndex -> (tim -Find trong viewer) -> chup
      Write-Output (Do-HistoryShot $Search $RowIndex $Find $Pane $Out)
    }
    "repeater" {
      # Proxy -> HTTP history -> (loc -Search) -> chon dong thu -RowIndex -> Ctrl+R (Send to Repeater)
      # -> Repeater tab -> Send -> chup
      # -SkipSend: BO QUA buoc history/Ctrl+R/Send - chi sang tab Repeater dang mo + Find + chup
      # (chup lai tab da co response, khong re-send).
      if (-not $SkipSend) {
        Click-Rel $script:C.ProxyTabX $script:C.ProxyTabY
        Start-Sleep -Milliseconds 700
        Click-Rel $script:C.HttpHistoryX $script:C.HttpHistoryY
        Start-Sleep -Milliseconds 700
        if ($Search) { Set-HistoryFilter $Search }
        $ry = $script:C.RowY + (($RowIndex - 1) * $script:C.RowStep)
        Click-Rel $script:C.RowX $ry
        Start-Sleep -Milliseconds 700
        Send-Combo 0x52 0x11   # Ctrl+R = Send to Repeater
        Start-Sleep -Milliseconds 1200
        if ($Search) { Clear-HistoryFilter }
      }
      Click-Rel $script:C.RepeaterTabX $script:C.RepeaterTabY
      Start-Sleep -Milliseconds 900
      if (-not $SkipSend) {
        Click-Rel $script:C.SendX $script:C.SendY
        Start-Sleep -Milliseconds $WaitMs
      }
      if ($Find) { Set-ViewerSearch $Find $Pane }
      if ($Find) { Start-Sleep -Milliseconds 500 }
      Write-Output (Save-Shot $Out)
    }
    "batch" {
      if (-not $PlanFile) { throw "Action batch can -PlanFile <json>" }
      $tasks = Get-Content -Raw -Path $PlanFile | ConvertFrom-Json
      $i = 0
      foreach ($t in $tasks) {
        $i++
        $filter = [string]$t.filter
        $row = 1; if ($t.row) { $row = [int]$t.row }
        $find = [string]$t.find
        $pane = "response"; if ($t.pane) { $pane = [string]$t.pane }
        if (-not $t.out) { throw "Task $i thieu out" }
        Write-Output (Do-HistoryShot $filter $row $find $pane ([string]$t.out))
        Start-Sleep -Milliseconds 400
      }
    }
  }
} finally {
  if ($Restore -and -not $wasMinimized) {
    [BurpWin]::SetWindowPlacement($h, [ref]$wp) | Out-Null
  }
}

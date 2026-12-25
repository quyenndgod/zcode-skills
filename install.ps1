# Cai dat / cap nhat zcode-skills tren Windows.
# Dung: powershell -ExecutionPolicy Bypass -File install.ps1
# Hoac: irm https://raw.githubusercontent.com/quyenndgod/zcode-skills/main/install.ps1 | iex
$ErrorActionPreference = "Stop"

$RepoUrl   = "https://github.com/quyenndgod/zcode-skills.git"
$RepoDir   = Join-Path $env:USERPROFILE ".zcode\skills-repo"
$SkillsDir = Join-Path $env:USERPROFILE ".zcode\skills"
$Branch    = "main"

if (-not (Get-Command git -ErrorAction SilentlyContinue)) {
    throw "Khong tim thay git. Cai git truoc: https://git-scm.com/downloads"
}

# 1) Clone hoac pull repo (nguon duy nhat)
if (Test-Path (Join-Path $RepoDir ".git")) {
    Write-Host ">> Cap nhat repo: $RepoDir"
    git -C $RepoDir fetch origin $Branch
    git -C $RepoDir checkout $Branch
    git -C $RepoDir pull --ff-only origin $Branch
} else {
    if (Test-Path $RepoDir) {
        if (Get-ChildItem $RepoDir -Force | Select-Object -First 1) {
            throw "$RepoDir da ton tai nhung khong phai git repo. Xoa hoac doi ten roi chay lai."
        }
    }
    Write-Host ">> Clone repo ve: $RepoDir"
    git clone --branch $Branch $RepoUrl $RepoDir
}

# 2) Tao lien ket cho tung skill (junction, khong can admin)
New-Item -ItemType Directory -Force -Path $SkillsDir | Out-Null
$srcSkills = Join-Path $RepoDir "skills"
if (-not (Test-Path $srcSkills)) { throw "Khong thay thu muc skills trong $RepoDir" }

foreach ($skill in Get-ChildItem $srcSkills -Directory) {
    $name   = $skill.Name
    $target = $skill.FullName
    $link   = Join-Path $SkillsDir $name

    if (Test-Path $link) {
        $item = Get-Item $link -Force
        $existingTarget = $null
        if ($item.LinkType) {
            $t = $item.Target
            if ($t -is [array]) { $t = $t[0] }
            $existingTarget = $t
        }
        $same = $false
        if ($existingTarget) {
            try { $same = ((Resolve-Path $existingTarget).Path -ieq $target) } catch { $same = $false }
        }
        if ($same) {
            Write-Host "== ${name}: da lien ket san -> $target"
            continue
        }
        $backup = "$link.bak-$(Get-Date -Format 'yyyyMMdd-HHmmss')"
        Move-Item -Force $link $backup
        Write-Host "!! ${name}: da sao luu thu muc cu -> $backup"
    }

    cmd /c mklink /J "$link" "$target" | Out-Null
    if ($LASTEXITCODE -ne 0) { throw "Khong tao duoc junction cho $name" }
    Write-Host "OK $name -> $target"
}

Write-Host ""
Write-Host "Xong. Skill da cai tai: $SkillsDir"
Write-Host "Cap nhat sau nay: chay lai lenh nay (hoac: git -C `"$RepoDir`" pull --ff-only)"

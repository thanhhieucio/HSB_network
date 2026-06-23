<#
.SYNOPSIS
    Tìm các IP đã truy cập itest.hsb.edu.vn bằng SafeExamBrowser (SEB).

.DESCRIPTION
    Chạy ON DEV16 (Windows Server, host của itest.hsb.edu.vn).
    Quét IIS W3SVC1 log (Default Web Site = itest.hsb.edu.vn). Lọc các request có:
      - User-Agent chứa "SafeExamBrowser" hoặc "SEB/"
      - Đang truy cập trang exam thật (loại bỏ static asset như mathjax/css/js/img)

.PARAMETER Since
    Khoảng thời gian (TimeSpan) lùi từ thời điểm hiện tại. Default: 1 giờ.

.PARAMETER OutCsv
    Path file CSV xuất.

.PARAMETER LogPath
    Override đường dẫn log.

.PARAMETER AllAssets
    Mặc định chỉ giữ exam page (StudentPortal/Login/Sites/.aspx). Bật cờ này để
    giữ luôn static assets (mathjax/css/js).

.PARAMETER AllSites
    Mặc định chỉ scan W3SVC1 (= itest.hsb.edu.vn). Bật cờ này để scan tất cả site IIS.
#>
[CmdletBinding()]
param(
    [TimeSpan]$Since = (New-TimeSpan -Hours 1),
    [string]$OutCsv = "",
    [string]$LogPath = "",
    [switch]$AllAssets,
    [switch]$AllSites
)

$ErrorActionPreference = "Stop"
$cutoff = (Get-Date) - $Since
$cutoffUtc = $cutoff.ToUniversalTime()
# Pre-format cutoff thành string IIS-compatible để string-compare (nhanh gấp 10x ParseExact)
$cutoffStr = $cutoffUtc.ToString("yyyy-MM-dd HH:mm:ss", [Globalization.CultureInfo]::InvariantCulture)

if (-not $OutCsv) {
    $stamp = Get-Date -Format "yyyyMMdd-HHmmss"
    $OutCsv = Join-Path $env:TEMP "seb_users_$stamp.csv"
}

Write-Host "[+] Cutoff: $cutoff  (UTC string: $cutoffStr)" -ForegroundColor Cyan
Write-Host "[+] Output: $OutCsv" -ForegroundColor Cyan
if (-not $AllAssets) { Write-Host "[+] Filter: exam-page only (skip static assets). Dung -AllAssets de tat." -ForegroundColor Cyan }
if (-not $AllSites)  { Write-Host "[+] Scope: W3SVC1 only (itest.hsb.edu.vn). Dung -AllSites de scan all." -ForegroundColor Cyan }

# ---------------------------------------------------------------------------
# 1. Log source discovery — chỉ IIS, ưu tiên W3SVC1
# ---------------------------------------------------------------------------
function Find-LogSources {
    param([string]$Override, [switch]$AllSites)
    $sources = @()

    if ($Override) {
        if (Test-Path $Override) {
            if ((Get-Item $Override).PSIsContainer) {
                $sources += Get-ChildItem $Override -Filter "*.log" -File -Recurse -ErrorAction SilentlyContinue
            } else {
                $sources += Get-Item $Override
            }
        }
        return $sources
    }

    $iisRoot = "C:\inetpub\logs\LogFiles"
    if (-not (Test-Path $iisRoot)) {
        Write-Warning "Khong tim thay $iisRoot"
        return @()
    }

    # Chỉ scan W3SVC1 (= itest.hsb.edu.vn Default Web Site) trừ khi -AllSites.
    $scanRoot = if ($AllSites) { $iisRoot } else { Join-Path $iisRoot "W3SVC1" }
    if (-not (Test-Path $scanRoot)) { $scanRoot = $iisRoot }
    Write-Host "[+] IIS log dir: $scanRoot" -ForegroundColor Green

    # File-level filter: include file nếu LastWriteTime >= cutoff - 24h.
    # Safety margin: log rotate daily nhưng file hiện hành có thể không được ghi
    # gần đây nếu site idle. Window 24h đủ để cover mọi quét <24h.
    $fileCutoff = $cutoff.AddHours(-24)
    $sources += Get-ChildItem $scanRoot -Filter "u_ex*.log" -File -Recurse -ErrorAction SilentlyContinue |
                Where-Object { $_.LastWriteTime -ge $fileCutoff }

    return $sources
}

# ---------------------------------------------------------------------------
# 2. URL classify — exam-page vs static asset
# ---------------------------------------------------------------------------
# Patterns:
# 1. Asset (static): extension hoặc folder asset → skip.
# 2. Exam page (positive): URL của ứng dụng thi → keep.
# Logic: keep nếu match exam page; nếu không, skip.
$assetRegex = '(?i)\.(css|js|woff2?|ttf|svg|png|jpg|jpeg|gif|ico|map|json)(\?|$)|^/(mathjax|summernote|bootstrap|lang|logos|mediaplayer|favicon|fonts|extra)/|^/extra/captcha'
$examPageRegex = '(?i)^/$|/Sites|/StudentPortal|/Login|/DoLogin|/Exam|/Quiz|/Test|/Submit|/Answer|/Home|/Account|\.aspx'

function Test-ExamUrl {
    param([string]$Url)
    if ([string]::IsNullOrEmpty($Url)) { return $false }
    if ($Url -match $assetRegex) { return $false }
    if ($Url -match $examPageRegex) { return $true }
    return $false   # unclassified → reject (an toàn, user dùng -AllAssets nếu muốn xem)
}

# ---------------------------------------------------------------------------
# 3. Parse IIS W3C log — TỐI ƯU
#    - String-compare timestamp thay vì ParseExact (loop nhanh hơn)
#    - Skip line ngay khi UA không match (early continue)
# ---------------------------------------------------------------------------
function Parse-IisLog {
    param([System.IO.FileInfo]$File, [switch]$AllAssets, [string]$CutoffStr)

    $fieldsLine = $null
    $idxDate = -1; $idxTime = -1; $idxUa = -1; $idxCip = -1; $idxCf = -1
    $idxMethod = -1; $idxUrl = -1; $idxStatus = -1
    $rows = [System.Collections.Generic.List[object]]::new()

    $fs = [System.IO.FileStream]::new($File.FullName, [System.IO.FileMode]::Open, [System.IO.FileAccess]::Read, [System.IO.FileShare]::ReadWrite)
    $sr = [System.IO.StreamReader]::new($fs)
    try {
        while (-not $sr.EndOfStream) {
            $line = $sr.ReadLine()
            if (-not $line) { continue }
            $first = $line[0]

            if ($first -eq '#') {
                if ($line.StartsWith("#Fields:")) {
                    $fieldsLine = ($line.Substring(8).Trim()) -split "\s+"
                    $idxDate = [Array]::IndexOf($fieldsLine, "date")
                    $idxTime = [Array]::IndexOf($fieldsLine, "time")
                    $idxUa = [Array]::IndexOf($fieldsLine, "cs(User-Agent)")
                    $idxCip = [Array]::IndexOf($fieldsLine, "c-ip")
                    $idxCf = [Array]::IndexOf($fieldsLine, "CF-Connecting-IP")
                    $idxMethod = [Array]::IndexOf($fieldsLine, "cs-method")
                    $idxUrl = [Array]::IndexOf($fieldsLine, "cs-uri-stem")
                    $idxStatus = [Array]::IndexOf($fieldsLine, "sc-status")
                }
                continue
            }
            if ($null -eq $fieldsLine -or $idxUa -lt 0) { continue }

            # SEB UA check FIRST — substring is faster than -match for fixed strings.
            # Mỗi line chỉ split khi đã chắc là SEB.
            if ($line.IndexOf("SafeExamBrowser") -lt 0 -and $line.IndexOf("SEB/") -lt 0) { continue }

            $parts = $line -split "\s+"
            if ($parts.Count -le $idxUa) { continue }

            $ua = $parts[$idxUa]
            # Double-check sau split (tránh false positive khi SEB substring ở field khác)
            if ($ua.IndexOf("SafeExamBrowser") -lt 0 -and $ua.IndexOf("SEB/") -lt 0) { continue }

            # Timestamp filter — STRING compare. IIS log = "yyyy-MM-dd HH:mm:ss" lex-sortable.
            $tsStr = "$($parts[$idxDate]) $($parts[$idxTime])"
            if ($tsStr -lt $CutoffStr) { continue }

            # URL filter (skip asset trừ khi -AllAssets)
            $url = if ($idxUrl -ge 0) { $parts[$idxUrl] } else { "" }
            if (-not $AllAssets) {
                if (-not (Test-ExamUrl $url)) { continue }
            }

            # Convert UTC → local cho display (chỉ làm cho row đã pass filter — tiết kiệm)
            try {
                $tsUtc = [datetime]::ParseExact($tsStr, "yyyy-MM-dd HH:mm:ss",
                    [Globalization.CultureInfo]::InvariantCulture,
                    [Globalization.DateTimeStyles]::AssumeUniversal -bor [Globalization.DateTimeStyles]::AdjustToUniversal)
                $ts = $tsUtc.ToLocalTime().ToString("yyyy-MM-dd HH:mm:ss")
            } catch { continue }

            $realIp = if ($idxCf -ge 0) { $parts[$idxCf] } else { "" }
            if (-not $realIp -or $realIp -eq "-") {
                $realIp = if ($idxCip -ge 0) { $parts[$idxCip] } else { "" }
            }
            $cfEdgeIp = if ($idxCip -ge 0) { $parts[$idxCip] } else { "" }
            $method = if ($idxMethod -ge 0) { $parts[$idxMethod] } else { "" }
            $status = if ($idxStatus -ge 0) { $parts[$idxStatus] } else { "" }

            $obj = [pscustomobject]@{
                timestamp   = $ts
                srcip       = $realIp
                cf_edge_ip  = $cfEdgeIp
                method      = $method
                url         = $url
                status      = $status
                user_agent  = ($ua -replace "\+", " ")
                log_source  = $File.FullName
            }
            [void]$rows.Add($obj)
        }
    } finally {
        $sr.Close()
        $fs.Close()
    }
    return $rows
}

# ---------------------------------------------------------------------------
# 4. Main
# ---------------------------------------------------------------------------
$startTime = Get-Date
$sources = Find-LogSources -Override $LogPath -AllSites:$AllSites
if ($sources.Count -eq 0) {
    Write-Warning "Khong tim thay log nao. Dung -LogPath de chi dinh thu cong."
    "" | Out-File -FilePath $OutCsv -Encoding utf8
    exit 0
}

Write-Host "[+] Quet $($sources.Count) file log..." -ForegroundColor Cyan
$all = [System.Collections.Generic.List[object]]::new()
foreach ($f in $sources) {
    Write-Host "    - $($f.FullName)" -ForegroundColor DarkGray
    try {
        $rows = Parse-IisLog -File $f -AllAssets:$AllAssets -CutoffStr $cutoffStr
        foreach ($r in $rows) { [void]$all.Add($r) }
    } catch {
        Write-Warning "Loi parse $($f.FullName): $_"
    }
}

$elapsed = ((Get-Date) - $startTime).TotalSeconds
Write-Host ("[+] Parse xong {0} entries trong {1:N1}s" -f $all.Count, $elapsed) -ForegroundColor Cyan

if ($all.Count -eq 0) {
    Write-Warning "Khong tim thay request SafeExamBrowser (filter exam-page) trong $Since gan nhat."
    "" | Out-File -FilePath $OutCsv -Encoding utf8
    exit 0
}

# Group by srcip — keep last_seen + count
$summary = $all | Group-Object srcip | ForEach-Object {
    $last = $_.Group | Sort-Object timestamp -Descending | Select-Object -First 1
    [pscustomobject]@{
        srcip       = $_.Name
        request_cnt = $_.Count
        last_seen   = $last.timestamp
        last_url    = $last.url
        user_agent  = $last.user_agent
        cf_edge_ip  = $last.cf_edge_ip
        log_source  = $last.log_source
    }
} | Sort-Object last_seen -Descending

$summary | Export-Csv -Path $OutCsv -NoTypeInformation -Encoding UTF8
$nIp = @($summary).Count
Write-Host "[+] Done. $nIp IP dung SEB + truy cap exam page. Xuat: $OutCsv" -ForegroundColor Green
$summary | Format-Table -AutoSize

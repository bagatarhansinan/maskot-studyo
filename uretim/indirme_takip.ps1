param([switch]$Once)
$files = Get-Content "$PSScriptRoot/indirme_dosyalari.json" -Raw -Encoding UTF8 | ConvertFrom-Json
do {
    if (!$Once) { Clear-Host }
    Write-Host "Maskot Studyo | Indirme takibi | $(Get-Date -Format HH:mm:ss)"
    foreach ($group in ($files | Group-Object model)) {
        [long]$received = 0
        [long]$total = 0
        $complete = 0
        foreach ($f in $group.Group) {
            $hub = if ($f.root -eq 'frame') { "$PSScriptRoot/../motorlar/FramePack/hf_download/hub" } elseif ($env:HF_HUB_CACHE) { $env:HF_HUB_CACHE } elseif ($env:HF_HOME) { "$env:HF_HOME/hub" } else { "$env:USERPROFILE/.cache/huggingface/hub" }
            $base = Join-Path $hub ('models--'+$f.repo.Replace('/','--'))
            $rev = $f.rev
            $ref = Join-Path $base 'refs/main'
            if (Test-Path $ref) { $rev=(Get-Content $ref -Raw).Trim() }
            $target = Get-Item -LiteralPath "$base/snapshots/$rev/$($f.file)" -ErrorAction SilentlyContinue
            $total += $f.size
            if ($target -and $target.Length -eq $f.size) { $received += $f.size; $complete++ }
            elseif ($f.sha) {
                $part = Get-ChildItem -LiteralPath "$base/blobs" -Filter "$($f.sha)*.incomplete" -ErrorAction SilentlyContinue | Measure-Object Length -Maximum
                $received += [Math]::Min([long]$part.Maximum,[long]$f.size)
            }
        }
        $pct=100*$received/$total
        $bars=[int][Math]::Floor($pct/5)
        $status=if($complete -eq $group.Count){'Dosyalar tamam'}else{'Kismi'}
        Write-Host ('{0,-10} [{1}{2}] %{3:N1}   {4:N2}/{5:N2} GB   {6}/{7} dosya   {8}' -f $group.Name,('#'*$bars),('-'*(20-$bars)),$pct,($received/1e9),($total/1e9),$complete,$group.Count,$status)
    }
    Write-Host 'Diskte gorunen veri. Ag aktarimi dosyaya yazilana kadar yuzde sabit kalabilir.'
    if (!$Once) { Start-Sleep -Seconds 5 }
} while (!$Once)

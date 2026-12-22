param(
    [string]$OutputDirectory = '',
    [string]$PythonCommand = 'python'
)
$ErrorActionPreference = 'Stop'
$repoRoot = $PSScriptRoot
$runtimeRoot = Join-Path $repoRoot 'assembly\g1_g2_runtime_v1'
$cliScript = Join-Path $runtimeRoot 'obsidia_product_admin_cli_v1.py'
$inputFile = Join-Path $repoRoot 'P1_CONSOLIDATION\07_VALIDATION\P1_PRODUCT_BUILD05\BUILD05_DEMO_INPUT.json'
if ([string]::IsNullOrWhiteSpace($OutputDirectory)) {
    $stamp = [DateTime]::UtcNow.ToString('yyyyMMddTHHmmssfffZ')
    $OutputDirectory = Join-Path $repoRoot ("P1_CONSOLIDATION\07_VALIDATION\P1_PRODUCT_BUILD05\DEMO_RUN_$stamp")
}
$demoOutput = [System.IO.Path]::GetFullPath($OutputDirectory)
if (-not (Test-Path -LiteralPath $cliScript -PathType Leaf)) { throw 'BUILD05_CLI_NOT_FOUND' }
if (-not (Test-Path -LiteralPath $inputFile -PathType Leaf)) { throw 'BUILD05_SYNTHETIC_INPUT_NOT_FOUND' }
if (Test-Path -LiteralPath $demoOutput) { throw "OUTPUT_DIRECTORY_EXISTS: $demoOutput" }
$null = New-Item -ItemType Directory -Path $demoOutput
$steps = @(
    @{ Name='01 overview'; Args=@('overview','--format','text') },
    @{ Name='02 completeness'; Args=@('completeness','--format','text') },
    @{ Name='03 structure'; Args=@('structure','--format','text') },
    @{ Name='04 service unit'; Args=@('units','--unit','unit:admin','--format','text') },
    @{ Name='05 actors in service'; Args=@('actors','--unit','unit:admin','--format','text') },
    @{ Name='06 actor detail'; Args=@('actor','--actor','actor:ada','--format','text') },
    @{ Name='07 role/functions'; Args=@('roles','--format','text') },
    @{ Name='08 assignments'; Args=@('assignments','--actor','actor:ada','--format','text') },
    @{ Name='09 responsibilities'; Args=@('responsibilities','--actor','actor:ada','--format','text') },
    @{ Name='10 resources'; Args=@('resources','--resource','tool:desk','--format','text') },
    @{ Name='11 missions'; Args=@('missions','--unit','unit:admin','--format','text') },
    @{ Name='12 mission dossier'; Args=@('mission','--mission','mission:admin-review','--format','text') },
    @{ Name='13 task dependencies'; Args=@('tasks','--mission','mission:admin-review','--format','text') },
    @{ Name='14 declared eligibility'; Args=@('eligibility','--actor','actor:ada','--mission','mission:admin-review','--format','text') },
    @{ Name='15 project temporary replacement'; Args=@('project-change','--at','2026-12-18T10:00:00Z','--transition','transition:replace-ada','--format','text') },
    @{ Name='16 impacts of departure'; Args=@('impacts','--at','2026-12-18T10:00:00Z','--transition','transition:replace-ada','--changed-actor','actor:ada','--format','text') },
    @{ Name='17 before after comparison'; Args=@('compare','--at','2026-12-18T10:00:00Z','--transition','transition:replace-ada','--format','text') },
    @{ Name='18 governed review, delegation and native refusal'; Args=@('review','--actor','actor:ada','--mission','mission:admin-review','--assignment','assignment:ada','--prepare-native-mandate-candidate','--format','text') },
    @{ Name='19 explicit local export'; Args=@('export','--mission','mission:admin-review','--format','markdown','--output',(Join-Path $demoOutput 'ADMIN_REVIEW.md')) },
    @{ Name='20 documentary replay'; Args=@('replay','--target-operation','overview','--format','text') }
)
$python = Get-Command $PythonCommand -ErrorAction Stop
Push-Location $repoRoot
try {
    $index = 0
    foreach ($step in $steps) {
        $index++
        $stepArgs = @()
        for ($i=0; $i -lt $step.Args.Count; $i++) {
            if ($step.Args[$i] -eq 'text') { $stepArgs += 'json' }
            else { $stepArgs += $step.Args[$i] }
        }
        $resultFile = Join-Path $demoOutput ('STEP_{0:D2}.json' -f $index)
        if ($stepArgs -notcontains '--output') { $stepArgs += @('--output',$resultFile) }
        $commonArgs = @('--input',$inputFile)
        if ($stepArgs -notcontains '--at') { $commonArgs += @('--at','2026-12-15T10:00:00Z') }
        $argList = $stepArgs + $commonArgs
        $logPath = Join-Path $demoOutput ('STEP_{0:D2}.txt' -f $index)
        Write-Host ("[{0:D2}/20] {1}" -f $index,$step.Name)
        Write-Host ('python assembly/g1_g2_runtime_v1/obsidia_product_admin_cli_v1.py ' + ($argList -join ' '))
        $lines = & $python.Source $cliScript @argList 2>&1
        $exitCode = $LASTEXITCODE
        $text = ($lines | Out-String).TrimEnd()
        [System.IO.File]::WriteAllText($logPath,$text,[System.Text.UTF8Encoding]::new($false))
        Write-Output $text
        if ($exitCode -ne 0) { throw "CLI_STEP_FAILED: $($step.Name); exit=$exitCode; see $logPath" }
    }
    Write-Host "DEMO_COMPLETE: $demoOutput"
    Write-Host 'No registry, permission, mandate, signature or execution operation was performed.'
}
finally { Pop-Location }


$ErrorActionPreference = 'Stop'
$campaignPath = 'C:\Users\User\obsidia-convergence-p1-build-repair\P1_CONSOLIDATION\07_VALIDATION\P1_TRANSLATOR_CODEX1_STRUCTURAL_TRANSFORMATION_ALGEBRA_AND_SHARED_COMPOSITION_20261216'
$profilePath = 'C:\Users\User\obsidia-convergence-p1-build-repair\P1_CONSOLIDATION\07_VALIDATION\P1_ETW_PROVIDER_FAMILY_PROFILE_20261215.json'
$profile = Get-Content -LiteralPath $profilePath -Raw -Encoding UTF8 | ConvertFrom-Json
$providerNames = @($profile.profiles | ForEach-Object { $_.provider } | Where-Object { $_ } | Sort-Object -Unique)
$results = [System.Collections.Generic.List[object]]::new()

foreach ($providerName in $providerNames) {
    try {
        $provider = [System.Diagnostics.Eventing.Reader.ProviderMetadata]::new([string]$providerName)
        $events = [System.Collections.Generic.List[object]]::new()
        foreach ($event in $provider.Events) {
            $fields = [System.Collections.Generic.List[object]]::new()
            $templateXml = [string]$event.Template
            if ($templateXml) {
                try {
                    [xml]$xml = $templateXml
                    foreach ($dataNode in $xml.SelectNodes("//*[local-name()='data']")) {
                        $fields.Add([ordered]@{
                            name = [string]$dataNode.GetAttribute('name')
                            in_type = [string]$dataNode.GetAttribute('inType')
                            out_type = [string]$dataNode.GetAttribute('outType')
                            map = [string]$dataNode.GetAttribute('map')
                            count = [string]$dataNode.GetAttribute('count')
                            length = [string]$dataNode.GetAttribute('length')
                            struct = [string]$dataNode.GetAttribute('struct')
                        })
                    }
                } catch {
                    $fields.Clear()
                }
            }
            $events.Add([ordered]@{
                event_id = [int]$event.Id
                version = [int]$event.Version
                level = [string]$event.Level
                opcode = [string]$event.Opcode
                task = [string]$event.Task
                keywords = [string]$event.Keywords
                name = [string]$event.LogLink.DisplayName
                description = [string]$event.Description
                template_xml = $templateXml
                fields = @($fields)
                fields_available = [bool]($fields.Count -gt 0)
            })
        }
        $results.Add([ordered]@{
            provider = [string]$provider.Name
            guid = [string]$provider.Id
            status = 'LOCAL_PROVIDER_METADATA_READ'
            events = @($events)
        })
    } catch {
        $results.Add([ordered]@{
            provider = [string]$providerName
            guid = $null
            status = 'PROVIDER_METADATA_REFUSED'
            diagnostic = $_.Exception.GetType().FullName + ':' + $_.Exception.Message
            events = @()
        })
    }
}

$os = Get-CimInstance Win32_OperatingSystem
$output = [ordered]@{
    schema = 'IR_ETW_AUTHENTIC_FIELD_SCHEMA_ACQUISITION_V1'
    acquisition_api = 'System.Diagnostics.Eventing.Reader.ProviderMetadata'
    source_profile = [ordered]@{ path = [IO.Path]::GetFileName($profilePath); sha256 = (Get-FileHash -LiteralPath $profilePath -Algorithm SHA256).Hash.ToLowerInvariant() }
    environment = [ordered]@{ os_caption = $os.Caption; os_version = $os.Version; build = $os.BuildNumber; powershell = $PSVersionTable.PSVersion.ToString(); dotnet = [Environment]::Version.ToString() }
    trace_session_started = $false
    events_captured = $false
    provider_invocations = $false
    providers = @($results)
    counts = [ordered]@{
        providers_requested = $providerNames.Count
        providers_read = @($results | Where-Object status -eq 'LOCAL_PROVIDER_METADATA_READ').Count
        events_declared = ($results | ForEach-Object { $_.events.Count } | Measure-Object -Sum).Sum
        events_with_fields = ($results | ForEach-Object { @($_.events | Where-Object fields_available).Count } | Measure-Object -Sum).Sum
        fields_declared = ($results | ForEach-Object { $_.events | ForEach-Object { $_.fields.Count } } | Measure-Object -Sum).Sum
    }
    qualification_boundary = 'Local provider manifest/metadata declarations only; no ETW session, trace, event emission, or payload collection.'
}
$target = Join-Path $campaignPath 'IR_ETW_AUTHENTIC_FIELD_SCHEMA_ACQUISITION.json'
$output | ConvertTo-Json -Depth 30 | Set-Content -LiteralPath $target -Encoding UTF8
Write-Output ($output.counts | ConvertTo-Json -Compress)

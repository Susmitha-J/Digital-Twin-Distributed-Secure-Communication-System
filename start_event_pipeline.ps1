param(
    [string]$DtUsername = "DT_User",
    [Parameter(Mandatory = $true)][string]$DtPassword,
    [string]$RedisUrl = "redis://localhost:6380/0",
    [string]$CpabeHealthUrl = "http://localhost:5001/",
    [string]$FabricHealthUrl = "http://localhost:3000/",
    [switch]$RunExperiment,
    [int]$MaxFiles = 5,
    [int]$Repetitions = 1,
    [int]$Concurrency = 2,
    [string]$ExperimentId = "event-defense-local"
)

$ErrorActionPreference = "Stop"
$repo = Split-Path -Parent $MyInvocation.MyCommand.Path
$python = Join-Path $repo "venv\Scripts\python.exe"
$serviceRoot = Join-Path $repo "DT_AM_Data_Transfer_Service"
$logRoot = Join-Path $repo "experiments\logs\$ExperimentId"
New-Item -ItemType Directory -Force -Path $logRoot | Out-Null

if (-not (Test-Path -LiteralPath $python)) {
    throw "Python environment not found: $python"
}

docker compose -f (Join-Path $repo "docker-compose.events.yml") up -d

$env:REDIS_URL = $RedisUrl
$env:RABBITMQ_URL = "amqp://guest:guest@localhost:5672/%2F"
$env:ANOMALY_REQUIRED = "true"
$env:DT_EVENT_USERNAME = $DtUsername
$env:DT_EVENT_PASSWORD = $DtPassword
$env:FLASK_DEBUG = "false"

function Test-ServicePort([string]$Name, [string]$Url) {
    try {
        Invoke-WebRequest -Uri $Url -UseBasicParsing -TimeoutSec 5 | Out-Null
    } catch {
        if ($_.Exception.Response) {
            Write-Host "$Name responded at $Url (HTTP status is acceptable for a root health probe)."
            return
        }
        throw "$Name is not reachable at $Url. Start it before the pipeline. $($_.Exception.Message)"
    }
}

Test-ServicePort "CP-ABE" $CpabeHealthUrl
Test-ServicePort "Fabric metadata API" $FabricHealthUrl

function Start-PipelineProcess([string]$Name, [string[]]$Arguments, [string]$WorkingDirectory) {
    $stdout = Join-Path $logRoot "$Name.out.log"
    $stderr = Join-Path $logRoot "$Name.err.log"
    $process = Start-Process -FilePath $python -ArgumentList $Arguments `
        -WorkingDirectory $WorkingDirectory -WindowStyle Hidden -PassThru `
        -RedirectStandardOutput $stdout -RedirectStandardError $stderr
    Write-Host "$Name started (PID $($process.Id)); logs: $stdout"
    return $process
}

function Wait-PipelineService(
    [string]$Name,
    [string]$Url,
    [System.Diagnostics.Process]$Process,
    [int]$TimeoutSeconds = 120
) {
    $deadline = (Get-Date).AddSeconds($TimeoutSeconds)
    $stderr = Join-Path $logRoot "$Name.err.log"
    while ((Get-Date) -lt $deadline) {
        if ($Process.HasExited) {
            $details = if (Test-Path -LiteralPath $stderr) {
                (Get-Content -LiteralPath $stderr -Tail 30) -join [Environment]::NewLine
            } else { "No error log was created." }
            throw "$Name exited before becoming ready (exit $($Process.ExitCode)).`n$details"
        }
        try {
            Invoke-WebRequest -Uri $Url -UseBasicParsing -TimeoutSec 3 | Out-Null
            Write-Host "$Name is ready at $Url"
            return
        } catch {
            if ($_.Exception.Response) {
                Write-Host "$Name is ready at $Url"
                return
            }
        }
        Start-Sleep -Seconds 2
    }
    $details = if (Test-Path -LiteralPath $stderr) {
        (Get-Content -LiteralPath $stderr -Tail 30) -join [Environment]::NewLine
    } else { "No error log was created." }
    throw "$Name did not become ready within $TimeoutSeconds seconds.`n$details"
}

function Test-EndpointReady([string]$Url) {
    try {
        Invoke-WebRequest -Uri $Url -UseBasicParsing -TimeoutSec 3 | Out-Null
        return $true
    } catch {
        return [bool]$_.Exception.Response
    }
}

$processes = @()
if (Test-EndpointReady "http://localhost:5004/health") {
    Write-Host "anomaly is already running; reusing it."
} else {
    $anomalyProcess = Start-PipelineProcess "anomaly" @("inference_service.py") (Join-Path $repo "ml-anomaly-detection")
    $processes += $anomalyProcess
    Wait-PipelineService "anomaly" "http://localhost:5004/health" $anomalyProcess 120
}
if (Test-EndpointReady "http://localhost:5000/login") {
    Write-Host "backend is already running; reusing it."
} else {
    $backendProcess = Start-PipelineProcess "backend" @("-m", "backend.app") $serviceRoot
    $processes += $backendProcess
    Wait-PipelineService "backend" "http://localhost:5000/login" $backendProcess 45
}
if (Test-EndpointReady "http://localhost:5002/receive") {
    Write-Host "am is already running; reusing it."
} else {
    $amProcess = Start-PipelineProcess "am" @("-m", "AM.app") $serviceRoot
    $processes += $amProcess
    Wait-PipelineService "am" "http://localhost:5002/receive" $amProcess 45
}

$processes += Start-PipelineProcess "dt-worker" @("-m", "backend.event_worker") $serviceRoot
$processes += Start-PipelineProcess "am-consumer" @("-m", "AM.event_consumer") $serviceRoot

$pidFile = Join-Path $logRoot "pipeline-pids.json"
$processes | Select-Object Id, ProcessName, StartTime | ConvertTo-Json | Set-Content -LiteralPath $pidFile
Write-Host "Pipeline ready. PID record: $pidFile"

if ($RunExperiment) {
    & $python (Join-Path $repo "experiments\run_event_experiments.py") `
        --benign-dir (Join-Path $repo "experiments\data\raw-gcode\benign") `
        --malicious-dir (Join-Path $repo "experiments\data\raw-gcode\malicious") `
        --username $DtUsername --password $DtPassword --max-files $MaxFiles `
        --repetitions $Repetitions --concurrency $Concurrency --tamper `
        --experiment-id $ExperimentId `
        --output-dir (Join-Path $repo "experiments\results\$ExperimentId")
}

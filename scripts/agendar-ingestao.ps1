# Registra no Agendador de Tarefas do Windows a ingestao mensal (PAM + PIM-PF),
# executada dentro do WSL. Rode de novo para alterar dia/hora (a tarefa e substituida).
# Remover: Unregister-ScheduledTask -TaskName ibge-analytics-ingestao-mensal -Confirm:$false
param(
    [ValidateRange(1, 28)][int]$Dia = 15,
    [ValidatePattern('^\d{2}:\d{2}$')][string]$Hora = "09:00",
    [string]$Distro = "Ubuntu",
    [string]$Nome = "ibge-analytics-ingestao-mensal"
)

$ErrorActionPreference = "Stop"

$root = (Resolve-Path (Join-Path $PSScriptRoot "..")).Path
$unidade = $root.Substring(0, 1).ToLower()
$wslScript = "/mnt/$unidade" + ($root.Substring(2) -replace '\\', '/') + "/scripts/ingestao-mensal.sh"
$argumentos = [System.Security.SecurityElement]::Escape("-d $Distro -- bash `"$wslScript`"")

$h, $m = $Hora.Split(':')
$agora = Get-Date
$inicio = Get-Date -Year $agora.Year -Month $agora.Month -Day $Dia -Hour $h -Minute $m -Second 0 -Millisecond 0
if ($inicio -lt $agora) { $inicio = $inicio.AddMonths(1) }
$usuario = [Security.Principal.WindowsIdentity]::GetCurrent().Name

$xml = @"
<?xml version="1.0" encoding="UTF-16"?>
<Task version="1.4" xmlns="http://schemas.microsoft.com/windows/2004/02/mit/task">
  <Triggers>
    <CalendarTrigger>
      <StartBoundary>$($inicio.ToString('yyyy-MM-ddTHH:mm:ss'))</StartBoundary>
      <Enabled>true</Enabled>
      <ScheduleByMonth>
        <DaysOfMonth><Day>$Dia</Day></DaysOfMonth>
        <Months>
          <January/><February/><March/><April/><May/><June/>
          <July/><August/><September/><October/><November/><December/>
        </Months>
      </ScheduleByMonth>
    </CalendarTrigger>
  </Triggers>
  <Principals>
    <Principal id="Author">
      <UserId>$usuario</UserId>
      <LogonType>InteractiveToken</LogonType>
      <RunLevel>LeastPrivilege</RunLevel>
    </Principal>
  </Principals>
  <Settings>
    <MultipleInstancesPolicy>IgnoreNew</MultipleInstancesPolicy>
    <DisallowStartIfOnBatteries>false</DisallowStartIfOnBatteries>
    <StopIfGoingOnBatteries>false</StopIfGoingOnBatteries>
    <StartWhenAvailable>true</StartWhenAvailable>
    <ExecutionTimeLimit>PT1H</ExecutionTimeLimit>
    <Enabled>true</Enabled>
  </Settings>
  <Actions Context="Author">
    <Exec>
      <Command>wsl.exe</Command>
      <Arguments>$argumentos</Arguments>
    </Exec>
  </Actions>
</Task>
"@

Register-ScheduledTask -TaskName $Nome -Xml $xml -Force | Out-Null
$info = Get-ScheduledTask -TaskName $Nome | Get-ScheduledTaskInfo
Write-Host "Tarefa '$Nome' registrada. Proxima execucao: $($info.NextRunTime)"
Write-Host "Comando: wsl.exe -d $Distro -- bash `"$wslScript`""
Write-Host "Log: $root\logs\ingestao.log"

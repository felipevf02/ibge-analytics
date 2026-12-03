# Registra no Agendador de Tarefas do Windows duas ingestoes, executadas dentro do WSL:
#   - mensal (PAM, PIM-PF e BCB): dia 15 as 09:00
#   - semanal (Boletim Focus): segunda-feira as 10:00
# Rode de novo para alterar dia/hora (as tarefas sao substituidas).
# Remover: Unregister-ScheduledTask -TaskName ibge-analytics-ingestao-mensal -Confirm:$false
#          Unregister-ScheduledTask -TaskName ibge-analytics-ingestao-semanal -Confirm:$false
param(
    [ValidateRange(1, 28)][int]$DiaDoMes = 15,
    [ValidatePattern('^\d{2}:\d{2}$')][string]$HoraMensal = "09:00",
    [ValidateSet('Monday', 'Tuesday', 'Wednesday', 'Thursday', 'Friday', 'Saturday', 'Sunday')]
    [string]$DiaDaSemana = "Monday",
    [ValidatePattern('^\d{2}:\d{2}$')][string]$HoraSemanal = "10:00",
    [string]$Distro = "Ubuntu"
)

$ErrorActionPreference = "Stop"

$root = (Resolve-Path (Join-Path $PSScriptRoot "..")).Path
$unidade = $root.Substring(0, 1).ToLower()
$wslRoot = "/mnt/$unidade" + ($root.Substring(2) -replace '\\', '/')
$usuario = [Security.Principal.WindowsIdentity]::GetCurrent().Name
$agora = Get-Date

function Get-Horario([string]$Hora, [datetime]$Base) {
    $h, $m = $Hora.Split(':')
    return Get-Date -Year $Base.Year -Month $Base.Month -Day $Base.Day -Hour $h -Minute $m -Second 0 -Millisecond 0
}

function Register-Ingestao([string]$Nome, [string]$Alvo, [datetime]$Inicio, [string]$Agenda) {
    $argumentos = [System.Security.SecurityElement]::Escape("-d $Distro -- bash `"$wslRoot/scripts/ingestao.sh`" $Alvo")
    $xml = @"
<?xml version="1.0" encoding="UTF-16"?>
<Task version="1.4" xmlns="http://schemas.microsoft.com/windows/2004/02/mit/task">
  <Triggers>
    <CalendarTrigger>
      <StartBoundary>$($Inicio.ToString('yyyy-MM-ddTHH:mm:ss'))</StartBoundary>
      <Enabled>true</Enabled>
      $Agenda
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
    Write-Host "Tarefa '$Nome' registrada ($Alvo). Proxima execucao: $($info.NextRunTime)"
    Write-Host "  Log: $root\logs\$Alvo.log"
}

# Mensal: proximo dia $DiaDoMes no horario indicado.
$mensal = Get-Horario $HoraMensal $agora
$mensal = $mensal.AddDays($DiaDoMes - $mensal.Day)
if ($mensal -lt $agora) { $mensal = $mensal.AddMonths(1) }
$agendaMensal = @"
<ScheduleByMonth>
        <DaysOfMonth><Day>$DiaDoMes</Day></DaysOfMonth>
        <Months>
          <January/><February/><March/><April/><May/><June/>
          <July/><August/><September/><October/><November/><December/>
        </Months>
      </ScheduleByMonth>
"@
Register-Ingestao "ibge-analytics-ingestao-mensal" "ingest-monthly" $mensal $agendaMensal

# Semanal: proximo $DiaDaSemana no horario indicado.
$semanal = Get-Horario $HoraSemanal $agora
while ($semanal.DayOfWeek.ToString() -ne $DiaDaSemana -or $semanal -lt $agora) { $semanal = $semanal.AddDays(1) }
$agendaSemanal = @"
<ScheduleByWeek>
        <DaysOfWeek><$DiaDaSemana/></DaysOfWeek>
        <WeeksInterval>1</WeeksInterval>
      </ScheduleByWeek>
"@
Register-Ingestao "ibge-analytics-ingestao-semanal" "ingest-weekly" $semanal $agendaSemanal

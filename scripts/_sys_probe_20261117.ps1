$procs = Get-CimInstance Win32_Process -Filter "Name='python.exe'"
foreach ($p in $procs) {
  $cl = $p.CommandLine
  if ($cl -and $cl.Length -gt 200) { $cl = $cl.Substring(0,200) }
  Write-Output ("PID=" + $p.ProcessId + " MEM=" + [math]::Round($p.WorkingSetSize/1MB,1) + "MB CMD=" + $cl)
}
$cs = Get-CimInstance Win32_ComputerSystem
Write-Output ("RAM_GB=" + [math]::Round($cs.TotalPhysicalMemory/1GB,1))
$os = Get-CimInstance Win32_OperatingSystem
Write-Output ("FreeRAM_GB=" + [math]::Round($os.FreePhysicalMemory*1KB/1GB,1))
$cpu = Get-CimInstance Win32_Processor | Select-Object -First 1
Write-Output ("CPU=" + $cpu.Name + " cores=" + $cpu.NumberOfCores + " threads=" + $cpu.NumberOfLogicalProcessors)
Write-Output ("LoadPct=" + (Get-CimInstance Win32_Processor | Measure-Object -Property LoadPercentage -Average).Average)

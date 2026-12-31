$ErrorActionPreference = 'SilentlyContinue'
$base = $PSScriptRoot
Write-Host ''
Write-Host '=== VirtuxDesk Server - Status ===' -ForegroundColor Cyan
Write-Host ''
foreach ($svc in 'VirtuxDeskHBBS','VirtuxDeskHBBR') {
    $s = Get-Service $svc -ErrorAction SilentlyContinue
    if ($s) { Write-Host ("{0}: {1}" -f $s.DisplayName, $s.Status) }
    else { Write-Host "$svc: servico nao encontrado" -ForegroundColor Yellow }
}
Write-Host ''
Write-Host 'Enderecos desta maquina (IPv4):'
Get-NetIPAddress -AddressFamily IPv4 | Where-Object { $_.IPAddress -notlike '127.*' } |
    ForEach-Object { Write-Host ("  {0}  ({1})" -f $_.IPAddress, $_.InterfaceAlias) }
$ts = Get-Command tailscale -ErrorAction SilentlyContinue
if ($ts) {
    $tsip = (& tailscale ip -4) 2>$null
    if ($tsip) { Write-Host ("  {0}  (Tailscale)" -f $tsip) }
}
Write-Host ''
$keyFile = Join-Path $base 'bin\id_ed25519.pub'
if (Test-Path $keyFile) {
    Write-Host 'Chave publica do servidor (campo Key dos clientes):' -ForegroundColor Green
    Write-Host ("  {0}" -f (Get-Content $keyFile -Raw).Trim())
} else {
    Write-Host 'Chave publica ainda nao gerada. Inicie os servicos e rode este status de novo.' -ForegroundColor Yellow
}
Write-Host ''
Write-Host 'Portas do servidor escutando:'
foreach ($p in 21115,21116,21117,21118,21119) {
    $l = Get-NetTCPConnection -LocalPort $p -State Listen -ErrorAction SilentlyContinue
    Write-Host ("  {0}: {1}" -f $p, $(if ($l) { 'ouvindo' } else { 'fechada' }))
}
Write-Host ''
Read-Host 'Enter pra fechar'

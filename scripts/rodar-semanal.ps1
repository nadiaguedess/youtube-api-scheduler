# Envia e agenda o lote do dia (pasta lotes\AAAA-MM-DD). Pensado para o Agendador de Tarefas do Windows.
# Uso: powershell -File scripts\rodar-semanal.ps1
$raiz = Split-Path -Parent $PSScriptRoot
$lote = Get-Date -Format "yyyy-MM-dd"
Set-Location $raiz
& "$raiz\.venv\Scripts\python.exe" publicar.py --lote $lote --agendar auto --auto-confirmar *>> "$raiz\envio.log"

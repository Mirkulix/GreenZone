#Requires -RunAsAdministrator
# ============================================================
# IIS Setup: Hohenberg Dashboard (React)
# Ausfuehren als Admin: Rechtsklick -> Als Administrator ausfuehren
# ============================================================

$SiteName = "Hohenberg-Dashboard"
$Port = 8080
$PhysicalPath = "C:\Users\a.b\Desktop\Coding\Gartenpflege\dashboard-react\dist"
$AppPool = "HohenbergDashboardPool"

Write-Host "=== Hohenberg Dashboard IIS Setup ===" -ForegroundColor Green

# 1. Pruefen ob dist-Ordner existiert
if (-not (Test-Path $PhysicalPath)) {
    Write-Host "FEHLER: Build-Ordner nicht gefunden: $PhysicalPath" -ForegroundColor Red
    Write-Host "Zuerst 'npm run build' im dashboard-react Ordner ausfuehren!" -ForegroundColor Yellow
    exit 1
}

Import-Module WebAdministration

# 2. App Pool erstellen
if (-not (Test-Path "IIS:\AppPools\$AppPool")) {
    New-WebAppPool -Name $AppPool
    Write-Host "App Pool '$AppPool' erstellt." -ForegroundColor Cyan
} else {
    Write-Host "App Pool '$AppPool' existiert bereits." -ForegroundColor Yellow
}

# 3. Alte Website entfernen falls vorhanden
if (Get-Website -Name $SiteName -ErrorAction SilentlyContinue) {
    Remove-Website -Name $SiteName
    Write-Host "Alte Website '$SiteName' entfernt." -ForegroundColor Yellow
}

# 4. Pruefen ob Port 8080 schon belegt ist
$existing = Get-Website | Where-Object {
    $_.Bindings.Collection | Where-Object { $_.bindingInformation -eq "*:${Port}:" }
}
if ($existing) {
    Write-Host "WARNUNG: Port $Port wird bereits von '$($existing.Name)' verwendet!" -ForegroundColor Red
    Write-Host "Aendere den Port oben im Script oder stoppe die andere Website." -ForegroundColor Yellow
    exit 1
}

# 5. Website erstellen
New-Website -Name $SiteName `
    -PhysicalPath $PhysicalPath `
    -Port $Port `
    -ApplicationPool $AppPool `
    -Force

Write-Host "Website '$SiteName' erstellt auf Port $Port." -ForegroundColor Green

# 6. Berechtigungen setzen
$acl = Get-Acl $PhysicalPath
$rule = New-Object System.Security.AccessControl.FileSystemAccessRule(
    "IIS_IUSRS", "ReadAndExecute", "ContainerInherit,ObjectInherit", "None", "Allow"
)
$acl.SetAccessRule($rule)
Set-Acl $PhysicalPath $acl
Write-Host "Berechtigungen fuer IIS_IUSRS gesetzt." -ForegroundColor Cyan

# 7. Website starten
Start-Website -Name $SiteName
Write-Host ""
Write-Host "=== FERTIG ===" -ForegroundColor Green
Write-Host "Dashboard erreichbar unter: http://localhost:$Port" -ForegroundColor White
Write-Host "Backend muss auf Port 8510 laufen!" -ForegroundColor Yellow
Write-Host ""
Write-Host "Zum Stoppen:  Stop-Website -Name '$SiteName'" -ForegroundColor Gray
Write-Host "Zum Loeschen: Remove-Website -Name '$SiteName'" -ForegroundColor Gray

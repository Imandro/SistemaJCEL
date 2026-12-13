# Script de Firma Digital para GROUP MZ
# Ejecutar este script como ADMINISTRADOR (Clic derecho -> Ejecutar con PowerShell)

$exePath = Join-Path $PSScriptRoot "dist\SistemaDashboard\SistemaDashboard.exe"
$certName = "GROUP MZ"
$cerPath = Join-Path $PSScriptRoot "dist\Autorizar_GROUP_MZ.cer"

Write-Host "Generando certificado para $certName..." -ForegroundColor Cyan

# Crear el certificado en el almacén del usuario actual (menos restrictivo)
$cert = New-SelfSignedCertificate -Type CodeSigningCert -Subject "CN=$certName" -FriendlyName "Certificado de Firma GROUP MZ" -NotAfter (Get-Date).AddYears(3) -KeyUsage DigitalSignature

if ($cert) {
    Write-Host "Firmando el ejecutable..." -ForegroundColor Cyan
    Set-AuthenticodeSignature -FilePath $exePath -Certificate $cert
    
    Write-Host "Exportando certificado para autorizacion..." -ForegroundColor Cyan
    Export-Certificate -Cert $cert -FilePath $cerPath
    
    Write-Host "`n¡PROCESO COMPLETADO!" -ForegroundColor Green
    Write-Host "1. La aplicacion ha sido firmada por '$certName'." -ForegroundColor White
    Write-Host "2. Se ha creado el archivo '$cerPath'." -ForegroundColor White
    Write-Host "3. Para que Windows no bloquee la app, haz doble clic en '$cerPath' y selecciona 'Instalar certificado' -> 'Máquina local' -> 'Colocar en: Entidades de certificación de raíz de confianza'." -ForegroundColor Yellow
} else {
    Write-Host "Error al crear el certificado. Asegurate de ejecutar como Administrador." -ForegroundColor Red
}

pause

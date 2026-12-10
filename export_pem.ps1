Add-Type -AssemblyName System.Security
$pfx = New-Object System.Security.Cryptography.X509Certificates.X509Certificate2("C:\Users\SMOKE\Desktop\FF2018 SERVER\cert.pfx", "ff2018", [System.Security.Cryptography.X509Certificates.X509KeyStorageFlags]::Exportable)

# Export Cert PEM
$certBytes = $pfx.Export([System.Security.Cryptography.X509Certificates.X509ContentType]::Cert)
$certBase64 = [System.Convert]::ToBase64String($certBytes, [System.Base64FormattingOptions]::InsertLineBreaks)
$certPem = "-----BEGIN CERTIFICATE-----`r`n" + $certBase64 + "`r`n-----END CERTIFICATE-----`r`n"
[System.IO.File]::WriteAllText("C:\Users\SMOKE\Desktop\FF2018 SERVER\cert.pem", $certPem)

# Export Key PEM using RSACryptoServiceProvider
$rsa = [System.Security.Cryptography.X509Certificates.RSACertificateExtensions]::GetRSAPrivateKey($pfx)
if ($rsa) {
    # .NET export
    try {
        $keyBytes = $rsa.ExportPkcs8PrivateKey()
        $keyBase64 = [System.Convert]::ToBase64String($keyBytes, [System.Base64FormattingOptions]::InsertLineBreaks)
        $keyPem = "-----BEGIN PRIVATE KEY-----`r`n" + $keyBase64 + "`r`n-----END PRIVATE KEY-----`r`n"
        [System.IO.File]::WriteAllText("C:\Users\SMOKE\Desktop\FF2018 SERVER\key.pem", $keyPem)
        Write-Output "Successfully exported cert.pem and key.pem"
    } catch {
        Write-Output "ExportPkcs8PrivateKey not available, fallback: $_"
    }
}


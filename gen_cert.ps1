$cert = New-SelfSignedCertificate -DnsName 'connect.garena.com','*.garena.com','version.common.freefiremobile.com','192.168.1.2','localhost' -CertStoreLocation 'cert:\CurrentUser\My'
$pwd = ConvertTo-SecureString -String "ff2018" -Force -AsPlainText
$pfxPath = "C:\Users\SMOKE\Desktop\FF2018 SERVER\cert.pfx"
Export-PfxCertificate -Cert $cert -FilePath $pfxPath -Password $pwd
Write-Output "PFX exported to $pfxPath"


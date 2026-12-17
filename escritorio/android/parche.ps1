# Reaplica los ajustes manuales al proyecto Android generado por `tauri android init`.
# `escritorio/gen/` no se versiona: si se regenera, correr esto antes de compilar.
$ErrorActionPreference = "Stop"

$raiz = Split-Path -Parent $PSScriptRoot
$gen = Join-Path $raiz "gen\android\app\src\main"
$java = Join-Path $gen "java\cl\focuscode\focuscraft\MainActivity.kt"
$manifest = Join-Path $gen "AndroidManifest.xml"
$gradle = Join-Path $raiz "gen\android\app\build.gradle.kts"

if (-not (Test-Path $gen)) {
  throw "No existe $gen. Genera primero el proyecto con: npx tauri android init"
}

Copy-Item (Join-Path $PSScriptRoot "MainActivity.kt") $java -Force

$texto = Get-Content $manifest -Raw
if ($texto -notmatch "ACCESS_LOCAL_NETWORK") {
  $texto = $texto -replace '(<uses-permission android:name="android\.permission\.INTERNET" />)',
    "`$1`n    <uses-permission android:name=`"android.permission.ACCESS_LOCAL_NETWORK`" />"
  Set-Content $manifest $texto -NoNewline -Encoding utf8
}

if (Test-Path $gradle) {
  $g = Get-Content $gradle -Raw
  $g = $g -replace "compileSdk\s*=\s*37", "compileSdk = 36"
  $g = $g -replace "targetSdk\s*=\s*37", "targetSdk = 36"
  Set-Content $gradle $g -NoNewline -Encoding utf8
}

Write-Host "Proyecto Android parcheado (MainActivity, ACCESS_LOCAL_NETWORK, SDK 36)."

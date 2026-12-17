# Launch a local-only process. Environment overrides live only in this shell.
$ErrorActionPreference = 'Stop'
$root = Split-Path -Parent $PSScriptRoot
$local = Join-Path $root '.local'
$binary = Join-Path $local 'ollama\ollama.exe'
if (Test-Path -LiteralPath $binary) {
  $env:OLLAMA_MODELS = Join-Path $local 'models'
} else {
  $binary = (Get-Command 'ollama.exe' -ErrorAction Stop).Source
}
$env:OLLAMA_HOST = '127.0.0.1:11434'
$env:OLLAMA_NO_CLOUD = '1'
$env:OLLAMA_NUM_PARALLEL = '1'
$env:OLLAMA_MAX_LOADED_MODELS = '1'
& $binary serve
exit $LASTEXITCODE

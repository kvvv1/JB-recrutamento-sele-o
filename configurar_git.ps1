# Script de Configuração Git para GitHub
# Execute este script no PowerShell como Administrador

Write-Host "=== Configuração Git para GitHub ===" -ForegroundColor Cyan
Write-Host ""

# Verificar se está em um repositório Git
if (-not (Test-Path .git)) {
    Write-Host "Inicializando repositório Git..." -ForegroundColor Yellow
    git init
    Write-Host "✓ Repositório inicializado" -ForegroundColor Green
}

# Verificar configuração de usuário
Write-Host ""
Write-Host "Configuração atual:" -ForegroundColor Cyan
$userName = git config user.name
$userEmail = git config user.email
Write-Host "  Nome: $userName" -ForegroundColor White
Write-Host "  Email: $userEmail" -ForegroundColor White

# Verificar remote
Write-Host ""
Write-Host "Remotes configurados:" -ForegroundColor Cyan
git remote -v

Write-Host ""
Write-Host "=== INSTRUÇÕES PARA RESOLVER ACESSO NEGADO ===" -ForegroundColor Yellow
Write-Host ""
Write-Host "1. CRIE UM TOKEN NO GITHUB:" -ForegroundColor Cyan
Write-Host "   Acesse: https://github.com/settings/tokens" -ForegroundColor White
Write-Host "   Clique em 'Generate new token (classic)'" -ForegroundColor White
Write-Host "   Selecione a permissão 'repo'" -ForegroundColor White
Write-Host "   COPIE O TOKEN gerado" -ForegroundColor Red
Write-Host ""
Write-Host "2. CONFIGURE O REMOTE:" -ForegroundColor Cyan
Write-Host "   git remote add origin https://github.com/SEU_USUARIO/SEU_REPOSITORIO.git" -ForegroundColor White
Write-Host "   OU se já existe:" -ForegroundColor White
Write-Host "   git remote set-url origin https://github.com/SEU_USUARIO/SEU_REPOSITORIO.git" -ForegroundColor White
Write-Host ""
Write-Host "3. FAÇA O PUSH:" -ForegroundColor Cyan
Write-Host "   git add ." -ForegroundColor White
Write-Host "   git commit -m 'Initial commit'" -ForegroundColor White
Write-Host "   git push -u origin main" -ForegroundColor White
Write-Host "   Quando pedir senha, COLE O TOKEN (não sua senha!)" -ForegroundColor Red
Write-Host ""
Write-Host "4. ALTERNATIVA - USAR SSH:" -ForegroundColor Cyan
Write-Host "   Veja o arquivo SOLUCAO_AUTENTICACAO_GITHUB.md para instruções completas" -ForegroundColor White
Write-Host ""

# Limpar credenciais antigas
Write-Host "Deseja limpar credenciais antigas do GitHub? (S/N)" -ForegroundColor Yellow
$limpar = Read-Host
if ($limpar -eq "S" -or $limpar -eq "s") {
    Write-Host "Limpando credenciais antigas..." -ForegroundColor Yellow
    cmdkey /delete:git:https://github.com 2>$null
    cmdkey /delete:LegacyGeneric:target=git:https://github.com 2>$null
    Write-Host "✓ Credenciais limpas" -ForegroundColor Green
}

Write-Host ""
Write-Host "=== Configuração do Credential Helper ===" -ForegroundColor Cyan
Write-Host "Configurando Git Credential Manager..." -ForegroundColor Yellow
git config --global credential.helper manager-core
Write-Host "✓ Credential Helper configurado" -ForegroundColor Green

Write-Host ""
Write-Host "Pronto! Agora siga as instruções acima para configurar seu token." -ForegroundColor Green

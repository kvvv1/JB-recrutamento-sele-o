# Solução para Problemas de Autenticação no GitHub

## Problema: Acesso Negado ao Fazer Push

O GitHub não aceita mais senhas via HTTPS desde agosto de 2021. Você precisa usar um **Personal Access Token (PAT)** ou **SSH**.

---

## Solução 1: Usar Personal Access Token (PAT) - RECOMENDADO

### Passo 1: Criar um Token no GitHub

1. Acesse: https://github.com/settings/tokens
2. Clique em **"Generate new token"** → **"Generate new token (classic)"**
3. Dê um nome descritivo (ex: "Sistema RS - Desenvolvimento")
4. Selecione as permissões necessárias:
   - ✅ `repo` (acesso completo aos repositórios)
   - ✅ `workflow` (se usar GitHub Actions)
5. Clique em **"Generate token"**
6. **COPIE O TOKEN IMEDIATAMENTE** (você não verá ele novamente!)

### Passo 2: Configurar o Remote com Token

#### Opção A: Usar Token na URL (temporário)
```bash
git remote set-url origin https://SEU_TOKEN@github.com/USUARIO/REPOSITORIO.git
```

#### Opção B: Usar Credential Manager (recomendado)
```bash
# Configurar o remote normalmente
git remote add origin https://github.com/USUARIO/REPOSITORIO.git

# Quando fizer push, o Git pedirá credenciais:
# Username: seu_usuario_github
# Password: COLE_O_TOKEN_AQUI (não use sua senha!)
```

#### Opção C: Usar Git Credential Manager (Windows)
```bash
# O Windows Credential Manager armazenará o token automaticamente
git config --global credential.helper manager-core
```

### Passo 3: Testar o Push
```bash
git add .
git commit -m "Initial commit"
git push -u origin main
# ou
git push -u origin master
```

---

## Solução 2: Usar SSH (Alternativa)

### Passo 1: Gerar Chave SSH
```bash
# Gerar nova chave SSH
ssh-keygen -t ed25519 -C "kaikevns1@gmail.com"

# Pressione Enter para aceitar o local padrão
# Digite uma senha (opcional, mas recomendado)
```

### Passo 2: Adicionar Chave ao SSH Agent
```bash
# Iniciar o ssh-agent
eval "$(ssh-agent -s)"

# Adicionar a chave
ssh-add ~/.ssh/id_ed25519
```

### Passo 3: Adicionar Chave Pública ao GitHub

1. Copie o conteúdo da chave pública:
```bash
cat ~/.ssh/id_ed25519.pub
```

2. No GitHub:
   - Acesse: https://github.com/settings/keys
   - Clique em **"New SSH key"**
   - Cole a chave pública
   - Salve

### Passo 4: Configurar Remote com SSH
```bash
# Remover remote HTTPS (se existir)
git remote remove origin

# Adicionar remote SSH
git remote add origin git@github.com:USUARIO/REPOSITORIO.git

# Testar conexão SSH
ssh -T git@github.com
```

### Passo 5: Fazer Push
```bash
git push -u origin main
```

---

## Solução 3: Limpar Credenciais Antigas (Windows)

Se você já tentou antes e está dando erro, limpe as credenciais antigas:

### Via PowerShell:
```powershell
# Ver credenciais armazenadas
cmdkey /list

# Remover credenciais do GitHub
cmdkey /delete:git:https://github.com

# Ou remover todas as credenciais do Git
cmdkey /delete:LegacyGeneric:target=git:https://github.com
```

### Via Git Config:
```bash
# Remover credenciais do Git
git config --global --unset credential.helper
git config --system --unset credential.helper

# Reconfigurar
git config --global credential.helper manager-core
```

---

## Verificar Configuração Atual

```bash
# Ver remote configurado
git remote -v

# Ver configuração de usuário
git config user.name
git config user.email

# Ver todas as configurações
git config --list
```

---

## Comandos Úteis

```bash
# Inicializar repositório (se ainda não foi feito)
git init

# Adicionar todos os arquivos
git add .

# Fazer commit inicial
git commit -m "Initial commit"

# Configurar branch principal
git branch -M main

# Adicionar remote (substitua USUARIO e REPOSITORIO)
git remote add origin https://github.com/USUARIO/REPOSITORIO.git

# Fazer push
git push -u origin main
```

---

## Troubleshooting

### Erro: "remote: Support for password authentication was removed"
**Solução**: Use um Personal Access Token ao invés de senha.

### Erro: "Permission denied (publickey)"
**Solução**: Configure SSH ou use HTTPS com token.

### Erro: "fatal: could not read Username"
**Solução**: Configure o remote corretamente ou use SSH.

### Token não funciona
**Solução**:
- Verifique se o token tem permissão `repo`
- Verifique se o token não expirou
- Gere um novo token

---

## Recomendação Final

Para desenvolvimento local no Windows, recomendo usar **HTTPS com Personal Access Token** e o **Git Credential Manager** do Windows, que armazenará suas credenciais de forma segura.

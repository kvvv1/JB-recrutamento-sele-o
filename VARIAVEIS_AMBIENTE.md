# Variáveis de Ambiente - SQL_SERVER_CONNECTION_STRING

## Onde estão definidas?

As variáveis `SQL_SERVER_CONNECTION_STRING` e `JBC_SQL_SERVER_CONNECTION_STRING` **NÃO estão definidas em nenhum arquivo do código**. Elas são lidas de **variáveis de ambiente do sistema operacional**.

## Variáveis utilizadas no sistema:

### 1. `SQL_SERVER_CONNECTION_STRING`
- **Onde é usada**: Função `get_sql_server_connection()` no arquivo `app.py` (linha 114)
- **Uso**: Conexão principal com o banco de dados SQL Server
- **Formato esperado**:
  ```
  DRIVER={ODBC Driver 17 for SQL Server};SERVER=servidor;DATABASE=banco;UID=usuario;PWD=senha
  ```

### 2. `JBC_SQL_SERVER_CONNECTION_STRING`
- **Onde é usada**: Função `get_jbc_connection()` no arquivo `app.py` (linha 119)
- **Uso**: Conexão secundária com banco de dados SQL Server JBC
- **Formato esperado**:
  ```
  DRIVER={ODBC Driver 17 for SQL Server};SERVER=servidor;DATABASE=banco;UID=usuario;PWD=senha
  ```

### 3. `SECRET_KEY`
- **Onde é usada**: Configuração do Flask em `app.py` (linha 181) e `config.py` (linha 4)
- **Uso**: Chave secreta para sessões e segurança do Flask
- **Valor padrão**: `'change-me'` (NÃO seguro para produção!)

## Como definir essas variáveis?

### Opção 1: Arquivo .env (RECOMENDADO)

Crie um arquivo `.env` na raiz do projeto com o seguinte conteúdo:

```env
SECRET_KEY=sua-chave-secreta-aqui
SQL_SERVER_CONNECTION_STRING=DRIVER={ODBC Driver 17 for SQL Server};SERVER=seu_servidor;DATABASE=seu_banco;UID=seu_usuario;PWD=sua_senha
JBC_SQL_SERVER_CONNECTION_STRING=DRIVER={ODBC Driver 17 for SQL Server};SERVER=servidor_jbc;DATABASE=banco_jbc;UID=usuario_jbc;PWD=senha_jbc
```

**IMPORTANTE**: Você precisa instalar `python-dotenv` e carregar o arquivo `.env` no início do `app.py`:

```python
from dotenv import load_dotenv
load_dotenv()  # Carrega variáveis do arquivo .env
```

### Opção 2: Variáveis de Ambiente do Windows (Sistema)

#### Via PowerShell (temporário - apenas para a sessão atual):
```powershell
$env:SQL_SERVER_CONNECTION_STRING = "DRIVER={ODBC Driver 17 for SQL Server};SERVER=servidor;DATABASE=banco;UID=usuario;PWD=senha"
$env:JBC_SQL_SERVER_CONNECTION_STRING = "DRIVER={ODBC Driver 17 for SQL Server};SERVER=servidor_jbc;DATABASE=banco_jbc;UID=usuario_jbc;PWD=senha_jbc"
$env:SECRET_KEY = "sua-chave-secreta-aqui"
```

#### Via Painel de Controle (permanente):
1. Abra **Painel de Controle** → **Sistema** → **Configurações avançadas do sistema**
2. Clique em **Variáveis de Ambiente**
3. Em **Variáveis do usuário** ou **Variáveis do sistema**, clique em **Novo**
4. Adicione cada variável:
   - Nome: `SQL_SERVER_CONNECTION_STRING`
   - Valor: `DRIVER={ODBC Driver 17 for SQL Server};SERVER=...;DATABASE=...;UID=...;PWD=...`

### Opção 3: Via linha de comando (permanente no Windows):
```cmd
setx SQL_SERVER_CONNECTION_STRING "DRIVER={ODBC Driver 17 for SQL Server};SERVER=servidor;DATABASE=banco;UID=usuario;PWD=senha"
setx JBC_SQL_SERVER_CONNECTION_STRING "DRIVER={ODBC Driver 17 for SQL Server};SERVER=servidor_jbc;DATABASE=banco_jbc;UID=usuario_jbc;PWD=senha_jbc"
setx SECRET_KEY "sua-chave-secreta-aqui"
```

**Nota**: Após usar `setx`, você precisa fechar e reabrir o terminal/PowerShell.

## Verificar se as variáveis estão definidas:

### No PowerShell:
```powershell
$env:SQL_SERVER_CONNECTION_STRING
$env:JBC_SQL_SERVER_CONNECTION_STRING
$env:SECRET_KEY
```

### No Python:
```python
import os
print(os.environ.get('SQL_SERVER_CONNECTION_STRING'))
print(os.environ.get('JBC_SQL_SERVER_CONNECTION_STRING'))
print(os.environ.get('SECRET_KEY'))
```

## Exemplo de String de Conexão:

```
DRIVER={ODBC Driver 17 for SQL Server};SERVER=192.168.1.100;DATABASE=SistemaRS;UID=sa;PWD=MinhaSenha123
```

Ou usando autenticação do Windows:
```
DRIVER={ODBC Driver 17 for SQL Server};SERVER=192.168.1.100;DATABASE=SistemaRS;Trusted_Connection=yes;
```

## Onde essas variáveis são usadas no código:

1. **app.py** (linha 114): `get_sql_server_connection()` - Usa `SQL_SERVER_CONNECTION_STRING`
2. **app.py** (linha 119): `get_jbc_connection()` - Usa `JBC_SQL_SERVER_CONNECTION_STRING`
3. **app.py** (linha 181): Configuração do Flask - Usa `SECRET_KEY`
4. **config.py** (linha 4): Classe Config - Usa `SECRET_KEY`
5. **test_curriculo_db.py** (linha 15): Testes - Usa `SQL_SERVER_CONNECTION_STRING`
6. **verificar_curriculo_detalhado.py** (linha 13): Script de verificação - Usa `SQL_SERVER_CONNECTION_STRING`

## Recomendação:

Use a **Opção 1 (arquivo .env)** pois é mais fácil de gerenciar e não polui as variáveis de ambiente do sistema. Lembre-se de:
- ✅ Adicionar `.env` ao `.gitignore` (já está lá)
- ✅ Criar um `.env.example` com valores de exemplo (sem senhas reais)
- ✅ Instalar `python-dotenv`: `pip install python-dotenv`
- ✅ Adicionar `python-dotenv` ao `requirements.txt`

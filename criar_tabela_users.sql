-- Script para criar a tabela users no banco de dados SistemaRS
-- Execute este script no SQL Server Management Studio ou via pyodbc

USE SistemaRS;
GO

-- Verificar se a tabela já existe e removê-la (opcional - descomente se necessário)
-- IF OBJECT_ID('users', 'U') IS NOT NULL
--     DROP TABLE users;
-- GO

-- Criar a tabela users
IF NOT EXISTS (SELECT * FROM sys.objects WHERE object_id = OBJECT_ID(N'[dbo].[users]') AND type in (N'U'))
BEGIN
    CREATE TABLE users (
        id INT IDENTITY(1,1) PRIMARY KEY,
        username NVARCHAR(100) NOT NULL UNIQUE,
        name NVARCHAR(255) NOT NULL,
        email NVARCHAR(255) NOT NULL,
        password NVARCHAR(255) NOT NULL,
        is_admin INT NOT NULL DEFAULT 0,
        created_at DATETIME DEFAULT GETDATE(),
        updated_at DATETIME DEFAULT GETDATE()
    );

    PRINT 'Tabela users criada com sucesso!';
END
ELSE
BEGIN
    PRINT 'Tabela users já existe.';
END
GO

-- Criar índices para melhorar performance
IF NOT EXISTS (SELECT * FROM sys.indexes WHERE name = 'IX_users_username')
BEGIN
    CREATE INDEX IX_users_username ON users(username);
    PRINT 'Índice IX_users_username criado com sucesso!';
END
GO

IF NOT EXISTS (SELECT * FROM sys.indexes WHERE name = 'IX_users_email')
BEGIN
    CREATE INDEX IX_users_email ON users(email);
    PRINT 'Índice IX_users_email criado com sucesso!';
END
GO

-- Inserir usuário administrador padrão (senha: admin123)
-- Hash da senha 'admin123' usando werkzeug: pbkdf2:sha256:600000$...
-- Você pode gerar um novo hash executando: python -c "from werkzeug.security import generate_password_hash; print(generate_password_hash('admin123'))"
IF NOT EXISTS (SELECT * FROM users WHERE username = 'admin')
BEGIN
    INSERT INTO users (username, name, email, password, is_admin)
    VALUES (
        'admin',
        'Administrador',
        'admin@sistemars.com',
        'pbkdf2:sha256:600000$your_hash_here',  -- Substitua pelo hash real
        1
    );
    PRINT 'Usuário administrador padrão criado!';
END
ELSE
BEGIN
    PRINT 'Usuário administrador já existe.';
END
GO

-- Verificar estrutura da tabela
SELECT
    COLUMN_NAME,
    DATA_TYPE,
    IS_NULLABLE,
    COLUMN_DEFAULT
FROM INFORMATION_SCHEMA.COLUMNS
WHERE TABLE_NAME = 'users'
ORDER BY ORDINAL_POSITION;
GO

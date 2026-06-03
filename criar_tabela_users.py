#!/usr/bin/env python3
# -*- coding: utf-8 -*-
"""
Script para criar a tabela users no banco de dados SistemaRS
Execute este script para criar a tabela users automaticamente
"""

import pyodbc
from werkzeug.security import generate_password_hash

def criar_tabela_users():
    """Cria a tabela users no banco de dados"""

    # String de conexão
    connection_string = "DRIVER={ODBC Driver 18 for SQL Server};SERVER=SRVDB01;DATABASE=SistemaRS;UID=sa;PWD=jblimpeza2015;TrustServerCertificate=yes;Encrypt=yes;"

    try:
        # Conectar ao banco
        conn = pyodbc.connect(connection_string)
        cursor = conn.cursor()

        print("✅ Conectado ao banco de dados SistemaRS com sucesso!")

        # Verificar se a tabela já existe
        cursor.execute("""
            SELECT TABLE_NAME
            FROM INFORMATION_SCHEMA.TABLES
            WHERE TABLE_NAME = 'users'
        """)

        if cursor.fetchone():
            print("⚠️  Tabela 'users' já existe!")
            resposta = input("Deseja recriar a tabela? (s/N): ")
            if resposta.lower() != 's':
                print("Operação cancelada.")
                return
            cursor.execute("DROP TABLE users")
            print("Tabela antiga removida.")

        # Criar a tabela users
        cursor.execute("""
            CREATE TABLE users (
                id INT IDENTITY(1,1) PRIMARY KEY,
                username NVARCHAR(100) NOT NULL UNIQUE,
                name NVARCHAR(255) NOT NULL,
                email NVARCHAR(255) NOT NULL,
                password NVARCHAR(255) NOT NULL,
                is_admin INT NOT NULL DEFAULT 0,
                created_at DATETIME DEFAULT GETDATE(),
                updated_at DATETIME DEFAULT GETDATE()
            )
        """)

        print("✅ Tabela 'users' criada com sucesso!")

        # Criar índices
        try:
            cursor.execute("CREATE INDEX IX_users_username ON users(username)")
            print("✅ Índice IX_users_username criado!")
        except Exception as e:
            print(f"⚠️  Erro ao criar índice username: {e}")

        try:
            cursor.execute("CREATE INDEX IX_users_email ON users(email)")
            print("✅ Índice IX_users_email criado!")
        except Exception as e:
            print(f"⚠️  Erro ao criar índice email: {e}")

        # Criar usuário administrador padrão
        senha_admin = 'admin123'
        senha_hash = generate_password_hash(senha_admin)

        cursor.execute("""
            INSERT INTO users (username, name, email, password, is_admin)
            VALUES (?, ?, ?, ?, ?)
        """, ('admin', 'Administrador', 'admin@sistemars.com', senha_hash, 1))

        print(f"✅ Usuário administrador criado!")
        print(f"   Username: admin")
        print(f"   Senha: {senha_admin}")
        print(f"   ⚠️  ALTERE A SENHA APÓS O PRIMEIRO LOGIN!")

        # Commit das alterações
        conn.commit()

        # Verificar estrutura da tabela
        cursor.execute("""
            SELECT COLUMN_NAME, DATA_TYPE, IS_NULLABLE, COLUMN_DEFAULT
            FROM INFORMATION_SCHEMA.COLUMNS
            WHERE TABLE_NAME = 'users'
            ORDER BY ORDINAL_POSITION
        """)

        print("\n📋 Estrutura da tabela 'users':")
        print("-" * 80)
        print(f"{'Coluna':<20} {'Tipo':<20} {'Nulo':<10} {'Padrão'}")
        print("-" * 80)

        for row in cursor.fetchall():
            col_name, data_type, is_nullable, default_val = row
            default_val = str(default_val) if default_val else 'NULL'
            print(f"{col_name:<20} {data_type:<20} {is_nullable:<10} {default_val}")

        cursor.close()
        conn.close()

        print("\n✅ Processo concluído com sucesso!")

    except Exception as e:
        print(f"❌ Erro ao criar tabela: {e}")
        import traceback
        traceback.print_exc()

if __name__ == "__main__":
    print("=" * 80)
    print("Script de Criação da Tabela Users")
    print("=" * 80)
    print()
    criar_tabela_users()

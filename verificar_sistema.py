#!/usr/bin/env python3
# -*- coding: utf-8 -*-
"""Script para verificar se o sistema está pronto para iniciar"""

from app import get_sql_server_connection

try:
    print("🔍 Verificando sistema...")
    print()

    # Testar conexão
    print("1. Testando conexão com banco de dados...")
    conn = get_sql_server_connection()
    print("   ✅ Conexão OK!")

    # Verificar tabela users
    print("2. Verificando tabela 'users'...")
    cursor = conn.cursor()
    cursor.execute("SELECT TABLE_NAME FROM INFORMATION_SCHEMA.TABLES WHERE TABLE_NAME = 'users'")
    result = cursor.fetchone()

    if result:
        print("   ✅ Tabela 'users' existe!")

        # Contar usuários
        cursor.execute("SELECT COUNT(*) FROM users")
        count = cursor.fetchone()[0]
        print(f"   📊 Total de usuários: {count}")
    else:
        print("   ❌ Tabela 'users' NÃO existe!")
        print("   💡 Execute: python criar_tabela_users.py")

    cursor.close()
    conn.close()

    print()
    print("✅ Sistema pronto para iniciar!")
    print("💡 Execute: python app.py")

except Exception as e:
    print(f"❌ Erro: {e}")
    import traceback
    traceback.print_exc()

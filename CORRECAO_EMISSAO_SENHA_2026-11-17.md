# Emissão de senhas — correção de 17/11/2026

O botão “Pegar Senha” enviava a requisição, mas `/create_ticket` retornava HTTP 500. A regressão veio da interação entre o gatilho `rs_ticket_dates`, adicionado na estabilização, e o comando antigo `INSERT ... OUTPUT Inserted.id` da emissão. O SQL Server 2008 rejeita OUTPUT sem INTO quando a tabela tem gatilhos ativos, com erro 334 / SQLSTATE 42000. A falha foi reproduzida na cópia isolada do banco, sem inserir a senha.

A rota também retornava texto simples no erro, enquanto o navegador esperava JSON. O tratamento da tela deixava a mensagem somente no console. Além disso, o evento `new_ticket` procurava um elemento `ticket-list` inexistente; a tabela correta é `ticket-list-waiting`. Esse problema antigo na apresentação apareceu ao validar a emissão completa.

## Correção

- Removido o OUTPUT incompatível; o ID já é atribuído explicitamente pela própria rotina. O gatilho de datas foi preservado.
- Número da senha e IDs são atribuídos na mesma transação, protegida por bloqueio de emissão. A numeração utiliza a mesma conexão.
- Conexão inicializada com segurança, rollback em erro e fechamento garantido. Falhas e validações retornam JSON; logs registram SQLSTATE, códigos SQL e identificador da operação sem imprimir formulários.
- O evento em tempo real e a confirmação HTTP atualizam a mesma função da lista, com proteção contra linhas repetidas. O botão fica desabilitado durante a emissão, e falhas de confirmação ficam visíveis.

## Validação

Passaram os 18 testes de persistência e integração, incluindo um teste novo da rota com o gatilho SQL realmente ativo. Foram conferidos commit, nascimento, data auxiliar, evento Socket.IO, sessão expirada e erros de validação em JSON.

No Edge, em base isolada, o teste clicou em “Verificar CPF” e “Pegar Senha”: ocorreu uma única requisição de criação, uma única senha gravada, uma única linha na lista e vínculo com a ficha, mantendo o nascimento em 27/12/2004, sem erros JavaScript. Nenhuma senha de teste foi criada em produção.

A produção foi reiniciada pela tarefa supervisionada. O teste de nascimento inválido verifica o contrato JSON antes de qualquer inserção. Usuários com o painel aberto precisam recarregar a página para receber o JavaScript corrigido.

A validação anterior da estabilização não cobriu o clique completo para emitir uma senha; essa lacuna permitiu a regressão. Os novos testes ficam em `scripts/validate_ticket_creation.py`, `scripts/browser_ticket_creation.py` e `tests/test_ticket_creation_sql.py`. O snapshot para reversão está na área privada de manutenção.

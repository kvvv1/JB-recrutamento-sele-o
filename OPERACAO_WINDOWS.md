# Operação do Sistema RS no Windows

O processo de produção usa `venv\Scripts\python.exe -u server.py`, sem debug ou recarregamento automático. O ambiente virtual foi preservado; a instalação base do Python 3.11.9 fica em `private_runtime\python311`, acessível à conta Serviço Local. As bibliotecas efetivamente validadas estão em `requirements-windows.lock.txt`; componentes nativos de PDF e ODBC continuam necessários no Windows.

## Inicialização e parada

A tarefa `SistemaRS` inicia com o Windows, após 30 segundos, em instância única, sem limite de duração. O script supervisor tenta reiniciar o Python até três vezes, com intervalo de um minuto. Após cinco minutos de execução, uma nova sequência de falhas tem sua contagem reiniciada. A configuração do Agendador também prevê três tentativas para falhas da tarefa. O teste de queda do processo deve validar o supervisor, porque o Agendador desta máquina não reiniciou diretamente um programa filho encerrado.

```powershell
Start-ScheduledTask -TaskName SistemaRS
Get-ScheduledTaskInfo -TaskName SistemaRS
Invoke-RestMethod http://127.0.0.1:5050/health/ready
.\scripts\stop_windows.ps1 -Port 5050
```

`executar.ps1` e `executar.bat` acionam a tarefa instalada. Para reinstalar a configuração da tarefa, execute `scripts\install_windows_task.ps1` em um terminal administrativo. Para validação isolada, os scripts aceitam `-Validation -Port 5052`; o nome da base de teste fica em `private_runtime\validation_state.json`.

## Diagnóstico e dados de recuperação

- `/health/live` verifica a aplicação; `/health/ready` verifica acesso à estrutura necessária no banco.
- `private_runtime\logs\system.log` registra categoria, rota, duração e identificador da operação, com rotação de 10 MB e cinco cópias. Formulários completos não são registrados.
- `supervisor.log` registra quedas e tentativas. Os arquivos de saída e erro da inicialização são preservados com horário ao iniciar outra instância.
- `/admin/backups` consulta o catálogo privado. Selecione uma versão para comparar e recuperar campos específicos. A restauração respeita a versão atual da ficha e exige administrador.
- `private_runtime\recovery\catalog.sqlite3` contém rascunhos e o manifesto de integridade. `legacy` preserva os arquivos originais. Conteúdos diferentes permanecem separados; repetições têm contagem e horários. A classificação de arquivo antigo é atualizada ao consultar o catálogo, após 30 dias. Não há exclusão histórica.
- `dbo.rs_form_operations` guarda versão anterior, posterior, usuário e operação na mesma transação da ficha. A repetição do mesmo identificador confirma o resultado já gravado.
- `.env` contém conexões e chave de sessão; não deve ser publicado. O login da aplicação não é administrador do SQL Server. As credenciais de manutenção e snapshots ficam em `private_runtime\deployments`, restritos aos administradores e ao sistema.

“Salvo no banco” exige confirmação do SQL Server. “Rascunho preservado” não equivale a ficha atualizada. Em conflito, compare os campos; em sessão expirada, entre novamente antes de recuperar o rascunho. Os três grupos de CPFs equivalentes continuam preservados e exigem seleção por ID.

## Validação de alterações futuras

Use uma base cujo nome comece com `SistemaRS_Validation_`; os testes recusam gravar dados de teste em produção. Configure `RS_DATABASE` e, para o navegador, `RS_TEST_URL`. Na versão publicada, os testes de interface importam `app`; durante uma transição, `RS_APP_MODULE` pode apontar para o módulo em validação. Os geradores `build_staging.py` e `build_templates.py` são ferramentas da migração inicial; não devem reaplicar transformações sobre arquivos já migrados.

```powershell
$env:RS_DATABASE = 'SistemaRS_Validation_EXEMPLO'
$env:RS_TEST_URL = 'http://127.0.0.1:5052'
.\venv\Scripts\python.exe -m pytest -q tests
.\venv\Scripts\python.exe scripts\smoke_web.py
.\venv\Scripts\python.exe scripts\browser_validation.py
.\venv\Scripts\python.exe scripts\load_validation.py
```

Os testes de navegador exigem Playwright e Edge; a medição de recursos exige psutil. Não execute testes de carga em produção. A base de validação, os arquivos privados e os logs contêm informações reais e precisam permanecer sob os mesmos controles do sistema.

## Reversão

Interrompa a tarefa e confirme a liberação da porta antes de trocar código ou estrutura. Os snapshots anteriores e a localização do backup SQL verificado estão em `private_runtime\deployments`; a migração é aditiva. Não restaure um backup completo sobre produção ativa, pois isso apagaria alterações posteriores.

Para voltar ao código legado, o script `migrations\rollback_001_compatibility.sql` remove somente o índice/colunas auxiliares de identificação e concorrência incompatíveis com ele. Ele preserva campos de negócio, auditoria, datas auxiliares e arquivos de recuperação. Execute-o apenas com a aplicação parada, restaure o código e os templates correspondentes e valide a conexão antes de liberar usuários. As versões e anotações preservadas não devem ser apagadas. Para reverter uma correção pontual, compare o snapshot específico e faça uma nova operação auditada, preservando alterações posteriores.

Uma reinicialização completa do Windows não faz parte do teste automatizado. O gatilho de inicialização é conferido pela configuração da tarefa; o teste real de boot requer uma janela de manutenção.

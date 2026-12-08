# Correções e estabilização — 16/11/2026

As correções foram publicadas no Windows, mantendo Flask, Socket.IO e SQL Server 2008. O servidor atende na porta 5050 pela tarefa `SistemaRS`, sob a conta Serviço Local. O código anterior, os templates, a configuração do ambiente e um backup SQL COPY_ONLY com checksum verificado foram preservados para reversão.

## Salvamento e datas

O salvamento automático, manual, de avaliações e documentos usa o mesmo serviço. A identificação considera CPF sem máscara; alterações usam ID e rowversion. A criação é protegida por transação e bloqueio por CPF. Os três grupos de CPFs equivalentes foram preservados, sem mesclar ou excluir fichas. A produção continua com 12.934 registros.

As requisições levam somente alterações e um identificador de operação. Ausência de campo preserva seu valor; limpeza é explícita. O servidor valida campos, calcula a situação com os valores atuais e registra a versão anterior/posterior na mesma transação. Uma repetição após commit devolve o resultado confirmado, sem gravar outra operação. Conflitos exigem comparação de campos.

A interface mantém uma fila de gravação e preserva texto digitado durante a requisição. “Salvo no banco” depende de confirmação; rascunho local/privado e falha de preservação têm mensagens distintas. Sessão expirada, permissão, validação, conflito e falha transitória têm respostas próprias. Telas antigas precisam ser recarregadas antes de gravar.

Nascimento e demais campos DATE usam ISO no transporte, sem conversão por GMT ou fuso local, e formato brasileiro na apresentação. O cadastro/edição de candidatos e a ficha foram verificados no navegador. Nenhuma data histórica recebeu acréscimo de um dia em massa.

## Correções pontuais e recuperação

- **Maria, ficha 19865:** admissão alterada de Sim para Não; situação recalculada para Em Verificação. A comparação integral antes/depois permitiu somente admissão, situação, horário e versão como diferenças. Avaliações, anotações e documentos foram preservados. Snapshot e operação auditada estão na área privada de manutenção.
- **Adivanio, ficha 27127:** as anotações não foram localizadas. Foram consultados o registro atual, histórico SQL, logs de salvamento, catálogo dos arquivos locais e seis cópias anteriores do sistema. A busca do catálogo considerou CPF com/sem máscara e nome. Os 17 backups SQL registrados entre 26/10 e 12/11 não existem nos caminhos cadastrados; não foi possível restaurar essas fontes. O armazenamento do navegador originalmente usado no atendimento não estava disponível. Nenhum conteúdo foi inventado ou sobrescrito.

Os 220.924 arquivos de recuperação foram catalogados; conteúdos diferentes permanecem separados e repetições têm contagem e horários. Os originais ficam fora de `static`, com manifesto SHA-256 e conferência integral dos arquivos. Um original que não pôde ser interpretado como JSON também foi preservado. A tela administrativa permite localizar, comparar e recuperar campos específicos. Não há restauração automática após queda de conexão nem exclusão histórica; versões com mais de 30 dias são classificadas como arquivadas.

## Desempenho e execução

O perfil de execução identificou o recarregador do Werkzeug varrendo arquivos como principal consumidor de CPU. Debug e recarregamento foram desativados. Abrir o banco de candidatos deixou de executar sincronização e atualização geral de situações. Foram adicionados índices de CPF, histórico, logs, ordenação e datas auxiliares de tickets; contagens repetidas foram reduzidas. Conexões têm limites de conexão/consulta e fechamento no fim das requisições.

Scripts críticos da ficha são servidos localmente. O carregamento de arquivos estáticos usa cache e resposta completa na atualização, evitando o caminho de arquivos condicionais que apresentou falhas nos testes com navegador. A comunicação Socket.IO permaneceu no backend existente.

| Medição | Resultado |
| --- | --- |
| CPU do processo anterior, amostra de repouso | 96,4% de um núcleo |
| CPU de produção após publicação, amostra de repouso | 0,0% de um núcleo |
| Carga na cópia SQL, 20 sessões / 180 requisições | 0 erros; 10,22 segundos |
| Latência da carga, mediana / percentil 95 | 982,72 ms / 2.264,62 ms |
| CPU durante a carga | 21,86% de um núcleo |
| Memória antes / após repouso da carga | 175,49 MB / 170,29 MB |
| Handles antes / após repouso da carga | 1.194 / 1.171 |
| Threads antes / após repouso da carga | 11 / 11 |
| Sessões SQL da aplicação antes / após repouso | 2 / 2 |

A tarefa tem gatilho de boot, instância única e duração ilimitada. O supervisor reiniciou o processo de validação após queda simulada, respeitando um minuto de espera; prevê até três tentativas. Logs têm rotação e identificador correlacionado à operação, sem impressão de formulários completos. O login SQL da aplicação tem leitura/escrita no banco principal e somente leitura no secundário, sem sysadmin. Ambientes temporários de aplicação foram encerrados após a validação.

## Validação e limites

Passaram 17 testes de persistência/recuperação e verificações reais das rotas. Os cenários cobriram CPF mascarado, ambiguidade, criação simultânea, concorrência, observações longas, limpeza explícita, campo ausente, rollback, repetição de operação e validação de datas/números. No Edge foram verificados edição durante requisição, conflito entre abas, recuperação explícita, resposta perdida após commit sem duplicação, nascimento em quatro fusos, Socket.IO e PDF. O modal de edição de candidatos também foi conferido sem erros JavaScript. Em produção passaram disponibilidade, autenticação, páginas principais, ficha da Maria, PDF e bloqueio dos caminhos públicos de backup.

As medições são amostras curtas, não um ensaio prolongado. A validação usou uma cópia isolada das tabelas/dados, além da verificação do backup SQL; não substitui um exercício completo de recuperação de desastre. O Windows não foi reiniciado durante o atendimento: o gatilho de boot foi conferido na tarefa, e o reinício após falha foi testado com o processo de validação. A recuperação das anotações do Adivanio depende de uma fonte adicional, como o navegador original ou uma cópia externa dos backups ausentes.

Instruções de operação, diagnóstico e reversão estão em `OPERACAO_WINDOWS.md`. Evidências detalhadas, medições, inventários e snapshots permanecem em `private_runtime`, sob os controles de acesso do servidor.

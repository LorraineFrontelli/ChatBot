# Decisão técnica — o juiz e a escrita 

## 1. A decisão tomada, e por quê

**Problema.** O `commit()` das tools de escrita acontecia antes do juiz falar. Ele está no context manager `get_cursor()` (`app/infra/database/postgres_client.py`), usado por `add_transaction`, `update_transaction` e `add_event`. Quando o juiz recusava, o usuário lia "Não tenho evidência para afirmar isso." e a linha continuava em `transactions` ou `events`.

**Decisão: transacionar (uma unidade de trabalho por turno).** A fronteira que autoriza uma escrita a permanecer passou a ser o veredito do juiz, não o fim da tool.

- No começo do turno, `executar_fluxo` põe um `turno_id` no `configurable` do LangGraph.
- As três tools pedem o cursor por `cursor_do_turno(config)` (`app/infra/database/unidade_de_trabalho.py`). Todas as escritas do turno compartilham **uma** conexão, **sem commit**. Cada chamada de tool roda dentro de um `SAVEPOINT`: se uma tool falha, só ela volta atrás e as escritas anteriores do mesmo turno continuam pendentes.
- O `juiz_node` finaliza a transação: decisão `aprovada` faz `COMMIT`; qualquer outra faz `ROLLBACK`.
- O `finally` de `executar_fluxo` chama `finalizar_turno(turno_id, aprovado=False)`. Se um nó levantar exceção antes do juiz, nada permanece. A chamada é idempotente.

**Por que cabe neste grafo.** Todo caminho que escreve passa por `orquestrador → juiz → guardrail_saida`. Só o `juiz_node` fica depois de todas as tools e antes do usuário, então é o único lugar com informação suficiente. A chave é o `turno_id` no `configurable`, e não um `contextvar`, porque o LangGraph copia o contexto sem os nossos valores (já documentado em `observability.py`). Não foi preciso criar agente novo nem mudar rota ou API.

**Garantia por tool.** `add_transaction`, `update_transaction` e `add_event` usam o mesmo `cursor_do_turno`. Recusado: nenhuma das três deixa linha ou alteração. Aprovado: uma confirmação única no `COMMIT` do juiz.

**Fluxo antes:**
`modelo → tool grava + COMMIT → orquestrador redige → juiz (pode trocar a frase) → chat`
O banco já estava gravado quando o juiz falava.

**Fluxo depois:**
`modelo → tool grava (transação aberta) → orquestrador redige → juiz → aprovada: COMMIT / recusada: ROLLBACK → chat`

## 2. As decisões que o grupo não tomou, e por quê

| Caminho | Como funcionaria aqui | Vantagem real | Custo real | Por que ficou de fora |
|---|---|---|---|---|
| **Interceptar** | Um juiz prévio julga a ação (nome da tool e argumentos) antes de `add_*` ou `update_*` serem chamadas. | Nada é escrito, então não há o que desfazer. | Mais uma chamada de modelo por escrita. O juiz atual avalia a **frase** contra a evidência. Antes da tool não há frase nem retorno, e a evidência de que ele precisa só existe depois que a tool roda. | Mudaria o que o juiz julga e duplicaria a lógica. A invariante é sobre a frase que o usuário vê, que só existe depois da escrita. |
| **Adiar** | A tool grava uma linha "pendente" (nova coluna `status`) e um passo pós-juiz a confirma ou apaga. | Não segura conexão aberta durante o juiz. | Exige mudar o schema (`ScriptBancoDeDados.sql`) e filtrar `pendente` em todas as consultas (`query_*`, saldos). Sem isso, valores pendentes entram no saldo. | Quebra as leituras, que devem continuar iguais, e um processo que cai deixa lixo "pendente" para limpar. |
| **Compensar** | A tool grava e dá commit. Na recusa, uma ação inversa (`DELETE`, ou `UPDATE` com o valor antigo) desfaz. | Simples de entender. | Há uma janela com dado errado visível a outros leitores. O `UPDATE` exige guardar o valor anterior, e o desfazer pode falhar e deixar o erro permanente. | Não dá a invariante de forma segura. |

## 3. O efeito nas métricas do SRE (monitor da Etapa 6)

**Decisão tomada (transacionar):**
- **Latência / p95 (SLO 8 s):** sobe um pouco, porque a conexão fica aberta durante orquestrador e juiz. O custo extra é o `COMMIT`/`ROLLBACK`, de milissegundos. O risco maior é o juiz demorar (timeout de 30 s no JEV), o que já era verdade e agora também segura uma conexão e os locks das linhas tocadas.
- **Taxa de erro (SLO 5%):** não sobe numa recusa. A recusa termina em frase segura sem exceção, então o status fica `ok`. Só uma falha real (por exemplo, o `COMMIT` falhar) levanta exceção e conta como `erro`. Bloqueio do guardrail de entrada continua `bloqueado`, fora da taxa.
- **Tokens e custo:** não mudam. Não há chamada de modelo a mais.
- **Capacidade:** cada turno com escrita ocupa uma conexão do pool (`maxconn=10`) até o veredito. Muitos turnos simultâneos com juiz lento podem esgotar o pool.

**Alternativa descartada — interceptar:**
- Uma chamada de modelo a mais por escrita: tokens e custo sobem, a latência soma uma ida e volta a um LLM, e o p95 corre risco de passar de 8 s.
- Sem conexão aberta esperando o veredito.
- Uma recusa pode sair como frase segura sem exceção (status `ok`).

**Alternativa descartada — compensar:**
- Um segundo efeito (a ação inversa) por recusa, com mais uma ida ao banco ou à API.
- Se o desfazer falhar, levanta exceção e conta como `erro`.
- Tokens e custo ficam iguais.

## 4. As outras decisões

- **`salvar_mensagem` não mudou.** Roda em `routes/chat.py` depois do juiz e grava no Mongo a frase que o usuário viu. Em recusa grava a frase de recusa, que combina com o banco. É um registro de conversa, não um efeito de negócio.
- **Juiz sem resposta** (sem `TYPESAFE_API_KEY`, erro HTTP, timeout, exceção): o juiz já tratava como não aprovado. Agora isso significa **ROLLBACK**, e o usuário vê "Não consegui confirmar essa operação, então nada foi registrado. Pode reformular o pedido?". Falha fechada: na dúvida, nada fica.
- **Frase de recusa.** Quando houve escrita descartada, o usuário recebe a frase acima, em vez de "Não tenho evidência…", para entender que nada foi gravado. Sem escrita no turno, a frase segura é a de antes.
- **Se o processo cair entre dois passos:** a transação do turno fica aberta na conexão. Quando a conexão cai, o Postgres faz o rollback sozinho, então nada fica pela metade.
- **Repetição do mesmo pedido.** Se o pedido foi recusado, nada ficou, então repetir é seguro. Se foi aprovado, repetir cria outra linha, como já acontecia: não há chave de idempotência. Não foi pedido, e deduplicar exigiria decidir o que é "o mesmo pedido".
- **Leituras no mesmo turno.** `query_transactions`, `total_balance`, `daily_balance` e `query_events` usam conexão própria e não enxergam escritas ainda não commitadas do mesmo turno. Mantivemos assim para não mexer nas leituras. O `update_transaction` enxerga as escritas do turno, porque usa a conexão do turno.
- **Servidor MCP e scripts** (`app/mcp_server.py`) não passam `turno_id`: caem no `get_cursor()` com commit imediato, como antes.

### Evidência (marcador único)

**Verificado até aqui:**
- Teste da lógica de `unidade_de_trabalho.py` com pool simulado: `SAVEPOINT`/`RELEASE` numa chamada normal, `ROLLBACK TO SAVEPOINT` numa chamada que falha, `ROLLBACK` na recusa, `COMMIT` na aprovação, devolução da conexão ao pool e `finalizar_turno` idempotente.
- O import de `app.workflow.graph` roda sem erro.

**Ainda não executado (precisa de Postgres e JEV reais):** a prova ponta a ponta nas três tools. Para cada uma, usar um marcador único na frase (por exemplo `MARCADOR-8-<ID>`) e anotar:

| Tool | Caso | Antes | Depois esperado |
|---|---|---|---|
| `add_transaction` | recusado | contagem de linhas com o marcador | igual ao antes |
| `add_transaction` | aprovado | contagem | +1, uma vez |
| `update_transaction` | recusado | valor atual da linha | valor inalterado |
| `update_transaction` | aprovado | valor atual | valor novo, uma vez |
| `add_event` | recusado | contagem em `events` com o marcador | igual ao antes |
| `add_event` | aprovado | contagem | +1, uma vez |

Cada linha deve trazer o rótulo `[juiz]` impresso no log. **Preencher esta tabela com os resultados reais antes de entregar.**

## 5. Arquivos criados e modificados

**Criados**
- `app/infra/database/unidade_de_trabalho.py` — conexão por turno, savepoints e `finalizar_turno` (commit/rollback).
- `decisao_tecnica.md` — este documento.

**Modificados**
- `app/agentes/financeiro/tools/add_transaction.py` — usa `cursor_do_turno(config)` em vez de `get_cursor()`.
- `app/agentes/financeiro/tools/update_transaction.py` — idem.
- `app/agentes/agenda/tools/add_event.py` — idem.
- `app/workflow/nodes/juiz_node.py` — recebe `config`, finaliza a transação do turno conforme o veredito e usa a nova frase quando a escrita é descartada.
- `app/workflow/graph.py` — põe `turno_id` no `configurable` e chama `finalizar_turno(..., aprovado=False)` no `finally`.

Rotas, API, `chat.py`, guardrails, FAQ e as tools de leitura permaneceram iguais.
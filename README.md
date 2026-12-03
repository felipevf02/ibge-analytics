# ibge-analytics

Ingestão de dados públicos brasileiros sobre **empresas, indústria e agro**, armazenamento em PostgreSQL local e acompanhamento de indicadores em dashboard interativo (Streamlit).

## Fontes de dados (planejadas)

| Área | Fonte |
|---|---|
| Economia geral e agro | IBGE (SIDRA e API de Dados): PIB, PIM-PF, IPCA, PAM, PPM, LSPA, Censo Agro |
| Macro | Banco Central: SGS e Olinda (Selic, câmbio, Focus) |
| Indústria e comércio exterior | MDIC ComexStat |
| Empresas | Receita Federal (CNPJ, dados abertos) e CVM (demonstrações financeiras) |
| Agro | CONAB (safras) e FAOSTAT |
| Séries históricas | Ipeadata |

## Requisitos

- Python 3.12+ (o projeto foi configurado com 3.14)
- PostgreSQL local (projeto separado) acessível via `DATABASE_URL`

## Início rápido (WSL2 + Ubuntu)

O projeto roda no WSL2. No Windows, uma política de Controle de Aplicativo pode bloquear DLLs do
pandas dentro de uma `.venv` nativa.

```bash
cd /mnt/c/Users/<usuario>/Projetos/ibge-analytics
make setup                    # cria a venv em ~/.venvs/ibge-analytics e instala tudo
cp .env.example .env          # ajuste DATABASE_URL
make check
```

A venv fica fora do projeto (`~/.venvs/`) porque o disco do Windows (`/mnt/c`) é lento para
muitos arquivos pequenos. Use outro caminho com `make VENV=/caminho <alvo>`.

Se o PostgreSQL rodar no Docker Desktop com a porta publicada, `localhost` funciona também
dentro do WSL.

## Comandos

| Comando | O que faz |
|---|---|
| `make lint` | ruff (lint e formatação) |
| `make typecheck` | mypy em modo strict |
| `make test` | pytest (sem testes de integração) |
| `make check` | lint + typecheck + test |
| `make dashboard` | abre o dashboard Streamlit |
| `make ingest-pam` | baixa a PAM (IBGE, tabela 5457) de 1994 a 2025 por UF e grava no PostgreSQL |

| `make ingest-pimpf` | baixa a PIM-PF (IBGE, tabelas 8888 e 8887) de 2002 até o ano corrente e grava no PostgreSQL |

Para testar sem banco e por um período menor:
`python -m ibge_analytics.ingestion.pam --start 2023 --end 2023 --no-load`.
A PAM começa em 1994, porque antes disso o valor da produção está em outras moedas.

### Atualização automática

Duas tarefas recarregam uma janela móvel, o que traz os dados novos e absorve revisões sem baixar
todo o histórico:

| Tarefa | Alvo do make | O que atualiza | Quando |
|---|---|---|---|
| `ibge-analytics-ingestao-mensal` | `make ingest-monthly` | PAM (3 últimos anos), PIM-PF e BCB SGS (2 últimos) | dia 15, 09:00 |
| `ibge-analytics-ingestao-semanal` | `make ingest-weekly` | Boletim Focus (2 últimos anos) | segunda-feira, 10:00 |

O Focus é divulgado às segundas-feiras, e a janela de 2 anos garante que as pesquisas de dezembro
não se percam quando a execução de janeiro cai em outro ano. Para registrar as tarefas no Agendador
de Tarefas do Windows (PowerShell, na raiz do projeto):

```powershell
.\scripts\agendar-ingestao.ps1     # -DiaDoMes, -HoraMensal, -DiaDaSemana e -HoraSemanal mudam a agenda
```

Cada tarefa executa `scripts/ingestao.sh <alvo>` dentro do WSL e escreve em `logs/<alvo>.log`. Se o
PC estiver desligado no horário, o Windows roda a tarefa assim que ligar. O Docker Desktop precisa
estar no ar (o banco sobe com ele). Para testar na hora: `Start-ScheduledTask -TaskName
ibge-analytics-ingestao-semanal`. Para remover: `Unregister-ScheduledTask -TaskName
<nome> -Confirm:$false`.

Para recarregar o histórico completo, use `make ingest-pam ingest-pimpf ingest-bcb ingest-focus`.

### Tabelas no banco (schema `ibge_analytics`)

| Tabela | Conteúdo | Grão |
|---|---|---|
| `pam_lavouras` | área, produção, rendimento e valor das lavouras | UF/Região/Brasil × produto × ano |
| `pimpf_producao_industrial` | índice (base 2022=100) e variações da produção física industrial | território × atividade/categoria × mês |
| `bcb_sgs` | séries do Banco Central (formato longo: série, data, valor) | série × data (diária ou mensal) |
| `bcb_focus` | expectativas de mercado do Boletim Focus (mediana, média, mín., máx.) | recorte × indicador × data da pesquisa × período projetado |

**Banco Central (SGS).** O catálogo fica em `transform/bcb.py` e é fácil de estender (código da
série, nome, periodicidade e unidade): Meta Selic (432), Selic over (11), Selic acumulada no mês
(4390), IPCA mensal (433), IGP-M mensal (189), dólar venda (1) e IBC-Br com e sem ajuste sazonal
(24364 e 24363). Os dados começam em 1995, o primeiro ano completo em Real. O SGS limita séries
diárias a 10 anos por consulta, então a ingestão divide o período em blocos. A Meta Selic inclui as
datas até a próxima reunião do Copom, por isso pode ter datas posteriores a hoje. Consulta de
exemplo: `SELECT data, valor FROM bcb_sgs WHERE serie_codigo = 432 ORDER BY data DESC LIMIT 5;`.

**Boletim Focus (Olinda, serviço Expectativas).** Quatro recortes na mesma tabela `bcb_focus`:
`anual` (PIB total, agropecuária, indústria e serviços; IPCA e componentes; Selic; câmbio; balança
comercial; contas públicas e outros, até 10 anos à frente), `mensal` (IPCA e componentes, IGP-M,
câmbio, desocupação), `trimestral` (PIB total, IPCA e câmbio) e `selic` (por reunião do Copom, ex.:
`R7/2028`). A pesquisa é diária e o histórico começa em 1999 (anual), 2000 (mensal), 2001
(trimestral) e 2004 (Selic). `data` é o dia da pesquisa e `data_referencia` o período projetado
(`2026`, `11/2028`, `4/2026` ou `R7/2028`); `indicador_detalhe` é vazio quando não se aplica. A
`base_calculo` é a janela de respostas usada nas estatísticas: a ingestão carrega por padrão a
base 0, que tem mais respondentes (janela mais longa); `--base-calculo 1` carrega a outra. Cada
carga baixa um ano por vez (o Olinda trunca respostas acima de 100 mil linhas, e o cliente
recusa resposta nesse limite). Consulta de exemplo, a mediana do IPCA de 2026 ao longo do tempo:
`SELECT data, mediana FROM bcb_focus WHERE recorte='anual' AND indicador='IPCA' AND
data_referencia='2026' AND base_calculo=0 ORDER BY data;`.

Na PIM-PF o recorte `atividades` (Brasil, Nordeste e 17 UFs) vem da tabela 8888 e o recorte
`categorias` (grandes categorias econômicas, só Brasil) da 8887. O marcador `-` do SIDRA vira
nulo (território ou atividade não coberto), e não zero. Cada carga substitui o intervalo de meses
baixado, o que absorve as revisões que o IBGE faz nos meses recentes.

## Estrutura

```
src/ibge_analytics/
  config.py       configuração via .env (pydantic-settings)
  clients/        um cliente por API (base com retry/backoff)
  storage/        conexão com o PostgreSQL (SQLAlchemy)
  dashboard/      app Streamlit
tests/            pytest; APIs mockadas com respx
data/             raw/ e processed/ (ignorados no git)
reports/          saídas geradas (ignoradas no git)
```

Camadas futuras: `ingestion/` (extração para raw), `transform/` (limpeza), `indicators/` (cálculo dos KPIs).

## Roadmap

1. Fundação (esta etapa): ambiente, config, cliente HTTP, CI, testes.
2. Primeiro vertical: IBGE SIDRA até o banco, com testes.
3. Demais fontes: BCB, ComexStat, CVM, CNPJ.
4. Indicadores: dicionário de KPIs de agro, indústria e empresas.
5. Dashboard e atualização agendada.

## Segredos

O `.env` nunca é versionado. Use `.env.example` como modelo.

## Licença

[MIT](LICENSE)

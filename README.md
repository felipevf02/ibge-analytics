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

### Atualização mensal automática

`make ingest-monthly` recarrega uma janela móvel (PAM: 3 últimos anos; PIM-PF: 2 últimos), o que
traz os dados novos e absorve as revisões do IBGE sem baixar todo o histórico. Para rodar sozinho,
registre a tarefa no Agendador de Tarefas do Windows (PowerShell, na raiz do projeto):

```powershell
.\scripts\agendar-ingestao.ps1            # dia 15 às 09:00; use -Dia e -Hora para mudar
```

A tarefa executa `scripts/ingestao-mensal.sh` dentro do WSL e escreve em `logs/ingestao.log`. Se o
PC estiver desligado no horário, o Windows roda a tarefa assim que ligar. O Docker Desktop precisa
estar no ar (o banco sobe com ele). Para testar na hora: `Start-ScheduledTask -TaskName
ibge-analytics-ingestao-mensal`. Para remover: `Unregister-ScheduledTask -TaskName
ibge-analytics-ingestao-mensal -Confirm:$false`.

Para recarregar o histórico completo, use `make ingest-pam ingest-pimpf`.

### Tabelas no banco (schema `ibge_analytics`)

| Tabela | Conteúdo | Grão |
|---|---|---|
| `pam_lavouras` | área, produção, rendimento e valor das lavouras | UF/Região/Brasil × produto × ano |
| `pimpf_producao_industrial` | índice (base 2022=100) e variações da produção física industrial | território × atividade/categoria × mês |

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

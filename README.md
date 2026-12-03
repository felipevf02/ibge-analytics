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

Para testar sem banco e por um período menor:
`python -m ibge_analytics.ingestion.pam --start 2023 --end 2023 --no-load`.
Dados de 1994 em diante, porque antes disso o valor da produção está em outras moedas.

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

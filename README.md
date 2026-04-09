# Insider Monitor B3 (CVM + B3)

Dashboard para monitorar negociações de insiders (controlador, conselho, diretoria e companhia) usando **somente dados públicos**.

## Arquitetura da solução

```text
Coleta (CVM + B3) -> Tratamento/Normalização -> Métricas -> Score -> Dashboard Streamlit -> Export/Alertas
                                   |-> Cache local JSON + atualização incremental
```

### Módulos

- `collectors/`: coleta CVM (negociação de administradores) e metadados da B3.
- `processing/`: cálculo de fluxo líquido, janelas 30/90/180 dias e tendência.
- `scoring/`: score insider 0-100.
- `dashboard/`: interface Streamlit com tabela, filtros, gráficos e ranking.
- `scripts/update_daily.py`: job para atualização automática diária.

## Fonte de dados públicas usadas

1. CVM dados abertos (`DOC/NEGOC_ACOES`) para operações de insiders.
2. B3 (CSV de empresas listadas) para ticker/nome/setor.
3. Comunicados de recompra são inferidos por operações classificadas como `COMPANHIA/TESOURARIA`.

> Se um endpoint mudar ou falhar, o pipeline cai para fallback local (`data/raw/sample_insiders.csv`) e mantém o dashboard funcional.

## Score de confiança insider (0-100)

Fórmula implementada:

- 30% Compras do controlador
- 25% Compras da companhia (recompra)
- 15% Compras recorrentes
- 10% Ausência de vendas relevantes
- 20% Fluxo líquido insider

Todos os componentes são normalizados por máximo relativo do universo analisado.

## Funcionalidades implementadas

- [x] Coleta automática de dados de insiders (com retry/rate-limit básico)
- [x] Consolidação por ticker
- [x] Classificação por tipo insider
- [x] Fluxo líquido (compras - vendas)
- [x] Compras recorrentes
- [x] Detecção de mudança de tendência
- [x] Ranking por acumulação interna
- [x] Filtros por ticker, período, tipo insider, apenas compras, fluxo positivo
- [x] Painel resumo + alertas
- [x] Exportação CSV
- [x] Atualização diária via script agendável

## Executando localmente

```bash
python -m venv .venv
source .venv/bin/activate
pip install -r requirements.txt
export PYTHONPATH=src
python scripts/update_daily.py
streamlit run src/insider_b3/dashboard/app.py
```

## Atualização automática diária

Exemplo com cron (Linux):

```cron
0 7 * * * cd /workspace/estudo && /usr/bin/env PYTHONPATH=src /usr/bin/python scripts/update_daily.py >> logs/update.log 2>&1
```

## Exemplo com dados reais

- O pipeline tenta primeiro os dados reais do portal de dados abertos da CVM.
- Em caso de indisponibilidade, usa `data/raw/sample_insiders.csv` apenas como contingência para não parar o dashboard.

## Limitações técnicas e alternativa viável

- O caminho de arquivos da CVM pode mudar ao longo do tempo.
- Alguns campos podem variar de nome por ano/layout.
- Estratégia adotada: tratamento defensivo + fallback local + cache de estado incremental.

Alternativa pública equivalente (se scraping bloquear temporariamente):
- Fazer ingestão via download manual dos arquivos CSV/ZIP de dados abertos da CVM em `data/raw/` e processar com o mesmo pipeline.

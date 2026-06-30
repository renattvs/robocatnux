# 🤖 Robô de Validação de Catálogo NUX
## Guia de Instalação e Uso — VS Code / Windows

---

## 📁 Estrutura do Projeto

```
projeto_catalogo_nux/
│
├── planilhas_brutas/        ← COLOQUE AQUI AS 800 PLANILHAS (em subpastas)
│   ├── Squad_RH/
│   ├── Squad_Financeiro/
│   └── ...
│
├── saida/                   ← GERADO AUTOMATICAMENTE
│   ├── catalogo_consolidado_limpo.csv
│   ├── catalogo_erros_revisao.csv
│   ├── base_master_tratada.parquet
│   ├── log_execucao.csv
│   ├── dados_limpos_parte_1.csv
│   ├── dados_limpos_parte_2.csv
│   └── checkpoint.json
│
├── config.py                ← PAINEL DE CONTROLE (altere caminhos aqui)
├── checkpoint.py            ← Controle de retomada
├── excel_reader.py          ← Leitura das planilhas
├── transformer.py           ← Regras de limpeza e validação
├── database.py              ← Banco DuckDB
├── api.py                   ← Endpoint de monitoramento
├── exporter.py              ← Geração dos CSVs e Parquet
├── logger_execucao.py       ← Log de execução
└── main.py                  ← ARQUIVO PRINCIPAL (execute este)
```

---

## ⚙️ 1. INSTALAÇÃO (faça apenas uma vez)

Abra o terminal do VS Code e execute:

```bash
pip install pandas openpyxl duckdb fastapi uvicorn python-multipart pyarrow
```

---

## 🔧 2. CONFIGURAÇÃO ANTES DE RODAR

Abra o arquivo `config.py` e altere:

```python
# Linha 17 — OBRIGATÓRIO: caminho onde estão as planilhas
PASTA_RAIZ = r"C:\SeuCaminho\planilhas_brutas"

# Linha 20 — OBRIGATÓRIO: onde salvar os resultados
PASTA_SAIDA = r"C:\SeuCaminho\saida"
```

---

## ▶️ 3. COMO EXECUTAR

### Terminal 1 — Script principal:
```bash
python main.py
```

### Terminal 2 — API de monitoramento (opcional, em paralelo):
```bash
uvicorn api:app --host 0.0.0.0 --port 8000 --reload
```

---

## ⏸️ 4. PAUSAR, RETOMAR E REINICIAR

| Ação | Como fazer |
|------|-----------|
| **Pausar** | `POST http://localhost:8000/pausar` no Postman |
| **Retomar** | Execute `python main.py` novamente |
| **Ver progresso** | `GET http://localhost:8000/status` |
| **Ver ponto de parada** | `GET http://localhost:8000/checkpoint` |
| **Reiniciar do zero** | Em `config.py`: `FORCAR_REPROCESSAMENTO_TOTAL = True` |

---

## 📊 5. ARQUIVOS DE SAÍDA

| Arquivo | Descrição |
|---------|-----------|
| `catalogo_consolidado_limpo.csv` | Todos os dados limpos e validados |
| `catalogo_erros_revisao.csv` | Apenas linhas com FALHA para revisão humana |
| `base_master_tratada.parquet` | Base para releitura rápida no Python |
| `log_execucao.csv` | Status de cada planilha processada |
| `dados_limpos_parte_N.csv` | Dados divididos em lotes de 10.000 linhas |

---

## 🔁 6. RECARREGAR A BASE SEM RELER AS 800 PLANILHAS

```python
import pandas as pd
df = pd.read_parquet(r"C:\SeuCaminho\saida\base_master_tratada.parquet")
print(df.head(100))
print(f"Total de registros: {len(df):,}")
```

---

## ❓ PROBLEMAS COMUNS

**Erro: "Pasta raiz não existe"**
→ Verifique o caminho em `config.py → PASTA_RAIZ`

**Erro: "ModuleNotFoundError"**
→ Rode `pip install pandas openpyxl duckdb fastapi uvicorn pyarrow`

**Script não encontra a aba**
→ Verifique se a aba se chama exatamente `Catálogo Use Aqui` (com acento)

**Quer pular planilhas já processadas**
→ O checkpoint cuida disso automaticamente. Se quiser forçar uma planilha específica,
   defina `ARQUIVO_INICIAL_MANUAL = "nome_do_arquivo.xlsx"` em `config.py`

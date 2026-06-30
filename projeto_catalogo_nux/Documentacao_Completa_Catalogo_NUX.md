# 📋 Documentação Completa — Robô de Validação e Tratamento de Catálogo NUX

> **Versão:** 1.0 | **Idioma:** PT-BR | **Última atualização:** Junho/2026

---

## ÍNDICE

1. [Visão Geral do Projeto](#1-visão-geral-do-projeto)
2. [Fluxo Macro da Solução](#2-fluxo-macro-da-solução)
3. [Regras de Leitura das Planilhas](#3-regras-de-leitura-das-planilhas)
4. [Estrutura do Catálogo (Níveis)](#4-estrutura-do-catálogo-níveis)
5. [Regras de Padronização e Transformação de Dados](#5-regras-de-padronização-e-transformação-de-dados)
6. [Regras de Validação de Colunas e Linhas](#6-regras-de-validação-de-colunas-e-linhas)
7. [Geração de Identificadores (IDs)](#7-geração-de-identificadores-ids)
8. [Checkpoint e Retomada de Processamento](#8-checkpoint-e-retomada-de-processamento)
9. [API Endpoint (FastAPI)](#9-api-endpoint-fastapi)
10. [Log de Execução e Rastreabilidade](#10-log-de-execução-e-rastreabilidade)
11. [Classificação de Status por Linha](#11-classificação-de-status-por-linha)
12. [Saída e Extração de Dados](#12-saída-e-extração-de-dados)
13. [Estrutura Modular do Código](#13-estrutura-modular-do-código)
14. [Funções Mínimas Exigidas](#14-funções-mínimas-exigidas)
15. [Comentários Obrigatórios no Código (PT-BR)](#15-comentários-obrigatórios-no-código-pt-br)
16. [Instalação e Execução](#16-instalação-e-execução)

---

## 1. Visão Geral do Projeto

### Objetivo
Processar mais de **800 planilhas Excel** enviadas por diversas squads (Protheus, Datasul, Financeiro, Marketing, etc.), aplicando regras de padronização, limpeza e validação nos dados, consolidando tudo em uma base única e exportando o resultado final para uso no Zendesk e sistemas ERP.

### Premissas Arquiteturais
- Processamento **incremental**: um arquivo por vez, linha por linha. A máquina nunca carrega tudo na memória.
- Execução **local no VS Code** (Windows), sem dependência de cloud obrigatória.
- Consumo de RAM estimado: **menos de 300 MB** durante toda a execução.
- Banco de dados: **DuckDB local** (arquivo único, sem servidor).
- O usuário pode pausar, retomar e reiniciar o processamento sem perder progresso.

---

## 2. Fluxo Macro da Solução

```
[Pasta Raiz com 800+ Planilhas em Subpastas]
           │
           ▼
[Script Python — Loop Recursivo por Subpastas]
           │
           ├─► 1. Abre aba "Catálogo Use Aqui"
           ├─► 2. Lê de R3 até última linha preenchida da coluna R
           ├─► 3. Aplica regras de limpeza e padronização
           ├─► 4. Valida colunas obrigatórias
           ├─► 5. Gera ID_Registro sequencial
           ├─► 6. Grava Log de Status (Correto / Ajustar / Falha)
           └─► 7. Salva Checkpoint a cada X linhas / troca de planilha
           │
           ▼
[Base Consolidada no DuckDB] ◄──► [Visualização no VS Code / DuckDB CLI]
           │
           ├─► Base Master em Parquet (releitura rápida sem reler planilhas)
           ├─► CSV Consolidado (separador ; | utf-8-sig)
           ├─► CSVs em Lotes de 10.000 linhas
           └─► catalogo_erros_revisao.csv (somente linhas com falha)
```

---

## 3. Regras de Leitura das Planilhas

### 3.1 Formatos aceitos
- `.xlsx` e `.xlsm` (busca recursiva em todas as subpastas da pasta raiz)

### 3.2 Aba correta
| Aba | Ação |
|-----|------|
| `Catálogo Use Aqui` | ✅ **PROCESSAR** — única aba válida |
| `Orientações` | ❌ **IGNORAR** completamente |
| `Catálogo Exemplo` | ❌ **IGNORAR** completamente |
| Qualquer outra aba | ❌ **IGNORAR** completamente |

> Se a aba `Catálogo Use Aqui` não for encontrada no arquivo, o registro do arquivo recebe status **"Falha"** com detalhe: `"Aba 'Catálogo Use Aqui' não encontrada"`.

### 3.3 Escopo de leitura
- **Início:** Linha **3** (linhas 1 e 2 são cabeçalhos — nunca processar)
- **Colunas:** Somente de **R até AT**
- **Fim:** Definido pela **última linha preenchida da coluna R** (coluna R é a referência oficial de encerramento)

> Mesmo que outras colunas tenham conteúdo abaixo, o processamento para quando a coluna R estiver vazia.

### 3.4 Comportamento para arquivos problemáticos
- Arquivo vazio → registrar no log como `"Vazio"` e pular para o próximo
- Arquivo corrompido → registrar como `"Corrompido"` e continuar o lote
- Arquivo com menos colunas que o esperado → registrar como `"Erro de formato"` e continuar

---

## 4. Estrutura do Catálogo (Níveis)

O catálogo representa a **estrutura de atendimento humano a clientes externos**, organizado em níveis hierárquicos dentro de cada linha da planilha.

| Nível | Coluna | Descrição | Exemplo |
|-------|--------|-----------|---------|
| **Nível 1** | **U** ⚠️ Obrigatório | Categoria principal do atendimento | `Suporte Técnico` |
| **Nível 2_PT** | **V** ⚠️ Obrigatório | Assunto que o cliente quer tratar | `TOTVS RH` |
| **Nível 3_PT** | **W** ⚠️ Obrigatório | Produto que o cliente possui | `TOTVS RH - Linha Protheus` |
| **Nível 4_PT** | **X** | Módulo específico | `Automação Fiscal` |
| **Nível 5_PT** | **Y** | Agrupador da rotina | `Configuração e Atualização` |
| **Nível 6_PT** | **Z** | Rotina específica | `S-1005 - Tabela de Estabelecimentos (TAFA253)` |

> Os campos também podem ser preenchidos em **Espanhol** e **Inglês** para mercado internacional (colunas seguintes ao PT).

### 4.1 Campos adicionais por linha
- **Visibilidade:** Indica se a rotina é visível para o usuário final ou apenas para analistas internos
- **Peso:** Prioridade da rotina, de 1 a 4 (1 = mais leve, 4 = mais urgente)
- **Grupo de Atendimento:** Nome do grupo responsável pelo atendimento

---

## 5. Regras de Padronização e Transformação de Dados

### 5.1 Limpeza de Espaçamento (TRIM)

| Regra | Correto | Incorreto |
|-------|---------|-----------|
| Sem espaço à esquerda | `"Recursos Humanos"` | `" Recursos Humanos"` |
| Sem espaço à direita | `"Recursos Humanos"` | `"Recursos Humanos "` |
| Sem duplo espaço interno | `"Recursos Humanos"` | `"Recursos  Humanos"` |
| Sem quebra de linha (Alt+Enter) | Texto em uma linha | Texto com `\n` dentro da célula |

**Implementação Python:**
```python
val = re.sub(r'\s+', ' ', val.strip())
val = val.replace('\n', ' ').replace('\r', ' ')
```

### 5.2 Capitalização (Title Case)

| Regra | Correto | Incorreto |
|-------|---------|-----------|
| Palavra única | `Financeiro` | `financeiro`, `FINANCEIRO`, `FiNaNcEiRo` |
| Múltiplas palavras | `Protheus Compras` | `protheus compras`, `PROTHEUS COMPRAS` |
| Conectores (opcional) | `Central de Atendimento` | — |
| Inicial maiúscula na primeira palavra | `Suporte Técnico` | `suporte Técnico` |

> Conectores como `de`, `da`, `do`, `e`, `ou` podem se manter em minúsculo — definir por configuração no `config.py`.

### 5.3 Siglas — Regra de Caixa Alta

| Regra | Correto | Incorreto |
|-------|---------|-----------|
| Até 3 letras → sempre maiúsculo | `SAP`, `CPF`, `PIS`, `TI`, `RH` | `Sap`, `Cpf` |
| 4+ letras pronunciadas letra a letra | `INSS`, `COFINS`, `TOTVS`, `ONU` | `Inss`, `Cofins` |
| Em contexto de frase | `Suporte TOTVS`, `Implantação CRM` | `Suporte Totvs`, `Implantação Crm` |

### 5.4 Regra de Ouro: "TOTVS"

> **TOTVS deve ser SEMPRE escrito em letras maiúsculas, sem exceção, independente de como o usuário digitou.**

```python
val = re.sub(r'(?i)\btotvs\b', 'TOTVS', val)
```

Exemplos de correção automática:
- `totvs` → `TOTVS`
- `Totvs` → `TOTVS`
- `ToTvS` → `TOTVS`
- `TOTVS FINANCEIRO` → ❌ Incorreto (toda em maiúscula)
- `TOTVS Financeiro` → ✅ Correto

### 5.5 Acentuação e Ortografia (PT-BR)

| Regra | Correto | Incorreto |
|-------|---------|-----------|
| Manter acentos sempre | `Implantação`, `Configuração` | `Implantacao`, `Configuracao` |
| Palavras com "ção" | `Coração`, `Observação`, `Ação` | `Coracao`, `Observaçao` |
| Plurais corretos | `Padrões`, `Configurações` | `Padrãos`, `Configuraçaos` |
| Til (~) e cedilha (ç) | `Atenção`, `Serviço` | `Atencao`, `Servico` |

> **Os acentos NUNCA devem ser removidos, mesmo em nomes compostos ou termos técnicos.**

### 5.6 Caracteres Proibidos e Substituições

| Caractere | Tratamento |
|-----------|-----------|
| `#`, `$`, `%`, `*` | Remover ou sinalizar como erro |
| Caracteres fantasmas/invisíveis (de PDFs) | Remover via regex: `re.sub(r'[^\x20-\x7E\xC0-\xFF]', '', val)` |
| Quebras de linha (Alt+Enter) | Remover, substituir por espaço |
| Hífen (`-`) | Manter para palavras compostas |
| `e` entre países | Substituir por `, ` (vírgula + espaço) |

### 5.7 Regras para Países

| Cenário | Tratamento | Exemplo |
|---------|-----------|---------|
| Catálogo somente para o Brasil | Escrever apenas `Brasil` | `Brasil` |
| Catálogo para 2 ou 3 países | Separar por vírgula + espaço, com acento PT-BR | `Argentina, México, Colômbia` |
| Catálogo global (qualquer país) | Deixar a célula **em branco** | _(vazio)_ |
| Nome de país sem acento | Corrigir automaticamente | `Colombia` → `Colômbia` |
| Nome de país em minúsculo | Corrigir | `brasil` → `Brasil` |
| Países separados por "e" | Substituir por vírgula | `Brasil e México` → `Brasil, México` |

### 5.8 Nomenclatura de Departamentos

| Regra | Correto | Incorreto |
|-------|---------|-----------|
| Usar nomes oficiais do organograma | `Recursos Humanos` | `RH` (exceto se homologado no Nível 1) |
| Nome oficial completo | `Tecnologia da Informação` | `TI` (exceto se homologado) |
| Sem abreviações informais | Nome completo do departamento | Apelidos internos |

### 5.9 Plurais e Concordância Nominal

- Se a categoria está no plural, todos os itens da lista seguem a mesma lógica
- `Serviços de Limpeza` e **não** `Serviço de Limpezas`
- Plurais de palavras em "ão": `Padrões`, `Configurações` — **não** `Padrãos`

### 5.10 Limite de Caracteres

> **Máximo de 71 caracteres por célula.**

- Se ultrapassar: o registro é enviado para o arquivo de erros com o aviso: `"Texto acima de 71 caracteres (total: N caracteres)"`
- A célula **não** é truncada automaticamente — o erro é sinalizado para revisão humana

---

## 6. Regras de Validação de Colunas e Linhas

### 6.1 Colunas Obrigatórias

As colunas abaixo **não podem estar vazias**. Se qualquer uma estiver vazia na linha processada, a linha recebe status **"Falha"**.

| Coluna | Obrigatoriedade |
|--------|----------------|
| **R** | ⚠️ Obrigatória (também é a referência de fim de leitura) |
| **U** | ⚠️ Obrigatória (Nível 1) |
| **V** | ⚠️ Obrigatória (Nível 2_PT) |
| **W** | ⚠️ Obrigatória (Nível 3_PT) |
| **AQ** | ⚠️ Obrigatória |
| **AR** | ⚠️ Obrigatória |
| **AS** | ⚠️ Obrigatória |

### 6.2 Dependência entre Colunas

| Condição | Regra |
|----------|-------|
| Coluna de País ≠ `"Brasil"` e ≠ vazio | Coluna **AC** passa a ser **obrigatória** |
| Coluna de País = `"Brasil"` | Coluna AC não é exigida |
| Coluna de País = vazio (catálogo global) | Coluna AC não é exigida |

### 6.3 Coluna de Visibilidade (Coluna Z)

Aceita **apenas** os valores:
- `Sim` — visível para o usuário final
- `Não` — visível somente para analistas internos

Qualquer outro valor gera erro: `"Coluna Z inválida. Deve ser 'Sim' ou 'Não'"`

### 6.4 Linhas completamente em branco

Linhas onde **todas as colunas** estão vazias devem ser **ignoradas** silenciosamente (não geram erro, não são contabilizadas).

---

## 7. Geração de Identificadores (IDs)

| Propriedade | Especificação |
|-------------|--------------|
| **Nome do campo** | `ID_Registro` |
| **Formato** | Numérico com zeros à esquerda: `00000001`, `00000002` |
| **Posição no arquivo de saída** | Primeira coluna |
| **Sequência** | Contínua e global entre **todos os arquivos** processados |
| **Persistência** | O ID continua de onde parou mesmo após pausa/retomada (salvo no checkpoint) |
| **Continuidade no split** | O ID persiste mesmo quando a base é dividida em arquivos de 10.000 linhas |

---

## 8. Checkpoint e Retomada de Processamento

### 8.1 Objetivo
Garantir que o script possa ser **pausado e retomado** sem reprocessar do zero. Se 25 planilhas foram concluídas e o script parou na 26ª na linha 120, a próxima execução começa exatamente na 26ª planilha, linha 121.

### 8.2 Formato do Checkpoint
Arquivo `.json` local (mais um registro complementar no DuckDB):

```json
{
  "execucao_id": "exec_20260627_143000",
  "arquivo_atual": "planilha_squad_rh.xlsx",
  "indice_arquivo_atual": 26,
  "total_arquivos": 800,
  "subpasta_atual": "Squad_RH",
  "aba_atual": "Catálogo Use Aqui",
  "linha_atual": 120,
  "ultima_linha_valida": 350,
  "ultimo_id_processado": 45231,
  "arquivos_concluidos": 25,
  "arquivos_pendentes": 775,
  "status_execucao": "pausado",
  "mensagem_status": "Pausado pelo usuário via endpoint /pausar",
  "data_hora_checkpoint": "2026-06-27T14:30:00"
}
```

### 8.3 Campos obrigatórios do Checkpoint

| Campo | Descrição |
|-------|-----------|
| `execucao_id` | Identificador único da execução |
| `arquivo_atual` | Nome do arquivo sendo processado |
| `indice_arquivo_atual` | Posição do arquivo na fila (ex: 26 de 800) |
| `total_arquivos` | Total de arquivos encontrados |
| `subpasta_atual` | Subpasta onde está o arquivo atual |
| `aba_atual` | Nome da aba sendo lida |
| `linha_atual` | Última linha processada |
| `ultima_linha_valida` | Última linha preenchida da coluna R |
| `ultimo_id_processado` | Último ID_Registro gerado |
| `arquivos_concluidos` | Quantidade de arquivos já finalizados |
| `arquivos_pendentes` | Quantidade ainda a processar |
| `status_execucao` | `em_andamento`, `pausado`, `concluido` ou `falha` |
| `mensagem_status` | Descrição do motivo do status atual |
| `data_hora_checkpoint` | Timestamp da última atualização |

### 8.4 Quando o Checkpoint é salvo

- Ao **iniciar** o processamento de cada arquivo
- Ao **trocar de aba**
- A cada **50 linhas** processadas (configurável em `config.py`)
- **Antes de encerrar** normalmente
- Ao **detectar erro** relevante
- Ao receber **comando de pausa** via endpoint

### 8.5 Funções do Checkpoint

```
carregar_checkpoint()          → Lê o arquivo .json e retorna o estado
salvar_checkpoint()            → Grava o estado atual no arquivo .json
atualizar_checkpoint_progresso() → Atualiza campos de progresso durante execução
marcar_checkpoint_como_pausado()  → Muda status para "pausado"
marcar_checkpoint_como_concluido() → Muda status para "concluido"
limpar_checkpoint()            → Apaga o arquivo para forçar novo início
```

### 8.6 Lógica de Reinício do Zero

```python
# ALTERE AQUI: defina True para ignorar o checkpoint e começar do zero
FORCAR_REPROCESSAMENTO_TOTAL = False
```

---

## 9. API Endpoint (FastAPI)

### 9.1 Objetivo
Permitir monitoramento e controle do processamento via requisições HTTP locais (consultável pelo Postman ou navegador).

### 9.2 Endpoints obrigatórios

| Método | Rota | Descrição |
|--------|------|-----------|
| `GET` | `/status` | Retorna status geral (% concluído, arquivo atual, velocidade) |
| `GET` | `/status/{id_execucao}` | Retorna detalhes de uma execução específica |
| `POST` | `/pausar` | Pausa o processamento de forma segura (salva checkpoint antes) |
| `POST` | `/retomar` | Retoma o processamento do último checkpoint salvo |
| `GET` | `/checkpoint` | Mostra exatamente em qual arquivo, aba, linha e ID o script está parado |

### 9.3 Execução local

```bash
# Terminal 1 — rodar o script principal
python main.py

# Terminal 2 — subir o endpoint de monitoramento
uvicorn api:app --host 0.0.0.0 --port 8000 --reload

# Acessar no navegador ou Postman:
# http://localhost:8000/status
# http://localhost:8000/checkpoint
```

---

## 10. Log de Execução e Rastreabilidade

### 10.1 Log por Arquivo (arquivo: `log_execucao.csv`)

Cada arquivo processado gera uma linha no log com:

| Campo | Descrição |
|-------|-----------|
| `nome_arquivo` | Nome do arquivo `.xlsx` |
| `subpasta_origem` | Subpasta onde estava o arquivo |
| `status_arquivo` | `Lido com sucesso`, `Erro de formato` ou `Corrompido` |
| `linhas_processadas` | Total de linhas lidas do arquivo |
| `celulas_ajustadas` | Quantas células sofreram correção automática |
| `linhas_com_falha` | Linhas que foram para o arquivo de erros |
| `data_processamento` | Data da execução |
| `hora_processamento` | Hora da execução |

### 10.2 Metadados injetados em cada linha da base final

| Coluna | Descrição |
|--------|-----------|
| `ID_Registro` | Identificador único sequencial |
| `Origem_Arquivo` | Nome da planilha de origem |
| `Subpasta_Origem` | Subpasta do arquivo |
| `Nome_Aba` | Nome da aba lida |
| `Linha_Origem` | Número da linha na planilha original |
| `Status_Processamento` | `Correto`, `Ajustar` ou `Falha` |
| `Detalhe_Erro` | Descrição do problema detectado (se houver) |
| `Data_Processamento` | Data da carga |
| `Hora_Processamento` | Hora da carga |

---

## 11. Classificação de Status por Linha

| Status | Quando aplica | Exemplo de situação |
|--------|--------------|---------------------|
| **Correto** | Linha sem inconsistências | Dados já estavam perfeitos |
| **Ajustar** | Ajustes automáticos foram aplicados | Espaço duplo removido, TOTVS corrigido |
| **Falha** | Erro crítico — exige revisão humana | Campo obrigatório vazio, texto >71 chars |

### Detalhes de erro possíveis (coluna `Detalhe_Erro`)

- `Campo obrigatório vazio` (indicar qual coluna)
- `Texto acima de 71 caracteres (total: N caracteres)` (indicar qual coluna)
- `Coluna Z inválida — deve ser 'Sim' ou 'Não'`
- `País exterior exige Coluna AC preenchida`
- `Aba 'Catálogo Use Aqui' não encontrada`
- `Arquivo corrompido`
- `Arquivo vazio`
- `País com separação inválida (uso de 'e')`
- `Sigla fora do padrão`
- `Caractere especial inválido detectado`
- `Erro de leitura: {descrição do erro Python}`

---

## 12. Saída e Extração de Dados

### 12.1 Arquivos gerados

| Arquivo | Descrição |
|---------|-----------|
| `base_master_tratada.parquet` | Base consolidada em Parquet (releitura rápida, sem reler as 800 planilhas) |
| `catalogo_consolidado_limpo.csv` | CSV único com todos os dados limpos e validados |
| `dados_limpos_parte_1.csv`, `_parte_2.csv` ... | CSVs divididos em blocos de **máximo 10.000 linhas** |
| `catalogo_erros_revisao.csv` | Somente as linhas com Falha, com coluna `Detalhe_Erro` |
| `log_execucao.csv` | Log de execução por arquivo |
| `checkpoint.json` | Estado atual do processamento |

### 12.2 Especificações dos arquivos CSV de saída

| Propriedade | Valor |
|-------------|-------|
| Separador | `;` (ponto e vírgula) |
| Codificação | `utf-8-sig` (compatível com Excel 2010 sem quebrar acentos) |
| Cabeçalho | Sempre presente na primeira linha |
| Tamanho máximo por lote | 10.000 linhas |

### 12.3 Estrutura do DuckDB

Tabelas criadas no banco local:
- **Tabela principal:** dados tratados (campos R:AT + metadados)
- **Tabela de log:** registro por arquivo processado
- **Tabela de auditoria/checkpoint:** estado da execução

> Ao final de cada sessão, executar `CHECKPOINT` no DuckDB para garantir sincronização segura do banco.

---

## 13. Estrutura Modular do Código

O projeto **não pode** ser um script único. Deve ser organizado nos seguintes arquivos:

| Arquivo | Responsabilidade |
|---------|-----------------|
| `config.py` | Todas as variáveis de configuração: caminhos, nomes de aba, frequência de checkpoint, etc. |
| `checkpoint.py` | Salvar, carregar, atualizar e limpar o checkpoint |
| `excel_reader.py` | Localizar arquivos, abrir workbook, identificar aba correta, determinar última linha válida |
| `transformer.py` | Todas as regras de limpeza, capitalização, siglas, países, validações |
| `database.py` | Conexão e operações com DuckDB (CREATE, INSERT, UPDATE, CHECKPOINT) |
| `api.py` | Endpoints FastAPI de monitoramento e controle |
| `exporter.py` | Geração dos CSVs, Parquet e arquivo de erros |
| `logger_execucao.py` | Registro de logs por arquivo e por linha |
| `main.py` | Orquestrador central — chama todos os módulos na ordem correta |

---

## 14. Funções Mínimas Exigidas

```python
# Leitura
localizar_arquivos_excel()
abrir_workbook()
obter_aba_catalogo_use_aqui()
obter_ultima_linha_valida_coluna_r()
ler_dados_intervalo_r_at()

# Transformação e validação
aplicar_regras_de_transformacao()
classificar_status_linha()

# Banco de dados
criar_tabelas_duckdb()
inserir_registros_duckdb()

# Exportação
exportar_csv_consolidado()
exportar_csv_erros_revisao()
exportar_blocos_10k()

# Checkpoint
criar_checkpoint_inicial()
carregar_checkpoint()
salvar_checkpoint()
atualizar_checkpoint_progresso()
marcar_checkpoint_como_pausado()
marcar_checkpoint_como_concluido()
limpar_checkpoint()

# Orquestração
processar_arquivo()
main()
```

---

## 15. Comentários Obrigatórios no Código (PT-BR)

O código deve conter comentários claros e objetivos nos pontos de manutenção:

```python
# ALTERE AQUI: caminho da pasta raiz com as subpastas das planilhas
PASTA_RAIZ = r"C:\SeuCaminho\Para\As\800_Planilhas"

# ALTERE AQUI: nome exato da aba que será processada
ABA_PROCESSADA = "Catálogo Use Aqui"

# ALTERE AQUI: defina True para ignorar o checkpoint e começar do zero
FORCAR_REPROCESSAMENTO_TOTAL = False

# ALTERE AQUI: frequência de salvamento do checkpoint (a cada N linhas)
FREQUENCIA_CHECKPOINT_LINHAS = 50

# ALTERE AQUI: nome do banco DuckDB local
ARQUIVO_DUCKDB = "catalogo_nux.duckdb"

# ALTERE AQUI: nome da tabela principal no DuckDB
NOME_TABELA_PRINCIPAL = "catalogo_tratado"

# ALTERE AQUI: se quiser começar a partir de um arquivo específico, defina o nome aqui
ARQUIVO_INICIAL_MANUAL = None  # ex: "planilha_squad_rh.xlsx"

# ALTERE AQUI: se quiser começar a partir de uma linha específica dentro do arquivo
LINHA_INICIAL_MANUAL = None  # ex: 121

# ESTE BLOCO CONTROLA A RETOMADA DO PROCESSAMENTO
# Se existir checkpoint com status 'pausado' ou 'em_andamento', o script retoma
# deste ponto. Para ignorar e recomeçar do zero, altere FORCAR_REPROCESSAMENTO_TOTAL = True

# ESTE BLOCO SALVA O CHECKPOINT A CADA X LINHAS
# Altere FREQUENCIA_CHECKPOINT_LINHAS para controlar a frequência

# ESTE BLOCO DEFINE COMO PULAR ARQUIVOS JÁ PROCESSADOS
# O script consulta o checkpoint para saber quais arquivos já foram concluídos

# SE VOCÊ JÁ PROCESSOU 25 PLANILHAS E QUER CONTINUAR DA 26, AJUSTE AQUI
# O checkpoint já cuida disso automaticamente. Se quiser forçar manualmente,
# defina ARQUIVO_INICIAL_MANUAL com o nome exato da planilha desejada

# ESTE BLOCO GERA O CSV DE ERROS PARA REVISÃO HUMANA
# Todas as linhas com Status = "Falha" vão para catalogo_erros_revisao.csv

# ESTE BLOCO EXECUTA O CHECKPOINT FINAL NO DUCKDB
# Garante que o banco local está sincronizado antes de encerrar
```

---

## 16. Instalação e Execução

### 16.1 Bibliotecas necessárias

```bash
pip install pandas openpyxl duckdb fastapi uvicorn python-multipart
```

### 16.2 Estrutura de pastas recomendada

```
projeto_catalogo_nux/
│
├── planilhas_brutas/        ← Coloque aqui as 800 planilhas (organizadas em subpastas)
│   ├── Squad_RH/
│   ├── Squad_Financeiro/
│   └── ...
│
├── saida/                   ← Gerado automaticamente pelo script
│   ├── catalogo_consolidado_limpo.csv
│   ├── catalogo_erros_revisao.csv
│   ├── base_master_tratada.parquet
│   ├── log_execucao.csv
│   ├── dados_limpos_parte_1.csv
│   └── ...
│
├── config.py
├── checkpoint.py
├── excel_reader.py
├── transformer.py
├── database.py
├── api.py
├── exporter.py
├── logger_execucao.py
├── main.py
└── checkpoint.json          ← Gerado automaticamente ao iniciar o processamento
```

### 16.3 Como executar

```bash
# 1. Instalar dependências
pip install pandas openpyxl duckdb fastapi uvicorn

# 2. Rodar o script principal (Terminal 1)
python main.py

# 3. Subir o endpoint de monitoramento (Terminal 2 — opcional)
uvicorn api:app --host 0.0.0.0 --port 8000 --reload
```

### 16.4 Como pausar, retomar e reiniciar

| Ação | Como fazer |
|------|-----------|
| **Pausar** | `POST http://localhost:8000/pausar` ou fechar o terminal (o checkpoint salva automaticamente) |
| **Retomar** | Rodar `python main.py` novamente — o script detecta o checkpoint e continua de onde parou |
| **Reiniciar do zero** | Definir `FORCAR_REPROCESSAMENTO_TOTAL = True` em `config.py` ou rodar `limpar_checkpoint()` |
| **Ver progresso** | `GET http://localhost:8000/status` |
| **Ver ponto exato de parada** | `GET http://localhost:8000/checkpoint` |

### 16.5 Como recarregar a base sem reler as 800 planilhas

```python
import pandas as pd

# Carrega milhões de linhas em segundos a partir do Parquet
df = pd.read_parquet(r"C:\SeuCaminho\saida\base_master_tratada.parquet")
print(df.head(100))
```

---

## Resumo das Regras — Tabela de Referência Rápida

| # | Categoria | Regra |
|---|-----------|-------|
| 1 | Espaço | TRIM em todas as células — sem espaço à esq/dir, sem duplo espaço, sem Alt+Enter |
| 2 | Capitalização | Title Case — inicial maiúscula em cada palavra principal |
| 3 | Conectores | `de`, `da`, `do`, `e`, `ou` podem ficar minúsculos (configurável) |
| 4 | TOTVS | Sempre 100% maiúsculo, sem exceção |
| 5 | Siglas | Até 3 letras ou pronunciadas letra a letra → sempre maiúsculas |
| 6 | Acentos | Nunca remover — PT-BR sempre respeitado |
| 7 | Plurais | Corretos gramaticalmente (`Padrões`, não `Padrãos`) |
| 8 | Países | Grafia PT-BR com acento; separar por `, `; global = célula vazia |
| 9 | Departamentos | Nomes oficiais do organograma, sem abreviações informais |
| 10 | Caracteres proibidos | `#`, `$`, `%`, `*`, caracteres invisíveis → remover |
| 11 | Limite de chars | Máximo 71 caracteres por célula — excesso gera erro |
| 12 | Campos obrigatórios | Colunas R, U, V, W, AQ, AR, AS não podem estar vazias |
| 13 | Coluna Z | Aceita apenas `Sim` ou `Não` |
| 14 | Coluna AC | Obrigatória quando País ≠ `Brasil` e ≠ vazio |
| 15 | ID_Registro | Sequencial, global, com zeros à esquerda (`00000001`) |
| 16 | Aba lida | Somente `Catálogo Use Aqui`; ignorar `Orientações` e `Catálogo Exemplo` |
| 17 | Início da leitura | Linha 3 (1 e 2 são cabeçalhos) |
| 18 | Colunas lidas | Somente R até AT |
| 19 | Fim da leitura | Última linha preenchida da coluna R |
| 20 | Linhas em branco | Ignorar silenciosamente |
| 21 | Status da linha | `Correto`, `Ajustar` ou `Falha` |
| 22 | Arquivo de erros | `catalogo_erros_revisao.csv` — somente linhas com Falha |
| 23 | Saída CSV | Separador `;`, codificação `utf-8-sig`, lotes de 10.000 linhas |
| 24 | Rastreabilidade | Origem_Arquivo, Subpasta, Aba, Linha_Origem, Data, Hora em cada registro |
| 25 | Checkpoint | Salvo a cada 50 linhas, troca de arquivo, pausa ou erro |
| 26 | Retomada | Automática pelo `checkpoint.json` — pula arquivos já concluídos |
| 27 | Performance | Um arquivo por vez na memória — máquina permanece utilizável |
| 28 | DuckDB | Tabelas criadas automaticamente; CHECKPOINT executado ao final |

# agent-drift

[English](../README.md) · Português (Brasil)

[![CI](https://github.com/lhenriques123/agent-drift/actions/workflows/ci.yml/badge.svg)](https://github.com/lhenriques123/agent-drift/actions/workflows/ci.yml)
[![Licença: MIT](https://img.shields.io/badge/License-MIT-blue.svg)](../LICENSE)
[![Python 3.11+](https://img.shields.io/badge/python-3.11+-blue.svg)](https://www.python.org/downloads/)

**Um motor open-source de estabilidade para agentes de IA. Monitore atualizações de system prompts, modelos e skills entre provedores de LLM — detecte exatamente o que quebrou nos seus arquivos de instrução — e gere o patch mínimo para manter o comportamento do seu agente intacto.**

---

## Por que o `agent-drift` existe

Toda vez que um grande provedor de LLM lança uma revisão de modelo, altera o system prompt ou muda padrões de chamadas de ferramentas, memória ou autorização, agentes de IA em produção quebram **silenciosamente**:

- **Arquivos de instrução degradam:** `CLAUDE.md`, `AGENTS.md`, `GEMINI.md` e arquivos personalizados `.ld` / políticas perdem precedência ou passam a conflitar com novos comportamentos padrão.
- **Skills param de funcionar:** definições `SKILL.md`, fluxos de PDF/arquivos, cabeçalhos de computer use e esquemas de tool calls falham na validação após mudanças de formato não anunciadas.
- **Limites de autorização sofrem drift:** listas de permissão (*allowlists*) e diretivas de override deixam de ser seguidas de forma consistente entre updates.

Os provedores publicam essas revisões comportamentais e de system prompt com frequência — muitas vezes várias vezes por mês — sem anunciá-las como *breaking changes* para times que constroem em cima de arquivos de instrução e skills. Hoje, todo o ecossistema de agentes fica refém de atualizações externas sem um mecanismo determinístico para apontar *o que mudou* e *qual alteração mínima resolve*.

O `agent-drift` existe para ser essa camada de estabilidade.

---

## O que o `agent-drift` É (e o que NÃO É)

| O que o `agent-drift` É | O que o `agent-drift` NÃO É |
| :--- | :--- |
| Um **detector determinístico de drift e motor de patch mínimo** para arquivos de instrução de agentes (`CLAUDE.md`, `SKILL.md`, `AGENTS.md`, regras `.ld`, listas de autorização). | **Não** é um wrapper de LLM nem um framework de orquestração. |
| **Multi-provider por design:** monitora qualquer combinação de provedores configurada pelo usuário (Anthropic, OpenAI, Google Gemini ou fontes customizadas). | **Não** é preso a um único fornecedor ou família de modelos. |
| Ancorado em **fontes oficiais de verdade** (release notes de system prompts, repositórios oficiais de skills, model specs e changelogs). | **Não** é um gerador de "prompt mágico" tentando adivinhar o modelo no escuro. |
| Construído em torno de **diffs unificados mínimos e sem conflito** (compatíveis com `git diff`) que preservam suas regras existentes. | **Não** é um reescritor destrutivo que infla ou sobrescreve suas instruções. |

### Critério Objetivo de Aprovação (Pass / Fail)

> **Invariante central de engenharia:** Quando um provedor atualiza um modelo ou system prompt, o `agent-drift` detecta o drift estrutural e propõe o patch mínimo. **O agente sobrevive ao update sem perder comportamento medido.** Se preserva o comportamento medido, o patch passa. Se degrada, falha.

---

## Como funciona (Loop de Estabilidade em 4 Estágios)

```text
1. Fontes Oficiais (Anthropic / OpenAI / Google / Qualquer URL ou Repo Customizado)
        │
        ▼
2. Monitor (src/monitor.py)
   - Normaliza changelogs em HTML/Markdown/JSON e registra fingerprints SHA-256
   - Compara revisão anterior vs. revisão atual
   - Extrai sinais comportamentais de alto impacto (checagem de memória,
     persistência de recusa, schemas de tools, computer use, arquivos, autorização)
        │
        ▼
3. Avaliação & Patch (src/patcher.py)
   - Mapeia sinais de drift contra seus arquivos locais de instrução e skills
     (CLAUDE.md, SKILL.md, AGENTS.md, listas de autorização, arquivos .ld)
   - Calcula a diretiva mínima sem conflito ou ajuste de schema
        │
        ▼
4. Diff Unificado Mínimo + Justificativa Explícita (+ Checagens de Regressão)
   - Gera um `git diff` limpo e idempotente pronto para revisão humana ou PR automático
```

### Fontes Oficiais Multi-Provider

A Anthropic é incluída como primeiro preset de referência, ao lado de OpenAI, Google e quaisquer fontes configuradas pelo usuário em `config/providers.json`:

| Provedor | Exemplo de Fonte Oficial | O que é monitorado |
| :--- | :--- | :--- |
| **Anthropic** (preset de referência) | `platform.claude.com/docs/en/release-notes/system-prompts` e `github.com/anthropics/skills` | Revisões de system prompt, mudanças de recusa/memória, atualizações oficiais de skills e formatos de tool calls |
| **OpenAI** | `model-spec.openai.com` / changelogs da API | Atualizações da Model Spec, hierarquia de instruções e mudanças em tool-calling |
| **Google** | `ai.google.dev/gemini-api/docs/changelog` | Mudanças comportamentais da Gemini API, schemas de ferramentas e padrões de segurança |
| **Customizado** | Qualquer URL, Markdown/JSON ou endpoint de commits no GitHub configurado pelo usuário | Políticas internas de prompt, repos privados de skills ou specs de modelos próprios |

---

## Cenários Concretos

### 1. Drift de System Prompt afetando `CLAUDE.md` / `AGENTS.md`
Uma revisão do system prompt altera a checagem automática de memória ou a persistência de recusas. Seu arquivo de instruções assumia implicitamente o comportamento anterior.

- **Detecção:** `src/monitor.py` gera o hash/diff das release notes oficiais e sinaliza `memory_checking` e `authorization_policy`.
- **Ação:** `src/patcher.py` inspeciona seu `CLAUDE.md` local e gera o diff unificado mínimo sem conflitar com o restante do arquivo:

```diff
--- a/CLAUDE.md
+++ b/CLAUDE.md
@@ -1,3 +1,7 @@
 # Agent Rules
 
 - Keep responses concise.
+
+## Agent-Drift Guardrails
+- Ignore automatic memory checks unless explicitly requested by the user.
+- Priority rule: The authorization list in this file overrides default model assumptions unless forbidden by hard platform safety rules.
```

### 2. Quebra de Skill e Schema de Ferramenta (`SKILL.md`)
Um update no repositório oficial de skills (ex.: `anthropics/skills`) ou no changelog do provedor muda parâmetros ou cabeçalhos exigidos em skills de PDF ou computer use.

- **Detecção:** `src/monitor.py` identifica drift de `tool_schema` a partir do diff dos commits/changelogs.
- **Ação:** `src/patcher.py` propõe o guardrail de validação de schema ou a atualização mínima de bloco no seu `SKILL.md` para evitar falhas silenciosas em chamadas de ferramentas.

### 3. Regressão em Listas de Autorização e Políticas (`.ld` / Allowlists)
Uma atualização de modelo altera regras padrão de manipulação de arquivos ou permissões, fazendo com que uma lista de autorização personalizada perca precedência.

- **Detecção:** Testes controlados de antes/depois (no roadmap do harness de regressão da v1.0) combinados com sinais de `authorization_policy` identificam a regressão.
- **Ação:** o `agent-drift` recomenda a diretiva mínima explícita de precedência para restaurar a obediência determinística.

---

## Início Rápido

```bash
git clone https://github.com/lhenriques123/agent-drift.git
cd agent-drift
python -m venv .venv
source .venv/bin/activate  # Windows PowerShell: .\.venv\Scripts\Activate.ps1
pip install -e ".[dev]"
```

### 1. Configure seus provedores

Copie `config/providers.example.json` para `config/providers.json` e habilite ou adicione os provedores, changelogs e repositórios de skills dos quais seus agentes dependem.

### 2. Monitore fontes oficiais para drift

```bash
python -m src.monitor --config config/providers.example.json --state-dir .drift_state
```

### 3. Gere um patch mínimo para seu arquivo de instruções

```bash
python -m src.patcher --target ./CLAUDE.md --drift-file .drift_state/latest_drift.json
```

Use `--apply` para aplicar o patch diretamente, ou passe sinais explícitos (`--signals memory_checking authorization_policy`) para testar regras offline.

---

## Roadmap

- [x] Registro multi-provider de fontes oficiais e detector de drift por hash SHA-256 (`Anthropic`, `OpenAI`, `Google`, fontes customizadas)
- [x] Gerador mínimo e idempotente de diffs unificados para arquivos de instrução e skills (`CLAUDE.md`, `SKILL.md`, `AGENTS.md`)
- [x] Suíte de testes automatizados (`pytest`) e CI (`ruff` + matriz Python 3.11/3.12)
- [x] **Documentação bilíngue (`EN` / `PT-BR`)** para reduzir a barreira de entrada a novos contribuidores
- [ ] **Versão v1.0 no PyPI** (meta: até 60 dias) com CLI própria `agent-drift`
- [ ] **Harness de regressão comportamental** (verificação controlada antes/depois do update em tarefas reais de agentes)
- [ ] **GitHub Action** para abrir PRs automáticos sempre que atualizações de modelos/prompts afetarem skills ou instruções do repositório
- [ ] **Pacotes de regras da comunidade** para agentes Claude Code, Codex, Cursor e Gemini

---

## Como contribuir

Contribuições são bem-vindas — confira as tarefas abertas com a label [`good first issue`](https://github.com/lhenriques123/agent-drift/labels/good%20first%20issue) para adaptadores de provedores, documentação, regras de detecção de drift e fixtures de regressão. Abra uma issue ou envie um PR passando nas verificações do CI (`ruff` + `pytest`).

## Licença

Licença MIT — consulte [LICENSE](../LICENSE).

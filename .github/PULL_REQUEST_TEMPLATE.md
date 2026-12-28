## 📋 Descrição da Alteração

Descreva de forma clara e objetiva o que este Pull Request implementa ou corrige:

- **Problema / Motivação:**
- **Solução proposta:**
- **Issue relacionada (se houver):** Closes #

---

## 🏷️ Tipo de Mudança

- [ ] `feat`: Nova funcionalidade ou novo módulo/KPI
- [ ] `dataset`: Novo dataset de dados abertos (ANEEL, ONS, CCEE, CVM, BCB, EPE, MME, etc.)
- [ ] `fix`: Correção de bug técnico ou ajuste em cálculo regulatório
- [ ] `docs`: Melhoria em documentação ou diagramas
- [ ] `perf` / `refactor`: Otimização de queries BigQuery, performance ou refatoração

---

## 🌐 Procedência dos Dados Abertos *(preencher se adicionar/alterar datasets)*

- **Órgão / Fonte oficial:** (ex.: ANEEL, ONS, CCEE, CVM, BCB, EPE)
- **URL pública da fonte:**
- **Licença dos dados:** (ex.: Dados Abertos / CC-BY / Domínio Público)
- **Periodicidade de atualização:** (ex.: Diária, Mensal, Trimestral)
- **Conformidade LGPD:** Confirmo que o dataset não contém dados pessoais (PII).

---

## ✅ Checklist Obrigatório antes do Review

- [ ] Meu código segue os padrões do [`CONTRIBUTING.md`](CONTRIBUTING.md).
- [ ] Executei `npm run build` na pasta `frontend/` sem erros de TypeScript/Vite (quando aplicável).
- [ ] Validei a API localmente em modo offline/fallback (`SEED_DATA`), sem quebrar usuários que não possuem conta GCP.
- [ ] Confirmo que **nenhum segredo, arquivo `.env`, token ou chave GCP** foi incluído neste PR.
- [ ] Incluí ou atualizei testes automatizados para a mudança (quando aplicável).

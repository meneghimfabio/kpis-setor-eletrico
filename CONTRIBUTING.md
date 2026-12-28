# Diretrizes de Contribuição 🤝⚡

Agradecemos imensamente o interesse em colaborar com o **Painel do Setor Elétrico Brasileiro & Data Lakehouse ANEEL**!

Este é um projeto **open source (Licença MIT)** voltado à transparência, engenharia de dados e análise regulatória sobre **dados abertos oficiais do setor elétrico brasileiro**.

---

## 🧭 Modelo de Colaboração (Fork + Pull Request)

Para manter a estabilidade da branch `main`, a confiabilidade regulatória e a segurança da infraestrutura em nuvem, todas as contribuições da comunidade seguem o fluxo padrão **Fork ➔ Branch ➔ Pull Request**:

1. **Faça um Fork do Repositório**:
   Acesse `https://github.com/meneghimfabio/kpis-setor-eletrico` e clique em **Fork** para criar uma cópia na sua conta GitHub.

2. **Clone o seu Fork e configure o `upstream`**:
   ```bash
   git clone https://github.com/<SEU_USUARIO>/kpis-setor-eletrico.git
   cd kpis-setor-eletrico
   git remote add upstream https://github.com/meneghimfabio/kpis-setor-eletrico.git
   ```

3. **Crie uma Branch Temática a partir da `main` atualizada**:
   ```bash
   git fetch upstream
   git checkout -b feat/meu-novo-dataset upstream/main
   # ou para correções:
   git checkout -b fix/ajuste-calculo-proret upstream/main
   ```

4. **Desenvolva, teste localmente e abra um Pull Request**:
   - Suba a branch para o **seu fork** (`git push origin feat/meu-novo-dataset`).
   - Abra um **Pull Request** contra a branch `main` do repositório oficial preenchendo o template de PR.
   - Aguarde os checks automáticos do CI (GitHub Actions) ficarem verdes e a revisão do mantenedor (`@meneghimfabio`).

> 💡 **Quer propor um novo dataset antes de programar?** Abra uma Issue usando o formulário **📊 Sugerir Novo Dataset de Dados Abertos** na aba **Issues**!

---

## 💻 Rodando 100% Local (Sem Precisar de Conta Google Cloud)

Você **não precisa** de acesso ao projeto GCP oficial nem de cartão de crédito na nuvem para desenvolver e testar localmente:

- O cliente [`bigquery_client.py`](backend/app/core/bigquery_client.py) possui **fallback determinístico automático (`SEED_DATA`)** quando não há credenciais GCP configuradas.
- Basta subir o backend e o frontend localmente:
  ```bash
  # 1. Backend FastAPI (escutando em 127.0.0.1:8000)
  cd backend
  python3 -m venv venv && source venv/bin/activate
  pip install -r requirements.txt
  python run.py

  # 2. Em outro terminal — Frontend React + Vite (http://localhost:5173)
  cd frontend
  npm install
  npm run dev
  ```

---

## ☁️ Testando Pipelines de Ingestão no Seu Próprio GCP (Opcional)

Se você for contribuir com novos ingestores em `pipelines/` ou modelos Dataform SQLX:

1. Copie `.env.example` para `.env` (**nunca comite `.env`** — já bloqueado no `.gitignore`).
2. Configure **o seu próprio projeto Google Cloud** nas variáveis `GCP_PROJECT_ID` e `GCS_BRONZE_BUCKET`.
3. Nunca utilize o ID do projeto de produção em novos códigos hardcoded — leia sempre via `os.getenv("GCP_PROJECT_ID")`.
4. Consulte [`SECURITY.md`](SECURITY.md) antes de mexer em autenticação, pipelines ou variáveis de ambiente.

---

## 📊 Critérios de Aceite para Novos Datasets de Dados Abertos

Para manter a credibilidade técnica do painel, todo novo dataset proposto ou implementado deve atender a:

- **Fonte primária oficial:** ANEEL, ONS, CCEE, EPE, MME, CVM, BCB ou órgão público equivalente, com URL documentada.
- **Licença aberta compatível** com a licença MIT do projeto.
- **Zero dados pessoais (LGPD):** Apenas dados públicos agregados, regulatórios ou corporativos públicos (sem CPF, e-mail, telefone ou dados sensíveis de consumidores).
- **Resiliência offline:** Novos endpoints devem degradar de forma graciosa (fallback/seed) caso o BigQuery não esteja conectado localmente.
- **Idempotência:** Ingestores e SQLs devem usar `MERGE` ou `CREATE OR REPLACE` para evitar duplicidades em reexecuções.

---

## 🧹 Padrões de Código & Validação Antes do PR

- **Backend (Python):**
  - Utilize *type hints*, modelos Pydantic e siga PEP 8.
  - Valide a sintaxe e execute os testes offline antes de enviar o PR:
    ```bash
    python -m compileall -q backend/app pipelines
    PYTHONPATH=backend:. python -m unittest \
      backend/tests/test_ccee_guarantees.py \
      backend/tests/test_sprint1_lakehouse.py \
      backend/tests/test_ingestion_security.py -v
    ```
- **Frontend (TypeScript / React):**
  - Componentes funcionais React com TypeScript estrito (sem imports não utilizados).
  - Execute obrigatoriamente `npm run build` na pasta `frontend/` sem erros.
- **Commits Semânticos:**
  - `feat:` Nova funcionalidade, KPI ou módulo no dashboard.
  - `fix:` Correção de bug técnico ou regulatório.
  - `docs:` Atualizações na documentação ou diagramas.
  - `refactor:` Refatoração sem alteração de comportamento.
  - `perf:` Otimizações de performance (ex.: BigQuery BI Engine / SQL).
  - `chore:` Manutenção de CI, dependências ou governança.

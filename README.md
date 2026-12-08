# Agenda Nails — Sistema de Apoio à Decisão (SAD)

Aplicação web progressiva (**PWA**) em **Flask + PostgreSQL** (com **SQLite** local como alternativa), projetada para apoio à decisão operacional e financeira de um estúdio de nail design, com interface responsiva voltada ao uso em dispositivos móveis.

## Contexto Acadêmico

Projeto desenvolvido no âmbito da disciplina de **Sistemas de Apoio à Decisão (SAD)** do curso de Bacharelado em **Sistemas de Informação** — **CERES/UFRN**.

O sistema apoia a tomada de decisão gerencial deixando a decisão final sempre com a profissional, combinando:
- **Visão Geral (Dashboard):** acompanhamento da meta de salário mensal, indicadores financeiros e operacionais semanais, **Matriz BCG** interativa (*Estrelas*, *Vacas leiteiras*, *Interrogações* e *Revisar*), rotina semanal, agenda do dia, oportunidades de encaixe e calendário mensal de intensidade de movimento.
- **Agenda e Novo Agendamento:** gestão de clientes, horários, turnos de atendimento e histórico de serviços concluídos.
- **Serviços e Rentabilidade:** análise visual do portfólio apoiada por programação linear (**Simplex**), destacando retorno médio por hora, serviço carro-chefe, margem líquida, alertas de preço/tempo e sinalização visual (*Priorizar*, *Manter* e *Repensar*).
- **Finanças (Gastos):** lançamento e controle de estoque de produtos e despesas operacionais do estúdio por período.
- **Configurações:** definição de dias e horários de atendimento, intervalos e capacidade semanal de trabalho.

## Tecnologias

- **Backend:** Python 3, Flask, `ahpy`, `scipy` (otimização linear / Simplex)
- **Visualização & PWA:** Chart.js, Web App Manifest e Service Worker (`manifest.json`, `sw.js`)
- **Banco de Dados:** PostgreSQL (via `psycopg` / `DATABASE_URL`) ou SQLite local (`manicure.db`)

## Como rodar localmente

```bash
python3 -m venv .venv
source .venv/bin/activate   # Windows: .venv\Scripts\activate
pip install -r requirements.txt
python app.py
```

Abra `http://localhost:5000` no navegador (ou `http://IP-DO-PC:5000` no celular conectado à mesma rede local).

## Banco de dados

O sistema seleciona o banco automaticamente pela variável de ambiente `DATABASE_URL`:

- **Definida** (`postgresql://usuario:senha@host:5432/banco`): utiliza **PostgreSQL**. As tabelas e os serviços padrão são criados automaticamente na primeira execução.
- **Não definida**: utiliza o banco **SQLite** local (`manicure.db`), ideal para testes e desenvolvimento sem servidor externo.

```bash
# Linux / macOS
export DATABASE_URL="postgresql://usuario:senha@host:5432/banco"

# Windows (PowerShell)
$env:DATABASE_URL="postgresql://usuario:senha@host:5432/banco"
```

Em provedores de nuvem (como Supabase ou Render), utilize a *connection string* fornecida pelo painel; caso exija SSL, mantenha `?sslmode=require` ao final. Nunca versionar senhas ou arquivos `.env` no Git.

### Migração opcional do SQLite para PostgreSQL

Com `DATABASE_URL` definida, execute uma única vez caso deseje migrar registros locais existentes:

```bash
python migrar_sqlite_para_postgres.py   # lê ./manicure.db
```

## Publicação

Para ambientes de produção, defina as variáveis de ambiente `SECRET_KEY` e `DATABASE_URL` e execute a aplicação via servidor WSGI (como `gunicorn app:app`) ou plataforma serverless compatível com Python/Flask.
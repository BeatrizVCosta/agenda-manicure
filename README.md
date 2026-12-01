# Agenda & Finanças da Manicure
Flask + PostgreSQL (com SQLite local como alternativa), feito para celular.

## Rodar
```
python -m venv .venv && source .venv/bin/activate   # Windows: .venv\Scripts\activate
pip install -r requirements.txt
python app.py
```
Abra http://localhost:5000 (no celular: http://IP-DO-PC:5000 na mesma rede).

## Banco de dados
O app escolhe o banco pela variável de ambiente `DATABASE_URL`:

- **Definida** (`postgresql://usuario:senha@host:5432/banco`): usa PostgreSQL. As tabelas e os 8 serviços padrão são criados sozinhos na primeira execução.
- **Não definida**: usa o SQLite local `manicure.db`, como antes (útil para testar sem servidor).

```
# Linux/macOS
export DATABASE_URL="postgresql://usuario:senha@host:5432/banco"
# Windows (PowerShell)
$env:DATABASE_URL="postgresql://usuario:senha@host:5432/banco"
```
Em serviços na nuvem (Supabase, Render etc.) copie a connection string do painel; se ela exigir SSL, mantenha `?sslmode=require` no final. Não coloque a senha no código nem no Git.

### Levar os dados do `manicure.db` antigo para o PostgreSQL
Com `DATABASE_URL` definida, rode uma vez:
```
python migrar_sqlite_para_postgres.py            # lê ./manicure.db
```
O script só lê o `manicure.db`, recusa-se a rodar se o PostgreSQL já tiver clientes, agendamentos ou gastos (use `--substituir` para apagar e copiar de novo) e mostra a contagem de linhas de cada tabela.

Para publicar: defina `SECRET_KEY` e `DATABASE_URL` e use um servidor como gunicorn (`gunicorn app:app`).

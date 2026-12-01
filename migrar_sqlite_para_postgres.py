"""Copia os dados do SQLite antigo (manicure.db) para o PostgreSQL indicado em DATABASE_URL.

Uso:
    export DATABASE_URL="postgresql://usuario:senha@host:5432/banco"
    python migrar_sqlite_para_postgres.py                    # usa ./manicure.db
    python migrar_sqlite_para_postgres.py caminho/manicure.db
    python migrar_sqlite_para_postgres.py --substituir       # apaga o que já existir no PostgreSQL antes de copiar

Por segurança, o script não faz nada se o PostgreSQL já tiver clientes, agendamentos ou gastos
(a menos que você passe --substituir). O manicure.db não é alterado: ele só é lido.
"""
import os, sys, sqlite3

if not os.environ.get("DATABASE_URL", "").strip():
    sys.exit("Defina a variável DATABASE_URL (postgresql://...) antes de rodar a migração.")

import app  # ao importar, o app cria as tabelas no PostgreSQL (init_db)

ARGS = [a for a in sys.argv[1:] if not a.startswith("--")]
SUBSTITUIR = "--substituir" in sys.argv
CAMINHO = ARGS[0] if ARGS else app.DB
TABELAS = ["servicos", "clientes", "agendamentos", "despesas", "config"]
COM_ID = ["servicos", "clientes", "agendamentos", "despesas"]

if not os.path.exists(CAMINHO):
    sys.exit(f"Arquivo SQLite não encontrado: {CAMINHO}")

origem = sqlite3.connect(f"file:{CAMINHO}?mode=ro", uri=True)  # somente leitura
origem.row_factory = sqlite3.Row
destino = app.conectar()
try:
    ocupadas = [t for t in ("clientes", "agendamentos", "despesas")
                if destino.execute(f"SELECT COUNT(*) FROM {t}").fetchone()[0]]
    if ocupadas and not SUBSTITUIR:
        sys.exit(f"O PostgreSQL já tem dados em: {', '.join(ocupadas)}. "
                 "Nada foi alterado. Use --substituir se quiser apagar e copiar de novo.")

    # As tabelas acabaram de ser criadas com serviços/configurações padrão; elas são substituídas pelas do SQLite.
    destino.execute("TRUNCATE agendamentos, despesas, clientes, servicos, config RESTART IDENTITY")

    for t in TABELAS:
        cols_origem = [r[1] for r in origem.execute(f"PRAGMA table_info({t})")]
        cols_destino = {c.name for c in destino.execute(f"SELECT * FROM {t} LIMIT 0").description}
        cols = [c for c in cols_origem if c in cols_destino]  # bancos antigos podem ter menos colunas
        linhas = [tuple(r[c] for c in cols) for r in origem.execute(f"SELECT {', '.join(cols)} FROM {t}")]
        if linhas:
            destino.executemany(f"INSERT INTO {t}({', '.join(cols)}) VALUES({', '.join('?' * len(cols))})", linhas)

    # Como os ids foram copiados à mão, ajusta o contador automático para continuar depois do maior id.
    for t in COM_ID:
        destino.execute(
            f"SELECT setval(pg_get_serial_sequence('{t}', 'id'), "
            f"COALESCE((SELECT MAX(id) FROM {t}), 1), (SELECT MAX(id) IS NOT NULL FROM {t}))")
    destino.commit()

    print("Migração concluída (SQLite -> PostgreSQL):")
    for t in TABELAS:
        n_o = origem.execute(f"SELECT COUNT(*) FROM {t}").fetchone()[0]
        n_d = destino.execute(f"SELECT COUNT(*) FROM {t}").fetchone()[0]
        print(f"  {t:13} origem={n_o:<5} destino={n_d:<5} {'ok' if n_o == n_d else 'DIFERENTE'}")
except Exception:
    destino.raw.rollback()
    raise
finally:
    destino.close()
    origem.close()

app.init_db()  # completa configurações padrão que o banco antigo não tinha (ex.: meta de salário)

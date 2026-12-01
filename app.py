import os, sqlite3, json,ahpy,math
from datetime import date, datetime, timedelta
from flask import Flask, g, render_template, request, redirect, url_for, flash

app = Flask(__name__)
app.secret_key = os.environ.get("SECRET_KEY", "troque-esta-chave")
DB = os.path.join(os.path.dirname(os.path.abspath(__file__)), "manicure.db")

# nome, preço, custo direto, horas que leva (edite na tela Serviços)
PADRAO = [
    ("Alongamento em gel — Molde F1", 100, 9, 2.5),
    ("Alongamento em gel — Tips", 110, 9.4, 2.5),
    ("Blindagem", 80, 7, 2),
    ("Esmaltação em gel", 60, 7.5, 1.5),
    ("Pedicure com esmaltação em Gel", 60, 10, 1.5),
    ("Manutenção", 70, 5, 2),
    ("ALONGAMENTO FIBRA DE VIDRO", 120, 11, 3),
    ("POSTIÇA REALISTA", 80, 9.5, 2),
]
SCHEMA = """
CREATE TABLE IF NOT EXISTS servicos(id INTEGER PRIMARY KEY, nome TEXT, preco REAL, custo REAL, horas REAL DEFAULT 1, ativo INTEGER DEFAULT 1);
CREATE TABLE IF NOT EXISTS clientes(id INTEGER PRIMARY KEY, nome TEXT, contato TEXT UNIQUE);
CREATE TABLE IF NOT EXISTS agendamentos(id INTEGER PRIMARY KEY, cliente_id INT, servico_id INT, data TEXT, hora TEXT,
  preco REAL, custo REAL, horas REAL, status TEXT DEFAULT 'agendado', obs TEXT);
CREATE TABLE IF NOT EXISTS despesas(id INTEGER PRIMARY KEY, data TEXT, descricao TEXT, valor REAL, categoria TEXT);
CREATE TABLE IF NOT EXISTS config(chave TEXT PRIMARY KEY, valor TEXT);
"""

def db():
    if "db" not in g:
        g.db = sqlite3.connect(DB)
        g.db.row_factory = sqlite3.Row
    return g.db

@app.teardown_appcontext
def close(_):
    d = g.pop("db", None)
    if d: d.close()

def init_db():
    c = sqlite3.connect(DB)
    c.executescript(SCHEMA)
    if not c.execute("SELECT 1 FROM servicos").fetchone():
        c.executemany("INSERT INTO servicos(nome,preco,custo,horas) VALUES(?,?,?,?)", PADRAO)
    if "categoria" not in [r[1] for r in c.execute("PRAGMA table_info(despesas)")]:
        c.execute("ALTER TABLE despesas ADD COLUMN categoria TEXT")  # bancos criados antes desta versão
    c.execute("INSERT OR IGNORE INTO config VALUES('meta_salario','1800')")
    PADROES_CONFIG = {
        "hora_inicio": "08:30",
        "hora_fim": "17:30",
        "almoco_ativo": "1",
        "almoco_inicio": "12:00",
        "almoco_fim": "13:00",
        "dias_funcionamento": json.dumps(
            ["Segunda", "Terça", "Quarta", "Quinta", "Sexta", "Sábado"],
            ensure_ascii=False
        ),
        "c12": "1",
        "c13": "1",
        "c23": "1",
        "turno_preferido": "ambos",
    }
    for chave, valor in PADROES_CONFIG.items():
        c.execute("INSERT OR IGNORE INTO config(chave, valor) VALUES(?, ?)",
            (chave, valor))
    c.commit(); c.close()

@app.template_filter("brl")
def brl(v):
    return "R$ " + f"{(v or 0):,.2f}".replace(",", "X").replace(".", ",").replace("X", ".")

DIAS = ["Segunda", "Terça", "Quarta", "Quinta", "Sexta", "Sábado", "Domingo"]
@app.template_filter("dia_br")
def dia_br(s):
    d = date.fromisoformat(s)
    return f"{DIAS[d.weekday()]}, {d:%d/%m}"

@app.template_filter("eh_domingo")
def eh_domingo(s):
    return date.fromisoformat(s).weekday() == 6

@app.template_filter("fim")
def fim(a):
    t = datetime.strptime(a["hora"], "%H:%M") + timedelta(hours=a["horas"] or 0)
    return t.strftime("%H:%M")

# ---------- INÍCIO ----------
@app.route("/")
def inicio():
    off = int(request.args.get("s", 0))
    ini = date.today() - timedelta(days=date.today().weekday()) + timedelta(weeks=off)
    f = ini + timedelta(days=6)
    rows = db().execute("""SELECT a.*, c.nome cliente, c.contato, s.nome servico FROM agendamentos a
        JOIN clientes c ON c.id=a.cliente_id JOIN servicos s ON s.id=a.servico_id
        WHERE a.data BETWEEN ? AND ? ORDER BY a.data, a.hora""", (ini.isoformat(), f.isoformat())).fetchall()
    dias = {}
    for i in range(7):
        dias[(ini + timedelta(days=i)).isoformat()] = []
    for r in rows: dias[r["data"]].append(r)
    return render_template("inicio.html", dias=dias, ini=ini, f=f, off=off, hoje=date.today().isoformat())

@app.post("/status/<int:i>/<st>")
def status(i, st):
    if st in ("agendado", "concluido", "cancelado"):
        db().execute("UPDATE agendamentos SET status=? WHERE id=?", (st, i)); db().commit()
    return redirect(request.referrer or url_for("inicio"))

# ---------- SERVIÇOS ----------
@app.route("/servicos")
def servicos():
    return render_template("servicos.html", lista=db().execute("SELECT * FROM servicos WHERE ativo=1 ORDER BY nome").fetchall())

@app.post("/servicos/salvar")
def servico_salvar():
    f = request.form
    v = lambda k: float((f.get(k) or "0").replace(",", "."))
    if f.get("id"):
        db().execute("UPDATE servicos SET nome=?,preco=?,custo=?,horas=? WHERE id=?",
                     (f["nome"], v("preco"), v("custo"), v("horas"), f["id"]))
    else:
        db().execute("INSERT INTO servicos(nome,preco,custo,horas) VALUES(?,?,?,?)", (f["nome"], v("preco"), v("custo"), v("horas")))
    db().commit(); flash("Serviço salvo.")
    return redirect(url_for("servicos"))

@app.post("/servicos/<int:i>/excluir")
def servico_excluir(i):  # só desativa, para não quebrar o histórico
    db().execute("UPDATE servicos SET ativo=0 WHERE id=?", (i,)); db().commit()
    return redirect(url_for("servicos"))

# ---------- APOIO À DECISÃO (SAD) ----------
# Fase de interface: sem cálculos, modelos ou base histórica definitiva (aguardando validação metodológica).
@app.route("/sad")
def sad():
    lista = db().execute("SELECT id, nome FROM servicos WHERE ativo=1 ORDER BY nome").fetchall()
    return render_template("sad.html", servicos=lista, dias=DIAS)

DIAS_CONFIG = [
    "Segunda", "Terça", "Quarta", "Quinta",
    "Sexta", "Sábado", "Domingo"
]

# Escala fundamental de Saaty e seus recíprocos.
ESCALA_AHP = [
    ("1/9", "1/9 — o segundo é extremamente mais importante"),
    ("1/7", "1/7 — o segundo é muito fortemente mais importante"),
    ("1/5", "1/5 — o segundo é fortemente mais importante"),
    ("1/3", "1/3 — o segundo é moderadamente mais importante"),
    ("1", "1 — igualmente importantes"),
    ("3", "3 — o primeiro é moderadamente mais importante"),
    ("5", "5 — o primeiro é fortemente mais importante"),
    ("7", "7 — o primeiro é muito fortemente mais importante"),
    ("9", "9 — o primeiro é extremamente mais importante"),
]


def ler_config():
    linhas = db().execute("SELECT chave, valor FROM config").fetchall()
    valores = {r["chave"]: r["valor"] for r in linhas}

    padroes = {
        "hora_inicio": "08:30",
        "hora_fim": "17:30",
        "almoco_ativo": "1",
        "almoco_inicio": "12:00",
        "almoco_fim": "13:00",
        "dias_funcionamento": json.dumps(
            ["Segunda", "Terça", "Quarta", "Quinta", "Sexta", "Sábado"],
            ensure_ascii=False
        ),
        "c12": "1",
        "c13": "1",
        "c23": "1",
        "turno_preferido": "ambos",
    }
    padroes.update(valores)

    try:
        padroes["dias_funcionamento"] = json.loads(
            padroes["dias_funcionamento"]
        )
    except (TypeError, json.JSONDecodeError):
        padroes["dias_funcionamento"] = []

    return padroes


def valor_saaty(valor):
    """Converte '1/3', '1', '3' etc. em número."""
    if "/" in valor:
        numerador, denominador = valor.split("/", 1)
        return float(numerador) / float(denominador)
    return float(valor)

def calcular_ahp(c12, c13, c23):

    comparacoes = {
        ("Redução do tempo ocioso",
         "Equilíbrio da jornada"): valor_saaty(c12),

        ("Redução do tempo ocioso",
         "Preferência por períodos do dia"): valor_saaty(c13),

        ("Equilíbrio da jornada",
         "Preferência por períodos do dia"): valor_saaty(c23)
    }

    resultado = ahpy.Compare(
        name="Critérios de agendamento",
        comparisons=comparacoes,
        precision=4,
        random_index="saaty"
    )

    return {
        "pesos": resultado.target_weights,
        "consistencia": resultado.consistency_ratio
    }

def minutos_horario(horario):
    """Converte HH:MM em minutos."""
    hora, minuto = map(int, horario.split(":"))
    return hora * 60 + minuto


def formatar_horario(minutos):
    """Converte minutos em HH:MM."""
    return f"{minutos // 60:02d}:{minutos % 60:02d}"


def buscar_horarios_disponiveis(servico_id):
    d = db()
    cfg = ler_config()

    # Busca a duração do procedimento selecionado
    servico = d.execute(
        "SELECT horas FROM servicos WHERE id=? AND ativo=1",
        (servico_id,)
    ).fetchone()

    if not servico:
        return []

    duracao = round(float(servico["horas"] or 0) * 60)

    if duracao <= 0:
        return []

    # Configurações do expediente
    inicio_expediente = minutos_horario(cfg["hora_inicio"])
    fim_expediente = minutos_horario(cfg["hora_fim"])

    # Configuração do almoço
    almoco_ativo = cfg["almoco_ativo"] == "1"

    if almoco_ativo:
        inicio_almoco = minutos_horario(cfg["almoco_inicio"])
        fim_almoco = minutos_horario(cfg["almoco_fim"])

    # Período: hoje até domingo
    hoje = date.today()
    domingo = hoje + timedelta(days=6 - hoje.weekday())

    # Busca os agendamentos existentes no período
    agendamentos = d.execute("""
        SELECT data, hora, horas
        FROM agendamentos
        WHERE data BETWEEN ? AND ?
        AND COALESCE(status, 'agendado') != 'cancelado'
        ORDER BY data, hora
    """, (hoje.isoformat(), domingo.isoformat())).fetchall()

    # Organiza os agendamentos por data
    ocupados = {}

    for ag in agendamentos:
        data_ag = ag["data"]

        inicio = minutos_horario(ag["hora"])
        fim = inicio + round(float(ag["horas"] or 0) * 60)

        ocupados.setdefault(data_ag, []).append((inicio, fim))

    dias_funcionamento = cfg["dias_funcionamento"]

    sugestoes = []

    # Percorre os dias restantes da semana
    for deslocamento in range((domingo - hoje).days + 1):

        dia = hoje + timedelta(days=deslocamento)
        nome_dia = DIAS_CONFIG[dia.weekday()]

        # Ignora dias em que não há atendimento
        if nome_dia not in dias_funcionamento:
            continue

        primeiro_horario = inicio_expediente

        # No dia atual, ignora horários que já passaram
        if dia == hoje:
            agora = datetime.now()
            minutos_atuais = agora.hour * 60 + agora.minute

            primeiro_horario = max(
                primeiro_horario,
                ((minutos_atuais + 29) // 30) * 30
            )

        # Garante intervalos de 30 minutos
        diferenca = primeiro_horario - inicio_expediente
        passos = max(0, (diferenca + 29) // 30)

        horario = inicio_expediente + passos * 30

        while horario + duracao <= fim_expediente:

            fim_atendimento = horario + duracao

            # Verifica conflito com o almoço
            conflito_almoco = (
                almoco_ativo
                and horario < fim_almoco
                and fim_atendimento > inicio_almoco
            )

            if conflito_almoco:
                horario += 30
                continue

            # Verifica conflito com outros atendimentos
            conflito_agendamento = False

            for ocupado_inicio, ocupado_fim in ocupados.get(
                dia.isoformat(), []
            ):
                if (
                    horario < ocupado_fim
                    and fim_atendimento > ocupado_inicio
                ):
                    conflito_agendamento = True
                    break

            if not conflito_agendamento:
                sugestoes.append({
                    "data": dia.isoformat(),
                    "dia": nome_dia,
                    "hora": formatar_horario(horario),
                    "fim": formatar_horario(fim_atendimento),
                    "duracao": duracao
                })

            horario += 30

    return sugestoes

def classificar_horarios(sugestoes):
    """Classifica os horários disponíveis usando os pesos do AHP."""

    if not sugestoes:
        return []

    d = db()
    cfg = ler_config()

    # Calcula os pesos dos três critérios configurados
    resultado_ahp = calcular_ahp(
        cfg["c12"],
        cfg["c13"],
        cfg["c23"]
    )

    pesos = resultado_ahp["pesos"]

    peso_ociosidade = pesos["Redução do tempo ocioso"]
    peso_equilibrio = pesos["Equilíbrio da jornada"]
    peso_turno = pesos["Preferência por períodos do dia"]

    inicio_expediente = minutos_horario(cfg["hora_inicio"])
    fim_expediente = minutos_horario(cfg["hora_fim"])

    # Busca os atendimentos existentes na semana
    hoje = date.today()
    domingo = hoje + timedelta(days=6 - hoje.weekday())

    agendamentos = d.execute("""
        SELECT data, hora, horas
        FROM agendamentos
        WHERE data BETWEEN ? AND ?
        AND COALESCE(status, 'agendado') != 'cancelado'
        ORDER BY data, hora
    """, (hoje.isoformat(), domingo.isoformat())).fetchall()

    agenda = {}

    for ag in agendamentos:
        inicio = minutos_horario(ag["hora"])
        fim = inicio + round(float(ag["horas"] or 0) * 60)

        agenda.setdefault(ag["data"], []).append({
            "inicio": inicio,
            "fim": fim,
            "horas": float(ag["horas"] or 0)
        })

    avaliacoes = []

    for sugestao in sugestoes:
        data_sugestao = sugestao["data"]
        inicio = minutos_horario(sugestao["hora"])
        fim = minutos_horario(sugestao["fim"])

        atendimentos = agenda.get(data_sugestao, [])

        # Identifica o atendimento anterior e o próximo
        anteriores = [
            a for a in atendimentos if a["fim"] <= inicio
        ]

        posteriores = [
            a for a in atendimentos if a["inicio"] >= fim
        ]

        fim_anterior = (
            max(a["fim"] for a in anteriores)
            if anteriores else inicio_expediente
        )

        inicio_posterior = (
            min(a["inicio"] for a in posteriores)
            if posteriores else fim_expediente
        )

        intervalo_antes = max(0, inicio - fim_anterior)
        intervalo_depois = max(0, inicio_posterior - fim)

        # Maior intervalo ocioso próximo ao encaixe
        maior_intervalo = max(
            intervalo_antes,
            intervalo_depois
        )

        # Carga de trabalho já existente no dia
        carga_dia = sum(a["horas"] for a in atendimentos)

        # Verifica o turno preferido
        limite_turno = (
            minutos_horario(cfg["almoco_inicio"])
            if cfg["almoco_ativo"] == "1"
            else 12 * 60
        )

        turno = "manha" if inicio < limite_turno else "tarde"

        if cfg["turno_preferido"] == "ambos":
            nota_turno = 1
        elif turno == cfg["turno_preferido"]:
            nota_turno = 1
        else:
            nota_turno = 0

        avaliacoes.append({
            **sugestao,
            "maior_intervalo": maior_intervalo,
            "carga_dia": carga_dia,
            "nota_turno": nota_turno
        })

    # Normaliza critérios em uma escala de 0 a 1.
    # Quanto menor o valor original, melhor a avaliação.
    def normalizar_menor(valores):
        menor = min(valores)
        maior = max(valores)

        if maior == menor:
            return [1.0] * len(valores)

        return [
            (maior - valor) / (maior - menor)
            for valor in valores
        ]

    notas_ociosidade = normalizar_menor([
        a["maior_intervalo"] for a in avaliacoes
    ])

    notas_equilibrio = normalizar_menor([
        a["carga_dia"] for a in avaliacoes
    ])

    # Combina as notas com os pesos AHP
    for i, avaliacao in enumerate(avaliacoes):

        nota_final = (
            notas_ociosidade[i] * peso_ociosidade
            + notas_equilibrio[i] * peso_equilibrio
            + avaliacao["nota_turno"] * peso_turno
        )

        avaliacao["criterios"] = {
            "ociosidade": round(notas_ociosidade[i], 2),
            "equilibrio": round(notas_equilibrio[i], 2),
            "turno": round(avaliacao["nota_turno"], 2)
        }

        avaliacao["pontuacao"] = round(nota_final, 2)

    # Ordena da maior para a menor pontuação
    avaliacoes.sort(
        key=lambda a: (-a["pontuacao"], a["data"], a["hora"])
    )

    # Retorna as três melhores opções
    return avaliacoes[:3]

@app.route("/configuracoes", methods=["GET", "POST"])
def configuracoes():
    d = db()

    if request.method == "POST":
        f = request.form

        hora_inicio = f.get("hora_inicio", "")
        hora_fim = f.get("hora_fim", "")
        almoco_ativo = "1" if f.get("almoco_ativo") == "1" else "0"
        almoco_inicio = f.get("almoco_inicio", "")
        almoco_fim = f.get("almoco_fim", "")

        # Recebe os dias enviados pelo HTML
        dias_selecionados = [
            dia for dia in DIAS_CONFIG
            if dia in f.getlist("dias_funcionamento")
        ]

        # Recebe o turno preferido
        turno_preferido = f.get("turno_preferido", "ambos")

        try:
            inicio = datetime.strptime(hora_inicio, "%H:%M")
            fim = datetime.strptime(hora_fim, "%H:%M")

            if fim <= inicio:
                raise ValueError("O encerramento deve ser depois do início.")

            if not dias_selecionados:
                raise ValueError("Selecione pelo menos um dia de atendimento.")

            if almoco_ativo == "1":
                almoco_i = datetime.strptime(almoco_inicio, "%H:%M")
                almoco_f = datetime.strptime(almoco_fim, "%H:%M")

                if almoco_f <= almoco_i:
                    raise ValueError("O fim do almoço deve ser depois do início.")

                if almoco_i < inicio or almoco_f > fim:
                    raise ValueError(
                        "O intervalo de almoço deve ficar dentro do expediente."
                    )

            if turno_preferido not in ("manha", "tarde", "ambos"):
                raise ValueError("Selecione uma preferência de turno válida.")

            c12 = f.get("c12", "1")
            c13 = f.get("c13", "1")
            c23 = f.get("c23", "1")

            permitidos = {item[0] for item in ESCALA_AHP}

            if not {c12, c13, c23}.issubset(permitidos):
                raise ValueError("Valor de comparação AHP inválido.")

            dados = {
                "hora_inicio": hora_inicio,
                "hora_fim": hora_fim,
                "almoco_ativo": almoco_ativo,
                "almoco_inicio": almoco_inicio,
                "almoco_fim": almoco_fim,
                "dias_funcionamento": json.dumps(
                    dias_selecionados, ensure_ascii=False
                ),
                "c12": c12,
                "c13": c13,
                "c23": c23,
                "turno_preferido": turno_preferido,
            }

            for chave, valor in dados.items():
                d.execute(
                    """
                    INSERT INTO config(chave, valor)
                    VALUES(?, ?)
                    ON CONFLICT(chave)
                    DO UPDATE SET valor=excluded.valor
                    """,
                    (chave, valor)
                )

            d.commit()
            flash("Configurações salvas.")

        except ValueError as erro:
            flash(str(erro) or "Verifique os horários informados.")

    cfg = ler_config()

    try:
        resultado = calcular_ahp(
            cfg["c12"],
            cfg["c13"],
            cfg["c23"]
        )

    except (ValueError, ZeroDivisionError) as erro:
        flash(f"Não foi possível calcular o AHP: {erro}")
        resultado = {
            "pesos": {},
            "consistencia": None
        }

    return render_template(
        "configuracoes.html",
        cfg=cfg,
        dias=DIAS_CONFIG,
        escala=ESCALA_AHP,
        resultado=resultado
    )

# ---------- AGENDAR ----------

@app.route("/agendar", methods=["GET", "POST"])
def agendar():
    d = db()

    if request.method == "POST":
        f = request.form

        servico_id = f.get("servico_id", type=int)
        data_escolhida = f.get("data")
        hora_escolhida = f.get("hora")

        # Verifica se o procedimento continua ativo
        servico = d.execute(
            "SELECT * FROM servicos WHERE id=? AND ativo=1",
            (servico_id,)
        ).fetchone() if servico_id else None

        if not servico:
            flash("Selecione um procedimento válido.")
            return redirect(url_for("agendar"))

        # Atualiza as sugestões antes de confirmar
        sugestoes = classificar_horarios(
            buscar_horarios_disponiveis(servico_id)
        )

        horario_valido = any(
            s["data"] == data_escolhida
            and s["hora"] == hora_escolhida
            for s in sugestoes
        )

        if not horario_valido:
            flash("Esse horário não está mais entre as sugestões disponíveis. Escolha outra opção.")
            return redirect(url_for("agendar", servico=servico_id))

        nome = f.get("nome", "").strip()
        contato = f.get("contato", "").strip()

        if not nome or not contato:
            flash("Preencha o nome e o contato da cliente.")
            return redirect(url_for("agendar", servico=servico_id))

        cli = d.execute(
            "SELECT id FROM clientes WHERE contato=?",
            (contato,)
        ).fetchone()

        if cli:
            cid = cli["id"]
            d.execute(
                "UPDATE clientes SET nome=? WHERE id=?",
                (nome, cid)
            )
        else:
            cid = d.execute(
                "INSERT INTO clientes(nome,contato) VALUES(?,?)",
                (nome, contato)
            ).lastrowid

        d.execute("""
            INSERT INTO agendamentos(
                cliente_id, servico_id, data, hora,
                preco, custo, horas, obs
            )
            VALUES(?,?,?,?,?,?,?,?)
        """, (
            cid,
            servico["id"],
            data_escolhida,
            hora_escolhida,
            servico["preco"],
            servico["custo"],
            servico["horas"],
            f.get("obs")
        ))

        d.commit()
        flash("Agendamento salvo com sucesso!")
        return redirect(url_for("inicio"))

    # Carrega clientes e serviços
    clientes = [
        dict(r) for r in d.execute(
            "SELECT * FROM clientes ORDER BY nome"
        )
    ]

    pre = d.execute(
        "SELECT * FROM clientes WHERE id=?",
        (request.args.get("cliente"),)
    ).fetchone()

    servicos = d.execute(
        "SELECT * FROM servicos WHERE ativo=1 ORDER BY nome"
    ).fetchall()

    # Procedimento selecionado
    servico_id = request.args.get("servico", type=int)

    # Busca e classifica as sugestões
    sugestoes = []

    if servico_id:
        sugestoes = classificar_horarios(
            buscar_horarios_disponiveis(servico_id)
        )

    return render_template(
        "agendar.html",
        clientes=clientes,
        cj=json.dumps(clientes),
        pre=pre,
        pre_serv=servico_id,
        hoje=date.today().isoformat(),
        servicos=servicos,
        sugestoes=sugestoes
    )

# ---------- FINANÇAS ----------
def periodo():
    p, h = request.args.get("p", "mes"), date.today()
    if p == "semana": ini = h - timedelta(days=h.weekday()); fim_ = ini + timedelta(days=6)
    elif p == "ano": ini, fim_ = date(h.year, 1, 1), date(h.year, 12, 31)
    elif p == "custom":
        try: ini, fim_ = date.fromisoformat(request.args["ini"]), date.fromisoformat(request.args["fim"])
        except Exception: ini, fim_ = h.replace(day=1), h
    else:
        p = "mes"; ini = h.replace(day=1)
        fim_ = (ini.replace(day=28) + timedelta(days=4)).replace(day=1) - timedelta(days=1)
    return p, ini.isoformat(), fim_.isoformat()

def resumo(ini, fim_):
    d = db()
    r = d.execute("SELECT COALESCE(SUM(preco),0) rec, COALESCE(SUM(custo),0) cus, COUNT(*) n FROM agendamentos WHERE status='concluido' AND data BETWEEN ? AND ?", (ini, fim_)).fetchone()
    desp = d.execute("SELECT COALESCE(SUM(valor),0) FROM despesas WHERE data BETWEEN ? AND ?", (ini, fim_)).fetchone()[0]
    lucro = r["rec"] - r["cus"] - desp
    rank = d.execute("""SELECT s.nome, COUNT(a.id) qtd, COALESCE(SUM(a.preco),0) total FROM servicos s
        LEFT JOIN agendamentos a ON a.servico_id=s.id AND a.status='concluido' AND a.data BETWEEN ? AND ?
        WHERE s.ativo=1 GROUP BY s.id ORDER BY qtd DESC, s.nome""", (ini, fim_)).fetchall()
    return dict(rec=r["rec"], cus=r["cus"], n=r["n"], desp=desp, lucro=lucro,
                rank=rank, max=max([x["qtd"] for x in rank] + [1]))

def meta_salario():
    row = db().execute("SELECT valor FROM config WHERE chave='meta_salario'").fetchone()
    try: return float(row[0])
    except Exception: return 1800.0

@app.route("/financas")
def financas():
    p, ini, fim_ = periodo()
    h = date.today()
    mini = h.replace(day=1)
    mfim = (mini.replace(day=28) + timedelta(days=4)).replace(day=1) - timedelta(days=1)
    lucro_mes = resumo(mini.isoformat(), mfim.isoformat())["lucro"]
    meta = meta_salario()
    return render_template("financas.html", p=p, ini=ini, fim=fim_, r=resumo(ini, fim_), meta=meta,
                           lucro_mes=lucro_mes, falta=max(meta - lucro_mes, 0), acima=max(lucro_mes - meta, 0),
                           progresso=min(max(lucro_mes, 0) / meta * 100, 100) if meta > 0 else 0)

@app.post("/financas/meta")
def meta_salvar():
    try:
        v = float((request.form.get("meta") or "").replace(",", "."))
        if v <= 0: raise ValueError
    except ValueError:
        flash("Informe um valor de meta maior que zero.")
        return redirect(url_for("financas"))
    db().execute("INSERT INTO config(chave,valor) VALUES('meta_salario',?) ON CONFLICT(chave) DO UPDATE SET valor=excluded.valor", (str(v),))
    db().commit(); flash("Meta de salário atualizada.")
    return redirect(url_for("financas"))

@app.route("/caixa")
def caixa():  # tela unificada com Finanças; mantém links antigos funcionando
    return redirect(url_for("financas"))

# ---------- GASTOS ----------
CATEGORIAS = ["Estoque de produtos", "Energia", "Água", "Café e lanche", "Outros"]

@app.route("/gastos", methods=["GET", "POST"])
def gastos():
    d = db()
    if request.method == "POST":
        f = request.form
        if f.get("acao") == "apagar":
            d.execute("DELETE FROM despesas WHERE id=?", (f["id"],)); d.commit(); flash("Gasto removido.")
        else:
            try:
                valor = float((f.get("valor") or "").replace(",", "."))
                if valor <= 0: raise ValueError
            except ValueError:
                flash("Informe um valor maior que zero.")
                return redirect(url_for("gastos"))
            cat = f.get("categoria") if f.get("categoria") in CATEGORIAS else "Outros"
            d.execute("INSERT INTO despesas(data,descricao,valor,categoria) VALUES(?,?,?,?)",
                      (f["data"], (f.get("descricao") or "").strip(), valor, cat))
            d.commit(); flash("Gasto adicionado.")
        return redirect(request.referrer or url_for("gastos"))
    p, ini, fim_ = periodo()
    lista = d.execute("SELECT *, COALESCE(categoria,'Outros') cat FROM despesas WHERE data BETWEEN ? AND ? ORDER BY data DESC, id DESC", (ini, fim_)).fetchall()
    tot = sum(x["valor"] for x in lista)
    estoque = sum(x["valor"] for x in lista if x["cat"] == "Estoque de produtos")
    return render_template("gastos.html", p=p, ini=ini, fim=fim_, lista=lista, total=tot, estoque=estoque,
                           diversos=tot - estoque, categorias=CATEGORIAS, hoje=date.today().isoformat())

init_db()
if __name__ == "__main__":
    app.run(host="0.0.0.0", port=5000, debug=True)
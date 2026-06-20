from core.imports import *
from core.userAuth import *
from core.decorators import *
from flask import jsonify
from datetime import datetime
from collections import defaultdict
import calendar

admin_bp = Blueprint('admin', __name__, template_folder='templates', static_folder='static')

@admin_bp.route('/homeAdmin')
@login_required
@admin_required
def homeAdmin():
    return render_template('homeAdmin.html', current_user=current_user.nome)

@admin_bp.route('/cadastrar')
@login_required
@admin_required
def cadastrar():
    return render_template('cadastrar_func.html')  

@admin_bp.route('/cadastrar_funcionario', methods=['POST'])
@login_required
@admin_required
def cadastrar_funcionario():
    if request.method == 'POST':
        nome = request.form['nome']
        cpf = request.form['cpf']
        cargo = request.form['cargo']
        senha = request.form['senha']
        data = request.form.get('data_contratacao')
        senha_hash = generate_password_hash(senha)

        if not validar_cpf(cpf):
            erro = "CPF inválido. Verifique e tente novamente."
            return render_template('cadastrar_func.html', erro=erro, nome=nome, cpf=cpf, cargo=cargo)

        try:
            add_funcionario(nome, cpf, cargo, senha_hash, data)
            return redirect(url_for('admin.homeAdmin'))
        except Exception as e:
            erro = f"Erro ao cadastrar funcionário: {e}"
            return render_template('cadastrar_func.html', erro=erro)

@admin_bp.route('/excluir')
@login_required
@admin_required
def excluir():
    return render_template('excluir_func.html')

@admin_bp.route('/excluir_funcionario', methods=['POST'])
@login_required
@admin_required
def excluir_funcionario():
    id = request.form['id']
    
    conn = get_some_connection('funcionario')
    cursor = conn.cursor()
    cursor.execute('UPDATE funcionario SET ativo = 0 WHERE id = ?', (id,))
    conn.commit()
    conn.close()
    return redirect(url_for('admin.homeAdmin'))

@admin_bp.route('/listar')
@login_required
@admin_required
def listar():
    conn = get_some_connection('funcionario')
    cursor = conn.cursor()
    cursor.execute('SELECT * FROM funcionario WHERE ativo = 1')
    funcionarios = cursor.fetchall()
    conn.close()

    return render_template('listar_funcionario.html', funcionarios=funcionarios)

@admin_bp.route('/cadastroProdutos')
@login_required
@admin_required
def cadastroProdutos():
    return render_template('cadastrarProduto.html')

@admin_bp.route('/cadastrar_produto', methods=['POST'])
@login_required
@admin_required
def cadastrar_produto():
    print("FORM:", dict(request.form), flush=True)
    nome = request.form['nome']
    icone = request.form['icone']
    valor = request.form['valor']

    try:
        addProduto(nome, icone, valor)
        return redirect(url_for('admin.homeAdmin'))
    except Exception as e:
        erro = f"Erro ao cadastrar produto: {e}"
        return render_template('cadastrarProduto.html', erro=erro, nome=nome, icone=icone, valor=valor)

@admin_bp.route('/demitirFuncionario', methods=['POST'])
@login_required
@admin_required
def demitirFuncionario():
    func_id = request.form.get('id')
    if func_id:
        conn = get_some_connection('funcionario')
        cursor = conn.cursor()
        cursor.execute('UPDATE funcionario SET ativo = 0 WHERE id = ?', (func_id,))
        conn.commit()
        conn.close()
    return redirect(url_for('admin.listar'))

@admin_bp.route('/verPedidos')
@login_required
@admin_required
def verPedidos():
    # Ler todos os pedidos
    pedidos_raw = executar_sql("SELECT * FROM pedidos ORDER BY id DESC")
    if isinstance(pedidos_raw, dict) and 'erro' in pedidos_raw:
        pedidos_raw = []

    # Popular os itens
    for pedido in pedidos_raw:
        itens = executar_sql("SELECT * FROM pedido_itens WHERE pedido_id = ?", (pedido['id'],))
        if isinstance(itens, dict) and 'erro' in itens:
            itens = []
        pedido['itens'] = itens

    # Parâmetros de filtro
    data_inicio = request.args.get('data_inicio', '')
    data_fim = request.args.get('data_fim', '')
    status = request.args.get('status', 'todos')
    operador_filtro = request.args.get('operador', 'todos')

    pedidos = []
    from datetime import datetime

    def parse_data(d_str):
        try:
            return datetime.strptime(d_str, '%d/%m/%Y').date()
        except:
            return None

    dt_ini = parse_data(data_inicio) if data_inicio else None
    dt_fim = parse_data(data_fim) if data_fim else None

    operadores = set()

    for p in pedidos_raw:
        operadores.add(p['operador'])
        
        if status != 'todos' and p['status'] != status:
            continue
            
        if operador_filtro != 'todos' and p['operador'] != operador_filtro:
            continue
            
        dt_ped = parse_data(p['data'])
        if dt_ped:
            if dt_ini and dt_ped < dt_ini:
                continue
            if dt_fim and dt_ped > dt_fim:
                continue

        pedidos.append(p)

    return render_template('ver_pedidos.html', 
                           pedidos=pedidos, 
                           operadores=sorted(list(operadores)),
                           filtros={
                               'data_inicio': data_inicio,
                               'data_fim': data_fim,
                               'status': status,
                               'operador': operador_filtro
                           })

# ======================== DASHBOARD ========================
@admin_bp.route('/dashboard')
@login_required
@admin_required
def dashboard():
    # Buscar operadores e anos disponíveis para os selects de filtro
    pedidos_raw = executar_sql("SELECT DISTINCT operador FROM pedidos")
    operadores = []
    if isinstance(pedidos_raw, list):
        operadores = sorted(set(p['operador'] for p in pedidos_raw))

    anos_raw = executar_sql("SELECT DISTINCT data FROM pedidos")
    anos = set()
    if isinstance(anos_raw, list):
        for p in anos_raw:
            try:
                dt = datetime.strptime(p['data'], '%d/%m/%Y')
                anos.add(dt.year)
            except:
                pass
    anos = sorted(anos, reverse=True)

    return render_template('dashboard.html', operadores=operadores, anos=anos)


@admin_bp.route('/api/dashboard-data')
@login_required
@admin_required
def dashboard_data():
    """API JSON que retorna dados agregados para os gráficos do dashboard."""

    # Ler filtros da query string
    data_inicio = request.args.get('data_inicio', '')
    data_fim = request.args.get('data_fim', '')
    ano = request.args.get('ano', '')
    mes = request.args.get('mes', '')
    status_filtro = request.args.get('status', 'todos')
    operador_filtro = request.args.get('operador', 'todos')

    # Buscar todos os pedidos
    pedidos_raw = executar_sql("SELECT * FROM pedidos ORDER BY id")
    if isinstance(pedidos_raw, dict) and 'erro' in pedidos_raw:
        pedidos_raw = []

    def parse_data(d_str):
        try:
            return datetime.strptime(d_str, '%d/%m/%Y')
        except:
            return None

    dt_ini = parse_data(data_inicio) if data_inicio else None
    dt_fim = parse_data(data_fim) if data_fim else None

    # Filtrar pedidos
    pedidos = []
    for p in pedidos_raw:
        # Filtro de status
        if status_filtro != 'todos' and p['status'] != status_filtro:
            continue
        # Filtro de operador
        if operador_filtro != 'todos' and p['operador'] != operador_filtro:
            continue

        dt_ped = parse_data(p['data'])
        if dt_ped:
            # Filtro de período
            if dt_ini and dt_ped < dt_ini:
                continue
            if dt_fim and dt_ped > dt_fim:
                continue
            # Filtro de ano
            if ano and str(dt_ped.year) != str(ano):
                continue
            # Filtro de mês
            if mes and str(dt_ped.month) != str(mes):
                continue

        pedidos.append(dict(p))

    # ========== Agregar dados ==========

    MESES_PT = ['Jan', 'Fev', 'Mar', 'Abr', 'Mai', 'Jun',
                'Jul', 'Ago', 'Set', 'Out', 'Nov', 'Dez']
    DIAS_PT = ['Segunda', 'Terça', 'Quarta', 'Quinta', 'Sexta', 'Sábado', 'Domingo']

    # 1) Faturamento e quantidade por mês
    fat_mes = defaultdict(float)
    qtd_mes = defaultdict(int)
    # 2) Faturamento e quantidade por dia da semana
    fat_dia = defaultdict(float)
    qtd_dia = defaultdict(int)
    # 3) Por operador
    fat_operador = defaultdict(float)
    # Totais gerais
    total_geral = 0.0
    total_pedidos = 0

    for p in pedidos:
        dt = parse_data(p['data'])
        total = float(p['total']) if p['total'] else 0

        total_geral += total
        total_pedidos += 1

        if dt:
            chave_mes = f"{dt.year}-{dt.month:02d}"
            fat_mes[chave_mes] += total
            qtd_mes[chave_mes] += 1

            dia_semana = dt.weekday()  # 0=Monday
            fat_dia[dia_semana] += total
            qtd_dia[dia_semana] += 1

        fat_operador[p['operador']] += total

    # Ordenar meses cronologicamente
    meses_ordenados = sorted(fat_mes.keys())
    meses_labels = []
    for m in meses_ordenados:
        partes = m.split('-')
        idx_mes = int(partes[1]) - 1
        meses_labels.append(f"{MESES_PT[idx_mes]}/{partes[0]}")

    fat_mes_vals = [round(fat_mes[m], 2) for m in meses_ordenados]
    qtd_mes_vals = [qtd_mes[m] for m in meses_ordenados]

    # Dia da semana (0-6)
    fat_dia_vals = [round(fat_dia.get(i, 0), 2) for i in range(7)]
    qtd_dia_vals = [qtd_dia.get(i, 0) for i in range(7)]
    ticket_dia_vals = []
    for i in range(7):
        if qtd_dia.get(i, 0) > 0:
            ticket_dia_vals.append(round(fat_dia.get(i, 0) / qtd_dia[i], 2))
        else:
            ticket_dia_vals.append(0)

    # Media por dia da semana
    media_dia_vals = fat_dia_vals  # já é a soma; podemos dividir por número de semanas

    # Operadores
    ops_ordenados = sorted(fat_operador.keys())
    fat_op_vals = [round(fat_operador[op], 2) for op in ops_ordenados]

    # 4) Produtos mais vendidos
    produtos_count = defaultdict(int)
    produtos_receita = defaultdict(float)
    pedido_ids = [p['id'] for p in pedidos]

    if pedido_ids:
        # Buscar itens apenas dos pedidos filtrados
        placeholders = ','.join(['?'] * len(pedido_ids))
        itens = executar_sql(
            f"SELECT produto_nome, quantidade, subtotal FROM pedido_itens WHERE pedido_id IN ({placeholders})",
            tuple(pedido_ids)
        )
        if isinstance(itens, list):
            for item in itens:
                produtos_count[item['produto_nome']] += item['quantidade']
                produtos_receita[item['produto_nome']] += float(item['subtotal'])

    # Top 10 produtos
    top_produtos = sorted(produtos_count.items(), key=lambda x: x[1], reverse=True)[:10]
    prod_labels = [p[0] for p in top_produtos]
    prod_vals = [p[1] for p in top_produtos]
    prod_receita = [round(produtos_receita[p[0]], 2) for p in top_produtos]

    # Ticket médio geral
    ticket_medio = round(total_geral / total_pedidos, 2) if total_pedidos > 0 else 0

    # Melhor dia da semana
    melhor_dia_idx = max(range(7), key=lambda i: fat_dia.get(i, 0)) if fat_dia else 0
    melhor_dia = DIAS_PT[melhor_dia_idx] if fat_dia else '-'

    return jsonify({
        'resumo': {
            'total_faturado': round(total_geral, 2),
            'total_pedidos': total_pedidos,
            'ticket_medio': ticket_medio,
            'melhor_dia': melhor_dia
        },
        'faturamento_mes': {
            'labels': meses_labels,
            'valores': fat_mes_vals
        },
        'quantidade_mes': {
            'labels': meses_labels,
            'valores': qtd_mes_vals
        },
        'faturamento_dia_semana': {
            'labels': DIAS_PT,
            'valores': fat_dia_vals
        },
        'ticket_dia_semana': {
            'labels': DIAS_PT,
            'valores': ticket_dia_vals
        },
        'top_produtos': {
            'labels': prod_labels,
            'valores': prod_vals,
            'receita': prod_receita
        },
        'faturamento_operador': {
            'labels': ops_ordenados,
            'valores': fat_op_vals
        }
    })
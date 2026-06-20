from core.imports import *
from core.userAuth import Funcionario
from core.decorators import operador_required
from database.db import *
from datetime import datetime
from flask import jsonify


operator_bp = Blueprint('operator', __name__, template_folder='templates', static_folder='static')

@operator_bp.route('/homeOperator')
@login_required
@operador_required
def homeOperator():
    produtos = executar_sql('SELECT * FROM produto WHERE ativo = 1 ORDER BY nome ASC')
    if isinstance(produtos, dict) and 'erro' in produtos:
        produtos = []

    # Carregar pedidos confirmados (pendentes) para exibir na terceira coluna
    pedidos_confirmados = executar_sql(
        "SELECT * FROM pedidos WHERE status = 'confirmado' ORDER BY id DESC"
    )
    if isinstance(pedidos_confirmados, dict) and 'erro' in pedidos_confirmados:
        pedidos_confirmados = []

    # Carregar itens de cada pedido
    for pedido in pedidos_confirmados:
        itens = executar_sql(
            "SELECT * FROM pedido_itens WHERE pedido_id = ?", (pedido['id'],)
        )
        if isinstance(itens, dict) and 'erro' in itens:
            itens = []
        pedido['itens'] = itens

    return render_template('homeOperator.html', produtos=produtos, pedidos_confirmados=pedidos_confirmados, user_nome=current_user.nome, user_cargo=current_user.cargo)

@operator_bp.route('/salvarPedido', methods=['POST'])
@login_required
def salvarPedido():
    dados = request.get_json()
    if not dados or not dados.get('itens'):
        return jsonify({'erro': 'Pedido vazio'}), 400

    agora = datetime.now()
    operador = current_user.nome
    data_str = agora.strftime('%d/%m/%Y')
    hora_str = agora.strftime('%H:%M:%S')
    observacao = dados.get('observacao', '').strip()
    itens = dados['itens']

    total = sum(float(item['valorUnit']) * int(item['qtd']) for item in itens)

    # Inserir pedido
    conn = get_connection()
    cursor = conn.cursor()
    cursor.execute('''
        INSERT INTO pedidos (operador, data, hora, total, observacao, status)
        VALUES (?, ?, ?, ?, ?, 'confirmado')
    ''', (operador, data_str, hora_str, total, observacao))
    pedido_id = cursor.lastrowid

    # Inserir itens do pedido
    for item in itens:
        subtotal = float(item['valorUnit']) * int(item['qtd'])
        cursor.execute('''
            INSERT INTO pedido_itens (pedido_id, produto_id, produto_nome, quantidade, valor_unitario, subtotal)
            VALUES (?, ?, ?, ?, ?, ?)
        ''', (pedido_id, item.get('id'), item['nome'], int(item['qtd']), float(item['valorUnit']), subtotal))

    conn.commit()
    conn.close()

    # Retornar dados para exibição no frontend
    itens_resposta = []
    for item in itens:
        subtotal = float(item['valorUnit']) * int(item['qtd'])
        itens_resposta.append({
            'nome': item['nome'],
            'qtd': int(item['qtd']),
            'valorUnit': float(item['valorUnit']),
            'subtotal': subtotal
        })

    return jsonify({
        'sucesso': True,
        'pedido': {
            'id': pedido_id,
            'operador': operador,
            'data': data_str,
            'hora': hora_str,
            'total': total,
            'observacao': observacao,
            'itens': itens_resposta
        }
    })

@operator_bp.route('/cancelarPedidoConfirmado', methods=['POST'])
@login_required
def cancelarPedidoConfirmado():
    dados = request.get_json()
    pedido_id = dados.get('pedido_id')
    motivo = dados.get('motivo', '').strip()

    if not pedido_id or not motivo:
        return jsonify({'erro': 'Pedido e motivo são obrigatórios'}), 400

    executar_sql(
        "UPDATE pedidos SET status = 'cancelado', motivo_cancelamento = ? WHERE id = ? AND status = 'confirmado'",
        (motivo, pedido_id)
    )
    return jsonify({'sucesso': True})

@operator_bp.route('/finalizarPedido', methods=['POST'])
@login_required
def finalizarPedido():
    dados = request.get_json()
    pedido_id = dados.get('pedido_id')

    if not pedido_id:
        return jsonify({'erro': 'Pedido não informado'}), 400

    executar_sql(
        "UPDATE pedidos SET status = 'finalizado' WHERE id = ? AND status = 'confirmado'",
        (pedido_id,)
    )
    return jsonify({'sucesso': True})

@operator_bp.route('/registrarSangria', methods=['POST'])
@login_required
def registrarSangria():
    valorSangria = request.form.get('valor')
    motivo       = request.form.get('motivo')
    usuario      = current_user.nome
    data         = datetime.today().strftime('%Y-%m-%d %H:%M:%S')
    executar_sql('INSERT INTO sangrias (valor, motivo, usuario, data) VALUES (?, ?, ?, ?)',
                (valorSangria, motivo, usuario, data))
    return redirect(url_for('operator.homeOperator'))

@operator_bp.route('/cadastrarProduto', methods=['GET', 'POST'])
@login_required
def cadastrarProduto():
    if request.method == 'POST':
        nome  = request.form['nome']
        icone = request.form['icone']
        valor = request.form['valor']
        try:
            addProduto(nome, icone, valor)
            flash('Produto cadastrado com sucesso!')
            return redirect(url_for('operator.cadastrarProduto'))
        except Exception as e:
            erro = f"Erro ao cadastrar produto: {e}"
            return render_template('cadastrarProduto.html', erro=erro, nome=nome, icone=icone, valor=valor, produtos=[])

    produtos = executar_sql('SELECT * FROM produto ORDER BY id DESC')
    if isinstance(produtos, dict) and 'erro' in produtos:
        produtos = []
    return render_template('cadastrarProduto.html', produtos=produtos)

@operator_bp.route('/toggleProduto', methods=['POST'])
@login_required
def toggleProdutoRoute():
    produto_id = request.form.get('id')
    toggleProduto(produto_id)
    return redirect(url_for('operator.cadastrarProduto'))

@operator_bp.route('/deletarProduto', methods=['POST'])
@login_required
def deletarProdutoRoute():
    produto_id = request.form.get('id')
    deleteProduto(produto_id)
    flash('Produto removido.')
    return redirect(url_for('operator.cadastrarProduto'))
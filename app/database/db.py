from core.imports import *
import sqlite3
from datetime import date
from werkzeug.security import generate_password_hash

import os

# Caminho do seu banco principal (dinâmico e compatível com qualquer computador)
DB_PATH = os.path.join(os.path.dirname(os.path.abspath(__file__)), "schema.db")


# -----------------------------
# CONEXÃO GENÉRICA
# -----------------------------
def get_connection(db_path: str = DB_PATH):
    """
    Abre uma conexão com o banco principal (schema.db por padrão).
    Configura row_factory para retornar sqlite3.Row (acesso por nome de coluna).
    """
    conn = sqlite3.connect(db_path, timeout=10)
    conn.row_factory = sqlite3.Row
    return conn


def get_some_connection(table_name: str = 'funcionario', db_path: str = DB_PATH):
    """
    Abre a conexão com o banco e verifica se a tabela informada existe.
    Retorna a conexão aberta se a tabela existir, senão levanta erro.
    """
    conn = get_connection(db_path)
    cursor = conn.cursor()

    # Usa parâmetro para evitar SQL injection
    cursor.execute("""
        SELECT name
        FROM sqlite_master
        WHERE type = 'table' AND name = ?;
    """, (table_name,))

    row = cursor.fetchone()

    if not row:
        conn.close()
        raise RuntimeError(f"Tabela '{table_name}' não encontrada no banco '{db_path}'.")

    return conn  # lembre de fechar depois de usar: conn.close()


# -----------------------------
# TABELA FUNCIONARIO
# -----------------------------
def db_init_funcionario():
    """
    Cria a tabela 'funcionario' no schema.db, se ainda não existir.
    """
    with get_connection() as conn:
        cursor = conn.cursor()
        cursor.execute('''
            CREATE TABLE IF NOT EXISTS funcionario (
                id               INTEGER PRIMARY KEY AUTOINCREMENT,
                nome             TEXT NOT NULL,
                cpf              TEXT NOT NULL UNIQUE,
                cargo            TEXT NOT NULL,
                senha_hash       TEXT NOT NULL,
                data_contratacao DATE NOT NULL,
                ativo            INTEGER
            )
        ''')
        conn.commit()


def add_funcionario(nome, cpf: int, cargo, senha_hash, data_contratacao=None, ativo=1):
    """
    Insere um novo funcionário na tabela 'funcionario'.
    """
    if data_contratacao is None:
        data_contratacao = date.today().isoformat()  # YYYY-MM-DD

    # senha_hash = generate_password_hash(senha_hash)  # já deve vir hash da senha
    conn = get_connection()
    cursor = conn.cursor()
    cursor.execute('''
        INSERT INTO funcionario (nome, cpf, cargo, senha_hash, data_contratacao, ativo)
        VALUES (?, ?, ?, ?, ?, ?)
    ''', (nome, cpf, cargo, senha_hash, data_contratacao, ativo))
    conn.commit()
    conn.close()
    
# -----------------------------
# TABELA PRODUTO
# -----------------------------
def db_init_produto():
    """
    Cria a tabela 'produto' no schema.db, se ainda não existir.
    Adiciona coluna 'ativo' caso a tabela já exista sem ela.
    """
    with get_connection() as conn:
        cursor = conn.cursor()
        cursor.execute('''
            CREATE TABLE IF NOT EXISTS produto (
                id     INTEGER PRIMARY KEY AUTOINCREMENT,
                nome   TEXT NOT NULL,
                icone  TEXT,
                valor  REAL NOT NULL,
                ativo  INTEGER NOT NULL DEFAULT 1
            )
        ''')
        conn.commit()

        # Migração: adiciona coluna 'ativo' se a tabela já existia sem ela
        cursor.execute("PRAGMA table_info(produto)")
        colunas = [col[1] for col in cursor.fetchall()]
        if 'ativo' not in colunas:
            cursor.execute("ALTER TABLE produto ADD COLUMN ativo INTEGER NOT NULL DEFAULT 1")
            conn.commit()


def addProduto(nome, icone, valor):
    conn = get_connection()
    cursor = conn.cursor()
    cursor.execute('''
        INSERT INTO produto (nome, icone, valor, ativo)
        VALUES (?, ?, ?, 1)
    ''', (nome, icone, valor))
    conn.commit()
    conn.close()


def toggleProduto(produto_id):
    """Alterna o campo ativo entre 0 e 1."""
    executar_sql('UPDATE produto SET ativo = CASE WHEN ativo = 1 THEN 0 ELSE 1 END WHERE id = ?', (produto_id,))


def deleteProduto(produto_id):
    """Remove o produto do banco."""
    executar_sql('DELETE FROM produto WHERE id = ?', (produto_id,))



# -----------------------------
# TABELA SANGRIAS
# -----------------------------
def db_init_sangria():
    """
    Cria a tabela 'sangrias' no schema.db, se ainda não existir.
    """
    with get_connection() as conn:
        cursor = conn.cursor()
        cursor.execute('''
            CREATE TABLE IF NOT EXISTS sangrias (
                id      INTEGER PRIMARY KEY AUTOINCREMENT,
                valor   REAL NOT NULL,
                motivo  TEXT,
                usuario TEXT,
                data    TEXT
            )
        ''')
        conn.commit()


# -----------------------------
# TABELA PEDIDOS
# -----------------------------
def db_init_pedido():
    """
    Cria as tabelas 'pedidos' e 'pedido_itens' no schema.db, se ainda não existirem.
    """
    with get_connection() as conn:
        cursor = conn.cursor()
        cursor.execute('''
            CREATE TABLE IF NOT EXISTS pedidos (
                id                    INTEGER PRIMARY KEY AUTOINCREMENT,
                operador              TEXT NOT NULL,
                data                  TEXT NOT NULL,
                hora                  TEXT NOT NULL,
                total                 REAL NOT NULL,
                observacao            TEXT,
                status                TEXT NOT NULL DEFAULT 'confirmado',
                motivo_cancelamento   TEXT
            )
        ''')
        cursor.execute('''
            CREATE TABLE IF NOT EXISTS pedido_itens (
                id              INTEGER PRIMARY KEY AUTOINCREMENT,
                pedido_id       INTEGER NOT NULL,
                produto_id      INTEGER,
                produto_nome    TEXT NOT NULL,
                quantidade      INTEGER NOT NULL,
                valor_unitario  REAL NOT NULL,
                subtotal        REAL NOT NULL,
                FOREIGN KEY (pedido_id) REFERENCES pedidos(id)
            )
        ''')
        conn.commit()

        # Migração: adiciona coluna 'motivo_cancelamento' se a tabela já existia sem ela
        cursor.execute("PRAGMA table_info(pedidos)")
        colunas = [col[1] for col in cursor.fetchall()]
        if 'motivo_cancelamento' not in colunas:
            cursor.execute("ALTER TABLE pedidos ADD COLUMN motivo_cancelamento TEXT")
            conn.commit()


# -----------------------------
# TABELA NOTES (anotações)
# -----------------------------
def db_init_note():
    """
    Cria a tabela 'notes' no schema.db, se ainda não existir.
    """
    with get_connection() as conn:
        cursor = conn.cursor()
        cursor.execute('''
            CREATE TABLE IF NOT EXISTS notes (
                id        INTEGER PRIMARY KEY AUTOINCREMENT,
                conteudo  TEXT NOT NULL,
                data_mod  TIMESTAMP NOT NULL DEFAULT CURRENT_TIMESTAMP,
                ativo     INTEGER NOT NULL DEFAULT 1
            )
        ''')
        conn.commit()


def addNote(conteudo, db_path: str = DB_PATH):
    conn = get_connection(db_path)
    try:
        cursor = conn.cursor()
        cursor.execute(
            "INSERT INTO notes (conteudo, data_mod, ativo) VALUES (?, CURRENT_TIMESTAMP, 1)",
            (conteudo,)
        )
        conn.commit()
        return cursor.lastrowid
    finally:
        conn.close()

# -----------------------------
# EXECUÇÃO GENÉRICA DE SQL
# -----------------------------
def executar_sql(comando, params=(), db_path: str = DB_PATH):
    """
    Executa qualquer comando SQL no banco informado (por padrão schema.db).
    - Se for SELECT, retorna lista de dicts.
    - Caso contrário, faz commit e retorna status e linhas afetadas.
    """
    try:
        conn = sqlite3.connect(db_path)
        conn.row_factory = sqlite3.Row
        cur = conn.cursor()
        cur.execute(comando, params)

        if comando.strip().lower().startswith("select"):
            rows = cur.fetchall()
            # retorna lista de dicts
            return [dict(r) for r in rows]
        else:
            conn.commit()
            return {'status': 'ok', 'linhas_afetadas': cur.rowcount}
    except sqlite3.Error as e:
        # logue o erro para depuração
        print("SQLite error:", e)
        return {'erro': str(e)}
    finally:
        conn.close()

# -----------------------------
# FUNÇÃO PARA INICIAR TUDO
# -----------------------------
def db_init_all():
    """
    Chama todas as funções de criação de tabela.
    Use isso quando subir a aplicação, por exemplo.
    """
    db_init_funcionario()
    db_init_note()
    db_init_produto()
    db_init_sangria()
    db_init_pedido()


# Exemplo rápido de uso quando rodar esse arquivo direto
if __name__ == "__main__":
    db_init_all()
    print("Tabelas criadas/validadas com sucesso em schema.db.")

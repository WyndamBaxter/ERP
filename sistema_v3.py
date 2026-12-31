import streamlit as st
import pandas as pd
from sqlalchemy import create_engine, text
import plotly.express as px
from datetime import datetime
from dateutil.relativedelta import relativedelta
import os

# --- Configuração da Página ---
st.set_page_config(page_title="Sistema Financeiro V4", layout="wide")

# ==========================================
# ⚙️ CONFIGURAÇÕES DE BANCO DE DADOS
# ==========================================
os.environ['PGPASSFILE'] = ".pgpass" 
os.environ['APPDATA'] = "."

DB_USER = os.getenv('DB_USER', 'seu_usuario')
DB_PASS = os.getenv('DB_PASS', 'sua_senha')
DB_HOST = os.getenv('DB_HOST', 'localhost')
DB_PORT = os.getenv('DB_PORT', '5432')
DB_NAME = os.getenv('DB_NAME', 'controle_financeiro')

DATABASE_URL = f"postgresql+pg8000://{DB_USER}:{DB_PASS}@{DB_HOST}:{DB_PORT}/{DB_NAME}"

engine = create_engine(DATABASE_URL)

# --- Inicialização do Schema ---
def init_db():
    try:
        with engine.connect() as conn:
            conn.execute(text('''CREATE TABLE IF NOT EXISTS contas (nome VARCHAR(50) PRIMARY KEY, saldo_inicial NUMERIC(10, 2) DEFAULT 0)'''))
            conn.execute(text('''CREATE TABLE IF NOT EXISTS cartoes (nome VARCHAR(50) PRIMARY KEY)'''))
            conn.execute(text('''CREATE TABLE IF NOT EXISTS categorias (nome VARCHAR(50) PRIMARY KEY, tipo_sugestao VARCHAR(20))'''))
            conn.execute(text('''CREATE TABLE IF NOT EXISTS transacoes (id SERIAL PRIMARY KEY, data DATE, descricao VARCHAR(255), obs TEXT, tipo VARCHAR(50), categoria VARCHAR(50), valor NUMERIC(10, 2), conta_origem VARCHAR(50), cartao_usado VARCHAR(50))'''))
            conn.commit()
    except Exception as e:
        st.error(f"Erro de Conexão: {e}")
        st.stop()

# --- Funções do Sistema ---
def add_transacao(data, descricao, obs, tipo, categoria, valor, conta, cartao, parcelas=1):
    with engine.connect() as conn:
        valor_parcela = valor
        for i in range(parcelas):
            data_atual = data + relativedelta(months=+i)
            desc_final = descricao if parcelas == 1 else f"{descricao} ({i+1}/{parcelas})"
            conn.execute(text("INSERT INTO transacoes (data, descricao, obs, tipo, categoria, valor, conta_origem, cartao_usado) VALUES (:data, :desc, :obs, :tipo, :cat, :val, :conta, :cartao)"), 
                {"data": data_atual, "desc": desc_final, "obs": obs, "tipo": tipo, "cat": categoria, "val": valor_parcela, "conta": conta, "cartao": cartao})
        conn.commit()

def get_table(table_name):
    try:
        return pd.read_sql(f"SELECT * FROM {table_name}", engine)
    except:
        return pd.DataFrame()

def add_simple(table, nome, col=None, val=None):
    with engine.connect() as conn:
        if col: conn.execute(text(f"INSERT INTO {table} (nome, {col}) VALUES (:n, :v)"), {"n": nome, "v": val})
        else: conn.execute(text(f"INSERT INTO {table} (nome) VALUES (:n)"), {"n": nome})
        conn.commit()

def delete_item(table, id_val, col='id'):
    with engine.connect() as conn:
        conn.execute(text(f"DELETE FROM {table} WHERE {col} = :v"), {"v": id_val})
        conn.commit()

# Inicializa Banco
init_db()

# ==========================================
# 📱 INTERFACE E NAVEGAÇÃO
# ==========================================
st.sidebar.title("Menu")
menu = st.sidebar.radio("Navegação", ["Dashboard", "Lançar", "Faturas", "Extrato", "Cadastros"])

# Carrega dados globais
df_contas = get_table('contas')
df_cartoes = get_table('cartoes')
df_cats = get_table('categorias')

# ==========================================
# 1. ABA CADASTROS
# ==========================================
if menu == "Cadastros":
    st.header("Cadastros")
    c1, c2, c3 = st.columns(3)
    
    with c1:
        st.subheader("Contas Bancárias")
        with st.form("f1"):
            n = st.text_input("Nome Conta (Ex: Nubank)")
            s = st.number_input("Saldo Inicial", 0.0)
            if st.form_submit_button("Salvar Conta"): 
                add_simple('contas', n, 'saldo_inicial', s)
                st.rerun()
        st.dataframe(df_contas, width='stretch')
    
    with c2:
        st.subheader("Cartões de Crédito")
        with st.form("f2"):
            n = st.text_input("Nome Cartão")
            if st.form_submit_button("Salvar Cartão"): 
                add_simple('cartoes', n)
                st.rerun()
        st.dataframe(df_cartoes, width='stretch')
    
    with c3:
        st.subheader("Categorias")
        with st.form("f3"):
            n = st.text_input("Nome Categoria")
            t = st.selectbox("Tipo", ["Receita", "Despesa"])
            if st.form_submit_button("Salvar Categoria"): 
                add_simple('categorias', n, 'tipo_sugestao', t)
                st.rerun()
        st.dataframe(df_cats, width='stretch')

# ==========================================
# 2. ABA LANÇAR (Com Transferência)
# ==========================================
elif menu == "Lançar":
    st.header("Novo Lançamento")
    
    l_contas = df_contas['nome'].tolist()
    l_cartoes = df_cartoes['nome'].tolist()
    l_cats = df_cats['nome'].tolist()
    
    if not l_contas: 
        st.warning("⚠️ Você precisa cadastrar pelo menos uma CONTA na aba 'Cadastros' antes de lançar!")
        st.stop()
    
    # Tipo fora do Form para atualizar a tela
    tipo = st.radio("Tipo de Operação", ["Receita", "Despesa", "Cartão", "Pagar Fatura", "Transferência"], horizontal=True)
    st.markdown("---")

    with st.form("lancamento"):
        c1, c2 = st.columns(2)
        
        data = c1.date_input("Data", datetime.today())
        valor = c1.number_input("Valor", min_value=0.01, format="%.2f")
        desc = c2.text_input("Descrição", placeholder="Ex: Mercado, Salário...")
        
        conta_origem, conta_destino, cartao = None, None, None
        parc = 1
        cat = "Geral"
        obs = ""

        if tipo == "Transferência":
            conta_origem = c2.selectbox("Sai de (Origem)", l_contas)
            conta_destino = c2.selectbox("Vai para (Destino)", l_contas, index=1 if len(l_contas) > 1 else 0)
            obs = c1.text_area("Obs")
            cat = "Transferência" 

        elif tipo == "Cartão":
            if not l_cartoes: st.error("Cadastre um cartão primeiro!"); st.stop()
            cartao = c2.selectbox("Cartão Usado", l_cartoes)
            cat = c2.selectbox("Categoria", l_cats if l_cats else ["Geral"])
            parc = c1.number_input("Parcelas", 1, 60)
            obs = c1.text_area("Obs")

        elif tipo == "Pagar Fatura":
            if not l_cartoes: st.error("Cadastre um cartão primeiro!"); st.stop()
            conta_origem = c2.selectbox("Sai de qual Conta?", l_contas)
            cartao = c2.selectbox("Fatura de qual Cartão?", l_cartoes)
            cat = "Pagamento de Fatura" 
            obs = c1.text_area("Obs")

        else: # Receita ou Despesa
            conta_origem = c2.selectbox("Conta", l_contas)
            cat = c2.selectbox("Categoria", l_cats if l_cats else ["Geral"])
            obs = c1.text_area("Obs")

        if st.form_submit_button("Salvar Lançamento"):
            if tipo == "Transferência":
                if conta_origem == conta_destino:
                    st.error("Origem e Destino iguais!")
                else:
                    add_transacao(data, f"Transf. para {conta_destino}", obs, "Despesa", cat, valor, conta_origem, None)
                    add_transacao(data, f"Transf. de {conta_origem}", obs, "Receita", cat, valor, conta_destino, None)
                    st.success("Transferência realizada!"); st.rerun()
            elif tipo == "Pagar Fatura":
                d_desc = desc if desc else f"Pgto Fatura {cartao}"
                add_transacao(data, d_desc, obs, "Pagar Fatura", cat, valor, conta_origem, cartao)
                st.success("Fatura paga!"); st.rerun()
            else:
                add_transacao(data, desc, obs, tipo, cat, valor, conta_origem, cartao, parc)
                st.success("Salvo!"); st.rerun()

# ==========================================
# 3. ABA FATURAS (Estava faltando!)
# ==========================================
elif menu == "Faturas":
    st.header("💳 Gestão de Faturas")
    df = get_table('transacoes')
    l_cartoes = df_cartoes['nome'].tolist()

    if not l_cartoes:
        st.warning("Cadastre um cartão na aba Cadastros!")
        st.stop()

    c1, c2, c3 = st.columns(3)
    cartao_sel = c1.selectbox("Selecione o Cartão", l_cartoes)
    mes_fat = c2.number_input("Mês da Fatura", 1, 12, datetime.today().month)
    ano_fat = c3.number_input("Ano", 2023, 2030, datetime.today().year)

    if not df.empty:
        df['data'] = pd.to_datetime(df['data'])
        mask = ((df['tipo'] == 'Cartão') & (df['cartao_usado'] == cartao_sel) & (df['data'].dt.month == mes_fat) & (df['data'].dt.year == ano_fat))
        fatura = df[mask]
        
        st.divider()
        if not fatura.empty:
            st.metric(f"Total Fatura - {cartao_sel}", f"R$ {fatura['valor'].sum():,.2f}")
            st.dataframe(fatura[['data', 'descricao', 'categoria', 'valor']].sort_values('data'), width='stretch')
        else:
            st.success("Fatura zerada neste mês!")
    else:
        st.info("Sem lançamentos.")

# ==========================================
# 4. ABA EXTRATO (Estava faltando!)
# ==========================================
elif menu == "Extrato":
    st.header("📝 Extrato Completo")
    df = get_table('transacoes')
    
    if not df.empty:
        df['data'] = pd.to_datetime(df['data'])
        
        c1, c2, c3 = st.columns(3)
        mes = c1.number_input("Mês", 1, 12, datetime.today().month)
        ano = c2.number_input("Ano", 2023, 2030, datetime.today().year)
        conta = c3.selectbox("Conta", ["Todas"] + df_contas['nome'].tolist())
        
        mask = (df['data'].dt.month == mes) & (df['data'].dt.year == ano)
        if conta != "Todas": mask = mask & (df['conta_origem'] == conta)
        
        df_filtrado = df[mask]
        
        st.dataframe(df_filtrado.sort_values(by='data', ascending=False), width='stretch', hide_index=True, 
                     column_order=["id", "data", "descricao", "valor", "tipo", "conta_origem", "cartao_usado"])
        
        st.warning("🗑️ Excluir Lançamento")
        c_del1, c_del2 = st.columns([1, 4])
        id_del = c_del1.number_input("ID para apagar", min_value=0)
        if c_del2.button("Apagar ID"):
            delete_item('transacoes', id_del)
            st.success("Apagado!"); st.rerun()

# ==========================================
# 5. ABA DASHBOARD
# ==========================================
elif menu == "Dashboard":
    st.title("Dashboard Financeiro")
    st.sidebar.divider()
    st.sidebar.subheader("Filtros Dashboard")
    
    mes_filtro = st.sidebar.number_input("Mês", 1, 12, datetime.today().month)
    ano_filtro = st.sidebar.number_input("Ano", 2023, 2030, datetime.today().year)
    
    df = get_table('transacoes')
    df_contas_db = get_table('contas') 

    if not df.empty:
        df['data'] = pd.to_datetime(df['data'])
        df_filtrado = df[(df['data'].dt.month == mes_filtro) & (df['data'].dt.year == ano_filtro)]

        st.subheader("💰 Saldo Acumulado (Todas as Contas)")
        cols = st.columns(4)
        col_idx = 0
        
        for index, row in df_contas_db.iterrows():
            nome = row['nome']
            ini = float(row['saldo_inicial'])
            ent = df[(df['conta_origem'] == nome) & (df['tipo'] == 'Receita')]['valor'].sum()
            sai = df[(df['conta_origem'] == nome) & (df['tipo'].isin(['Despesa', 'Pagar Fatura']))]['valor'].sum()
            saldo = ini + ent - sai
            
            with cols[col_idx % 4]:
                st.metric(nome, f"R$ {saldo:,.2f}")
            col_idx += 1

        st.divider()
        st.subheader(f"📅 Visão Mensal: {mes_filtro}/{ano_filtro}")
        
        rec = df_filtrado[df_filtrado['tipo'] == 'Receita']['valor'].sum()
        desp = df_filtrado[df_filtrado['tipo'] == 'Despesa']['valor'].sum()
        cart = df_filtrado[df_filtrado['tipo'] == 'Cartão']['valor'].sum()
        
        m1, m2, m3, m4 = st.columns(4)
        m1.metric("Receitas", f"R$ {rec:,.2f}")
        m2.metric("Despesas (Conta)", f"R$ {desp:,.2f}")
        m3.metric("Gastos Crédito", f"R$ {cart:,.2f}")
        m4.metric("Resultado do mês", f"R$ {(rec - desp):,.2f}")

        c1, c2 = st.columns([2,1])
        with c1:
            if not df_filtrado.empty:
                daily = df_filtrado.groupby(['data', 'tipo'])['valor'].sum().reset_index()
                st.plotly_chart(px.bar(daily, x='data', y='valor', color='tipo'), width='stretch')
        with c2:
            df_g = df_filtrado[df_filtrado['tipo'].isin(['Despesa', 'Cartão'])]
            if not df_g.empty:
                st.plotly_chart(px.pie(df_g, values='valor', names='categoria', hole=0.4), width='stretch')
    else:
        st.info("Comece lançando dados!")
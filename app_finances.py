import streamlit as st
import pandas as pd
from sqlalchemy import create_engine, text
import plotly.express as px
from datetime import datetime
from dateutil.relativedelta import relativedelta


# --- Configuração da Página ---
st.set_page_config(page_title="ERP Financeiro Completo", layout="wide")

# ==========================================
# ⚙️ CONFIGURAÇÕES DO BANCO DE DADOS
# ==========================================
# ATENÇÃO: SUBSTITUA PELA SUA SENHA DO PGADMIN ABAIXO
DB_USER = 'postgres'
DB_PASS = 'admin123'  # <--- COLOQUE SUA SENHA AQUI
DB_HOST = 'localhost'
DB_PORT = '5432'
DB_NAME = 'controle_financeiro'


# Cria a string de conexão
DATABASE_URL = f"postgresql://{DB_USER}:{DB_PASS}@{DB_HOST}:{DB_PORT}/{DB_NAME}"
engine = create_engine(DATABASE_URL)

# --- Inicialização do Schema (Criação Automática das Tabelas) ---
def init_db():
    with engine.connect() as conn:
        # 1. Contas
        conn.execute(text('''
            CREATE TABLE IF NOT EXISTS contas (
                nome VARCHAR(50) PRIMARY KEY,
                saldo_inicial NUMERIC(10, 2) DEFAULT 0
            )
        '''))
        
        # 2. Cartões
        conn.execute(text('''
            CREATE TABLE IF NOT EXISTS cartoes (
                nome VARCHAR(50) PRIMARY KEY
            )
        '''))

        # 3. Categorias / Tags
        conn.execute(text('''
            CREATE TABLE IF NOT EXISTS categorias (
                nome VARCHAR(50) PRIMARY KEY,
                tipo_sugestao VARCHAR(20) 
            )
        '''))

        # 4. Transações
        conn.execute(text('''
            CREATE TABLE IF NOT EXISTS transacoes (
                id SERIAL PRIMARY KEY,
                data DATE,
                descricao VARCHAR(255),
                obs TEXT,
                tipo VARCHAR(50),
                categoria VARCHAR(50),
                valor NUMERIC(10, 2),
                conta_origem VARCHAR(50),
                cartao_usado VARCHAR(50)
            )
        '''))
        conn.commit()

# --- Funções de Escrita Genéricas ---
def add_simple_item(table, nome, extra_col=None, extra_val=None):
    with engine.connect() as conn:
        try:
            if extra_col:
                conn.execute(text(f"INSERT INTO {table} (nome, {extra_col}) VALUES (:n, :e)"), {"n": nome, "e": extra_val})
            else:
                conn.execute(text(f"INSERT INTO {table} (nome) VALUES (:n)"), {"n": nome})
            conn.commit()
            return True
        except Exception as e:
            st.error(f"Erro ao inserir (provavelmente nome duplicado): {e}")
            return False

def add_transacao(data, descricao, obs, tipo, categoria, valor, conta, cartao, parcelas=1):
    with engine.connect() as conn:
        valor_parcela = valor
        for i in range(parcelas):
            data_atual = data + relativedelta(months=+i)
            desc_final = descricao if parcelas == 1 else f"{descricao} ({i+1}/{parcelas})"
            
            conn.execute(text('''
                INSERT INTO transacoes (data, descricao, obs, tipo, categoria, valor, conta_origem, cartao_usado)
                VALUES (:data, :desc, :obs, :tipo, :cat, :val, :conta, :cartao)
            '''), {
                "data": data_atual, "desc": desc_final, "obs": obs,
                "tipo": tipo, "cat": categoria, "val": valor_parcela, 
                "conta": conta, "cartao": cartao
            })
        conn.commit()

def delete_item(table, id_val, col_name='id'):
    with engine.connect() as conn:
        conn.execute(text(f"DELETE FROM {table} WHERE {col_name} = :val"), {"val": id_val})
        conn.commit()

def get_table(table_name):
    try:
        return pd.read_sql(f"SELECT * FROM {table_name}", engine)
    except:
        return pd.DataFrame()

# Roda a inicialização do banco ao abrir o app
init_db()

# ==========================================
#  INTERFACE DO STREAMLIT
# ==========================================
st.sidebar.title("Navegação")
menu = st.sidebar.radio("Ir para:", ["Dashboard", "Lançar Transação", "Cadastros (Configs)"])

# Carrega dados do banco
df_contas = get_table('contas')
df_cartoes = get_table('cartoes')
df_categorias = get_table('categorias')

# -------------------------------------------
# ABA 1: CADASTROS (Configurações)
# -------------------------------------------
if menu == "Cadastros (Configs)":
    st.header("⚙️ Configurações do Sistema")
    
    col1, col2, col3 = st.columns(3)
    
    # Cadastro de Contas
    with col1:
        st.subheader("🏦 Contas")
        with st.form("add_conta"):
            nome = st.text_input("Nome (Ex: Nubank)")
            saldo = st.number_input("Saldo Inicial", value=0.0)
            if st.form_submit_button("Criar Conta"):
                if add_simple_item('contas', nome, 'saldo_inicial', saldo):
                    st.success("Conta criada!")
                    st.rerun()
        if not df_contas.empty:
            st.dataframe(df_contas, hide_index=True, use_container_width=True)

    # Cadastro de Cartões
    with col2:
        st.subheader("💳 Cartões")
        with st.form("add_cartao"):
            nome = st.text_input("Nome (Ex: Visa XP)")
            if st.form_submit_button("Criar Cartão"):
                if add_simple_item('cartoes', nome):
                    st.success("Cartão criado!")
                    st.rerun()
        if not df_cartoes.empty:
            st.dataframe(df_cartoes, hide_index=True, use_container_width=True)

    # Cadastro de Categorias/Tags
    with col3:
        st.subheader("🏷️ Categorias / Tags")
        with st.form("add_cat"):
            nome_cat = st.text_input("Nova Tag (Ex: Freela João)")
            tipo_cat = st.selectbox("Tipo Sugerido", ["Geral", "Receita", "Despesa"])
            if st.form_submit_button("Criar Tag"):
                if add_simple_item('categorias', nome_cat, 'tipo_sugestao', tipo_cat):
                    st.success("Tag criada!")
                    st.rerun()
        if not df_categorias.empty:
             st.dataframe(df_categorias, hide_index=True, use_container_width=True)
             cat_del = st.selectbox("Apagar Tag", df_categorias['nome'], index=None, placeholder="Selecione para excluir")
             if cat_del and st.button("Excluir Tag"):
                 delete_item('categorias', cat_del, 'nome')
                 st.rerun()

# -------------------------------------------
# ABA 2: LANÇAR TRANSAÇÃO
# -------------------------------------------
elif menu == "Lançar Transação":
    st.header("📝 Novo Lançamento")

    # Transforma DataFrames em Listas para os Selectbox
    list_contas = df_contas['nome'].tolist() if not df_contas.empty else []
    list_cartoes = df_cartoes['nome'].tolist() if not df_cartoes.empty else []
    list_cats = df_categorias['nome'].tolist() if not df_categorias.empty else []

    if not list_contas:
        st.warning("⚠️ Você precisa cadastrar pelo menos uma CONTA na aba 'Cadastros' antes de começar.")
    else:
        with st.form("form_completo"):
            col_a, col_b = st.columns(2)
            
            with col_a:
                tipo = st.selectbox("Tipo de Movimento", ["Receita", "Despesa (Débito)", "Gasto no Cartão", "Pagar Fatura Cartão"])
                data = st.date_input("Data", datetime.today())
                valor = st.number_input("Valor (R$)", min_value=0.01, format="%.2f")
                
            with col_b:
                descricao = st.text_input("Descrição Curta")
                categoria = st.selectbox("Categoria / Tag", list_cats if list_cats else ["Geral"])
                obs = st.text_area("Comentários / Detalhes", placeholder="Detalhes opcionais...")

            st.markdown("---")
            
            # Lógica dos Campos Dinâmicos (Conta vs Cartão)
            c_conta = None
            c_cartao = None
            n_parcelas = 1

            col_din1, col_din2 = st.columns(2)
            
            with col_din1:
                # Se for Receita ou Débito direto, precisa selecionar a Conta
                if tipo in ["Receita", "Despesa (Débito)"]:
                    c_conta = st.selectbox("Selecionar Conta", list_contas)
                # Se for pagar fatura, o dinheiro sai da Conta
                elif tipo == "Pagar Fatura Cartão":
                    c_conta = st.selectbox("Sai dinheiro de:", list_contas)
            
            with col_din2:
                # Se for gasto no cartão, seleciona o Cartão e Parcelas
                if tipo == "Gasto no Cartão":
                    c_cartao = st.selectbox("Cartão Usado", list_cartoes)
                    n_parcelas = st.number_input("Nº Parcelas", 1, 60, 1)
                # Se for pagar fatura, seleciona qual Cartão está sendo pago
                elif tipo == "Pagar Fatura Cartão":
                    c_cartao = st.selectbox("Pagar fatura de:", list_cartoes)

            if st.form_submit_button("💾 Salvar Lançamento"):
                if tipo == "Gasto no Cartão" and not list_cartoes:
                    st.error("Cadastre um cartão primeiro!")
                else:
                    add_transacao(data, descricao, obs, tipo, categoria, valor, c_conta, c_cartao, n_parcelas)
                    st.success("Lançamento realizado com sucesso!")

# -------------------------------------------
# ABA 3: DASHBOARD (VISUALIZAÇÃO)
# -------------------------------------------
elif menu == "Dashboard":
    st.title("📊 Visão Geral")
    df = get_table('transacoes')

    if not df.empty:
        df['data'] = pd.to_datetime(df['data'])
        
        # --- Cálculo de Saldo Disponível (Contas) ---
        saldo_total = 0
        if not df_contas.empty:
            for index, row in df_contas.iterrows():
                nome = row['nome']
                ini = row['saldo_inicial']
                # Soma tudo que entrou nessa conta
                ent = df[(df['conta_origem'] == nome) & (df['tipo'] == 'Receita')]['valor'].sum()
                # Subtrai tudo que saiu dessa conta (Débitos e Pagamentos de Fatura)
                sai = df[(df['conta_origem'] == nome) & (df['tipo'].isin(['Despesa (Débito)', 'Pagar Fatura Cartão']))]['valor'].sum()
                saldo_total += (float(ini) + ent - sai)

        # --- Cálculo de Dívida Total (Cartões) ---
        divida_total = 0
        if not df_cartoes.empty:
             gasto_cartao = df[df['tipo'] == 'Gasto no Cartão']['valor'].sum()
             pago_cartao = df[df['tipo'] == 'Pagar Fatura Cartão']['valor'].sum()
             divida_total = gasto_cartao - pago_cartao

        # Métricas
        c1, c2 = st.columns(2)
        c1.metric("Saldo em Contas (Disponível)", f"R$ {saldo_total:,.2f}")
        c2.metric("Faturas em Aberto (A Pagar)", f"R$ {divida_total:,.2f}", delta_color="inverse")
        
        st.markdown("---")

        # Filtros
        st.markdown("### 🔎 Detalhes")
        filtro_cat = st.multiselect("Filtrar por Categoria", df['categoria'].unique())
        
        df_view = df.copy()
        if filtro_cat:
            df_view = df_view[df_view['categoria'].isin(filtro_cat)]

        # Tabela
        st.dataframe(
            df_view[['id', 'data', 'descricao', 'categoria', 'valor', 'tipo', 'obs']].sort_values(by='data', ascending=False),
            use_container_width=True,
            hide_index=True
        )

        # Gráfico
        if not df_view.empty:
            fig = px.bar(df_view, x='categoria', y='valor', color='tipo', title="Distribuição por Categoria/Tag")
            st.plotly_chart(fig, use_container_width=True)
            
        # Exclusão
        with st.expander("Apagar Lançamento"):
             del_id = st.number_input("ID para apagar", step=1)
             if st.button("Confirmar Exclusão"):
                 delete_item('transacoes', del_id)
                 st.rerun()
    else:
        st.info("Nenhuma transação encontrada. Comece a lançar!")
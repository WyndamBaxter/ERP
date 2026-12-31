import streamlit as st
import pandas as pd
from sqlalchemy import create_engine, text
import plotly.express as px
from datetime import datetime, date
from dateutil.relativedelta import relativedelta
import os
import time

# --- Configuração da Página ---
st.set_page_config(page_title="Sistema Financeiro V5", layout="wide")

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
            # Tabelas Básicas
            conn.execute(text('''CREATE TABLE IF NOT EXISTS contas (nome VARCHAR(50) PRIMARY KEY, saldo_inicial NUMERIC(10, 2) DEFAULT 0)'''))
            conn.execute(text('''CREATE TABLE IF NOT EXISTS cartoes (nome VARCHAR(50) PRIMARY KEY)'''))
            conn.execute(text('''CREATE TABLE IF NOT EXISTS categorias (nome VARCHAR(50) PRIMARY KEY, tipo_sugestao VARCHAR(20))'''))
            conn.execute(text('''CREATE TABLE IF NOT EXISTS transacoes (id SERIAL PRIMARY KEY, data DATE, descricao VARCHAR(255), obs TEXT, tipo VARCHAR(50), categoria VARCHAR(50), valor NUMERIC(10, 2), conta_origem VARCHAR(50), cartao_usado VARCHAR(50))'''))
            
            # NOVA TABELA: Contas Fixas / Recorrentes
            conn.execute(text('''CREATE TABLE IF NOT EXISTS recorrentes (id SERIAL PRIMARY KEY, nome VARCHAR(100), dia_vencimento INT, valor_previsto NUMERIC(10, 2), categoria VARCHAR(50))'''))
            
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

def add_recorrente(nome, dia, valor, cat):
    with engine.connect() as conn:
        conn.execute(text("INSERT INTO recorrentes (nome, dia_vencimento, valor_previsto, categoria) VALUES (:n, :d, :v, :c)"),
                     {"n": nome, "d": dia, "v": valor, "c": cat})
        conn.commit()

# Inicializa Banco
init_db()

# ==========================================
# 📱 INTERFACE E NAVEGAÇÃO
# ==========================================
st.sidebar.title("Menu")
menu = st.sidebar.radio("Navegação", ["Dashboard", "Lançar", "Contas Fixas", "Faturas", "Extrato", "Cadastros"])

# Carrega dados globais
df_contas = get_table('contas')
df_cartoes = get_table('cartoes')
df_cats = get_table('categorias')

# ==========================================
# 1. ABA CADASTROS (AGORA COM EXCLUSÃO)
# ==========================================
if menu == "Cadastros":
    st.header("⚙️ Gerenciar Cadastros")
    c1, c2, c3 = st.columns(3)
    
    # --- CONTAS ---
    with c1:
        st.subheader("Contas")
        with st.form("f1"):
            n = st.text_input("Nova Conta")
            s = st.number_input("Saldo Inicial", 0.0)
            if st.form_submit_button("Salvar"): 
                add_simple('contas', n, 'saldo_inicial', s); st.rerun()
        
        st.divider()
        st.write("🗑️ **Excluir Conta**")
        for i, row in df_contas.iterrows():
            cc1, cc2 = st.columns([3, 1])
            cc1.write(f"🏦 {row['nome']}")
            if cc2.button("X", key=f"del_c_{i}", help="Apagar esta conta"):
                delete_item('contas', row['nome'], 'nome'); st.rerun()
    
    # --- CARTÕES ---
    with c2:
        st.subheader("Cartões")
        with st.form("f2"):
            n = st.text_input("Novo Cartão")
            if st.form_submit_button("Salvar"): 
                add_simple('cartoes', n); st.rerun()
        
        st.divider()
        st.write("🗑️ **Excluir Cartão**")
        for i, row in df_cartoes.iterrows():
            cc1, cc2 = st.columns([3, 1])
            cc1.write(f"💳 {row['nome']}")
            if cc2.button("X", key=f"del_cart_{i}"):
                delete_item('cartoes', row['nome'], 'nome'); st.rerun()
    
    # --- CATEGORIAS ---
    with c3:
        st.subheader("Categorias")
        with st.form("f3"):
            n = st.text_input("Nova Categoria")
            t = st.selectbox("Tipo", ["Receita", "Despesa"])
            if st.form_submit_button("Salvar"): 
                add_simple('categorias', n, 'tipo_sugestao', t); st.rerun()
        
        st.divider()
        st.write("🗑️ **Excluir Categoria**")
        with st.container(height=300): # Scroll para muitas categorias
            for i, row in df_cats.iterrows():
                cc1, cc2 = st.columns([3, 1])
                cc1.write(f"🏷️ {row['nome']}")
                if cc2.button("X", key=f"del_cat_{i}"):
                    delete_item('categorias', row['nome'], 'nome'); st.rerun()

# ==========================================
# 2. ABA LANÇAR (COM CONFIRMAÇÃO VISUAL)
# ==========================================
elif menu == "Lançar":
    st.header("Novo Lançamento")
    
    l_contas = df_contas['nome'].tolist()
    l_cartoes = df_cartoes['nome'].tolist()
    l_cats = df_cats['nome'].tolist()
    
    if not l_contas: st.warning("Cadastre uma conta antes!"); st.stop()
    
    tipo = st.radio("Tipo", ["Receita", "Despesa", "Cartão", "Pagar Fatura", "Transferência"], horizontal=True)
    st.markdown("---")

    with st.form("lancamento"):
        c1, c2 = st.columns(2)
        data = c1.date_input("Data", datetime.today())
        valor = c1.number_input("Valor", min_value=0.01, format="%.2f")
        desc = c2.text_input("Descrição", placeholder="Ex: Mercado...")
        
        conta_origem, conta_destino, cartao = None, None, None
        parc = 1; cat = "Geral"; obs = ""

        if tipo == "Transferência":
            conta_origem = c2.selectbox("Sai de", l_contas)
            conta_destino = c2.selectbox("Vai para", l_contas, index=1 if len(l_contas)>1 else 0)
            obs = c1.text_area("Obs")
            cat = "Transferência" 
        elif tipo == "Cartão":
            cartao = c2.selectbox("Cartão", l_cartoes)
            cat = c2.selectbox("Categoria", l_cats)
            parc = c1.number_input("Parcelas", 1, 60)
            obs = c1.text_area("Obs")
        elif tipo == "Pagar Fatura":
            conta_origem = c2.selectbox("Sai de qual Conta?", l_contas)
            cartao = c2.selectbox("Fatura de qual Cartão?", l_cartoes)
            cat = "Pagamento de Fatura"; obs = c1.text_area("Obs")
        else:
            conta_origem = c2.selectbox("Conta", l_contas)
            cat = c2.selectbox("Categoria", l_cats)
            obs = c1.text_area("Obs")

        submitted = st.form_submit_button("💾 Salvar Lançamento")

        if submitted:
            # Lógica de salvamento
            if tipo == "Transferência":
                if conta_origem == conta_destino: st.error("Contas iguais!")
                else:
                    add_transacao(data, f"Transf. para {conta_destino}", obs, "Despesa", cat, valor, conta_origem, None)
                    add_transacao(data, f"Transf. de {conta_origem}", obs, "Receita", cat, valor, conta_destino, None)
            elif tipo == "Pagar Fatura":
                add_transacao(data, f"Pgto Fatura {cartao}", obs, "Pagar Fatura", cat, valor, conta_origem, cartao)
            else:
                add_transacao(data, desc, obs, tipo, cat, valor, conta_origem, cartao, parc)
            
            # --- CONFIRMAÇÃO VISUAL REFORÇADA ---
            st.toast(f"✅ Lançamento '{desc}' de R$ {valor} salvo!", icon="🎉")
            time.sleep(1.5) # Dá um tempinho para ver a mensagem
            st.rerun()

# ==========================================
# 3. ABA CONTAS FIXAS (NOVO!)
# ==========================================
elif menu == "Contas Fixas":
    st.header("🗓️ Contas Fixas & Recorrentes")
    
    tab1, tab2 = st.tabs(["Checklist do Mês", "Cadastrar Nova"])
    
    # Carrega recorrentes
    df_recorrentes = get_table('recorrentes')
    df_transacoes = get_table('transacoes') # Para saber o que já foi pago
    l_cats = df_cats['nome'].tolist()
    l_contas = df_contas['nome'].tolist()

    with tab2:
        st.subheader("Cadastrar Despesa Fixa")
        with st.form("nova_fixa"):
            c1, c2 = st.columns(2)
            nome_fixa = c1.text_input("Nome (Ex: Aluguel)")
            dia_venc = c2.number_input("Dia Vencimento", 1, 31, 10)
            val_prev = c1.number_input("Valor Previsto", min_value=0.0)
            cat_fixa = c2.selectbox("Categoria", l_cats)
            
            if st.form_submit_button("Cadastrar Recorrente"):
                add_recorrente(nome_fixa, dia_venc, val_prev, cat_fixa)
                st.success(f"{nome_fixa} cadastrado!")
                st.rerun()
                
        if not df_recorrentes.empty:
            st.write("📋 **Lista de Contas Fixas:**")
            st.dataframe(df_recorrentes, hide_index=True)
            
            # Botão de exclusão simples
            id_del = st.number_input("ID para apagar (da tabela acima)", min_value=0, key="del_rec")
            if st.button("Apagar Conta Fixa"):
                delete_item('recorrentes', id_del)
                st.rerun()

    with tab1:
        c_mes, c_ano = st.columns(2)
        mes_atual = c_mes.number_input("Mês", 1, 12, datetime.today().month)
        ano_atual = c_ano.number_input("Ano", 2023, 2030, datetime.today().year)
        
        if df_recorrentes.empty:
            st.info("Cadastre suas contas na aba 'Cadastrar Nova'!")
        else:
            st.divider()
            
            # Lógica de Conferência
            total_previsto = 0
            total_pago = 0
            
            # Prepara dados para a tabela visual
            status_list = []
            
            if not df_transacoes.empty:
                df_transacoes['data'] = pd.to_datetime(df_transacoes['data'])
                # Filtra transações deste mês
                transacoes_mes = df_transacoes[
                    (df_transacoes['data'].dt.month == mes_atual) & 
                    (df_transacoes['data'].dt.year == ano_atual) &
                    (df_transacoes['tipo'] == 'Despesa')
                ]
            else:
                transacoes_mes = pd.DataFrame()

            # Loop pelas contas fixas
            for i, row in df_recorrentes.iterrows():
                nome = row['nome']
                valor = float(row['valor_previsto'])
                dia = row['dia_vencimento']
                cat = row['categoria']
                total_previsto += valor
                
                # Tenta achar se já foi pago (Procura pelo nome na descrição)
                # DICA: O sistema procura se a palavra "Aluguel" está na descrição das despesas do mês
                pago = False
                valor_pago = 0
                
                if not transacoes_mes.empty:
                    match = transacoes_mes[transacoes_mes['descricao'].str.contains(nome, case=False, na=False)]
                    if not match.empty:
                        pago = True
                        valor_pago = match['valor'].sum()
                        total_pago += valor_pago
                
                status_list.append({
                    "Dia": dia,
                    "Conta": nome,
                    "Valor Previsto": valor,
                    "Situação": "✅ Pago" if pago else "❌ Pendente",
                    "Valor Pago": valor_pago if pago else 0.0,
                    "Categoria": cat
                })

            # --- BARRA DE EVOLUÇÃO ---
            st.subheader("Evolução do Mês")
            progresso = (total_pago / total_previsto) if total_previsto > 0 else 0
            st.progress(min(progresso, 1.0))
            
            c1, c2, c3 = st.columns(3)
            c1.metric("Total Previsto", f"R$ {total_previsto:,.2f}")
            c2.metric("Já Pago", f"R$ {total_pago:,.2f}")
            c3.metric("Falta Pagar", f"R$ {max(total_previsto - total_pago, 0):,.2f}")
            
            st.divider()
            
            # --- LISTA DE CONTAS ---
            st.write("📝 **Checklist de Contas:**")
            
            for item in sorted(status_list, key=lambda x: x['Dia']):
                with st.container(border=True):
                    col_a, col_b, col_c = st.columns([3, 2, 2])
                    
                    col_a.write(f"**Dia {item['Dia']} - {item['Conta']}**")
                    col_a.caption(f"Categoria: {item['Categoria']}")
                    
                    if item['Situação'] == "✅ Pago":
                        col_b.success(f"PAGO (R$ {item['Valor Pago']:.2f})")
                    else:
                        col_b.error(f"Pendente (R$ {item['Valor Previsto']:.2f})")
                        
                        # Botão para pagar rápido
                        with col_c:
                            with st.popover(f"💸 Pagar {item['Conta']}"):
                                st.write(f"Confirmar pagamento de **{item['Conta']}**?")
                                val_real = st.number_input("Valor Real Pago", value=float(item['Valor Previsto']), key=f"val_{item['Conta']}")
                                conta_pg = st.selectbox("Saiu de qual conta?", l_contas, key=f"conta_{item['Conta']}")
                                
                                if st.button(f"Confirmar Pagamento", key=f"btn_{item['Conta']}"):
                                    # Cria a transação real
                                    add_transacao(
                                        date(ano_atual, mes_atual, datetime.today().day),
                                        f"Pgto {item['Conta']}", # Descrição
                                        "Pagamento via Aba Fixas", # Obs
                                        "Despesa",
                                        item['Categoria'],
                                        val_real,
                                        conta_pg,
                                        None
                                    )
                                    st.toast("Conta Paga!")
                                    st.rerun()


# ==========================================
# 4. DEMAIS ABAS (Faturas, Extrato, Dashboard)
# ==========================================
elif menu == "Faturas":
    st.header("💳 Gestão de Faturas")
    
    # Carrega dados
    df = get_table('transacoes')
    l_cartoes = df_cartoes['nome'].tolist()

    if not l_cartoes:
        st.warning("Cadastre um cartão na aba Cadastros!")
        st.stop()

    # --- Filtros ---
    with st.container(border=True):
        c1, c2, c3 = st.columns(3)
        cartao_sel = c1.selectbox("Selecione o Cartão", l_cartoes)
        mes_fat = c2.number_input("Mês de Referência", 1, 12, datetime.today().month)
        ano_fat = c3.number_input("Ano", 2023, 2030, datetime.today().year)

    if not df.empty:
        df['data'] = pd.to_datetime(df['data'])
        
        # 1. Filtra as COMPRAS (Gastos)
        mask_gastos = (
            (df['tipo'] == 'Cartão') & 
            (df['cartao_usado'] == cartao_sel) & 
            (df['data'].dt.month == mes_fat) & 
            (df['data'].dt.year == ano_fat)
        )
        df_gastos = df[mask_gastos]
        
        # 2. Filtra os PAGAMENTOS (Abatimentos)
        # Atenção: Aqui procuramos pagamentos feitos para este cartão neste mês
        mask_pagos = (
            (df['tipo'] == 'Pagar Fatura') & 
            (df['cartao_usado'] == cartao_sel) & 
            (df['data'].dt.month == mes_fat) & 
            (df['data'].dt.year == ano_fat)
        )
        df_pagos = df[mask_pagos]

        # --- Cálculos ---
        total_gasto = df_gastos['valor'].sum()
        total_pago = df_pagos['valor'].sum()
        restante = total_gasto - total_pago
        
        # Evita divisão por zero na barra de progresso
        progresso = 0.0
        if total_gasto > 0:
            progresso = min(total_pago / total_gasto, 1.0)

        st.divider()

        # --- Painel de Status ---
        c_kpi1, c_kpi2, c_kpi3 = st.columns(3)
        
        c_kpi1.metric("Total da Fatura", f"R$ {total_gasto:,.2f}", help="Soma de todas as compras")
        c_kpi2.metric("Valor Pago", f"R$ {total_pago:,.2f}", help="Soma dos pagamentos de fatura registrados neste mês")
        
        # Lógica de cor: Se pagou tudo fica verde, se falta fica vermelho
        if restante <= 0.01 and total_gasto > 0:
            c_kpi3.metric("Status", "✅ PAGA", delta_color="normal")
        else:
            c_kpi3.metric("Restante a Pagar", f"R$ {restante:,.2f}", delta_color="inverse")

        # Barra de visualização do pagamento
        st.write("Progresso do Pagamento:")
        st.progress(progresso)

        # --- Detalhamento ---
        t1, t2 = st.tabs(["📄 Compras (Gastos)", "💸 Pagamentos Efetuados"])
        
        with t1:
            if not df_gastos.empty:
                st.dataframe(
                    df_gastos[['data', 'descricao', 'categoria', 'valor']].sort_values('data'), 
                    width='stretch'
                )
            else:
                st.info("Nenhuma compra neste período.")
                
        with t2:
            if not df_pagos.empty:
                st.dataframe(
                    df_pagos[['data', 'descricao', 'valor', 'conta_origem']].sort_values('data'), 
                    width='stretch'
                )
            else:
                st.caption("Nenhum pagamento registrado dentro deste mês específico.")
                st.caption("💡 Dica: Se você pagou a fatura de Janeiro no dia 05 de Fevereiro, mude o filtro de data acima para Fevereiro para ver o pagamento.")

    else:
        st.info("Sem lançamentos no sistema.")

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
        
        st.dataframe(df_filtrado.sort_values('data', ascending=False), width='stretch', hide_index=True, column_order=["id", "data", "descricao", "valor", "tipo", "conta_origem"])
        st.warning("🗑️ Excluir Lançamento")
        c_del1, c_del2 = st.columns([1, 4])
        id_del = c_del1.number_input("ID", min_value=0)
        if c_del2.button("Apagar ID"): delete_item('transacoes', id_del); st.rerun()

elif menu == "Dashboard":
    st.title("Dashboard Financeiro")
    st.sidebar.divider()
    mes_filtro = st.sidebar.number_input("Mês", 1, 12, datetime.today().month)
    ano_filtro = st.sidebar.number_input("Ano", 2023, 2030, datetime.today().year)
    
    df = get_table('transacoes')
    df_contas_db = get_table('contas') 

    if not df.empty:
        df['data'] = pd.to_datetime(df['data'])
        df_filtrado = df[(df['data'].dt.month == mes_filtro) & (df['data'].dt.year == ano_filtro)]

        st.subheader("💰 Saldo Acumulado")
        cols = st.columns(4); col_idx = 0
        for index, row in df_contas_db.iterrows():
            nome = row['nome']
            ini = float(row['saldo_inicial'])
            ent = df[(df['conta_origem'] == nome) & (df['tipo'] == 'Receita')]['valor'].sum()
            sai = df[(df['conta_origem'] == nome) & (df['tipo'].isin(['Despesa', 'Pagar Fatura']))]['valor'].sum()
            with cols[col_idx % 4]: st.metric(nome, f"R$ {(ini + ent - sai):,.2f}")
            col_idx += 1

        st.divider()
        st.subheader(f"📅 Resultado de {mes_filtro}/{ano_filtro}")
        rec = df_filtrado[df_filtrado['tipo'] == 'Receita']['valor'].sum()
        desp = df_filtrado[df_filtrado['tipo'] == 'Despesa']['valor'].sum()
        cart = df_filtrado[df_filtrado['tipo'] == 'Cartão']['valor'].sum()
        
        m1, m2, m3, m4 = st.columns(4)
        m1.metric("Receitas", f"R$ {rec:,.2f}")
        m2.metric("Despesas", f"R$ {desp:,.2f}")
        m3.metric("Crédito", f"R$ {cart:,.2f}")
        m4.metric("Resultado Mês", f"R$ {(rec - desp):,.2f}", help="Entradas - Saídas (Mês)")

        c1, c2 = st.columns([2,1])
        with c1:
            if not df_filtrado.empty:
                daily = df_filtrado.groupby(['data', 'tipo'])['valor'].sum().reset_index()
                st.plotly_chart(px.bar(daily, x='data', y='valor', color='tipo'), width='stretch')
        with c2:
            df_g = df_filtrado[df_filtrado['tipo'].isin(['Despesa', 'Cartão'])]
            if not df_g.empty: st.plotly_chart(px.pie(df_g, values='valor', names='categoria', hole=0.4), width='stretch')
        st.divider()
        st.subheader("📋 Detalhamento loja shopee thatá")
        total_venda = df_filtrado[df_filtrado['categoria'] == 'Vendas Bendito Mimo']['valor'].sum()
        st.metric("Total de vendas loja:", f"R$ {total_venda:,.2f}")
        st.dataframe(df_filtrado)

import streamlit as st
import pandas as pd
from manager import NatilleraManager

# Configuración de página
st.set_page_config(
    page_title="Natillera La Unión",
    page_icon="💰",
    layout="wide",
    initial_sidebar_state="expanded"
)

# Estilos CSS Personalizados
st.markdown("""
<style>
    .card {
        background-color: #f8f9fa;
        border-radius: 10px;
        padding: 20px;
        box-shadow: 0 4px 6px rgba(0, 0, 0, 0.1);
        text-align: center;
        margin-bottom: 20px;
    }
    .metric-value {
        font-size: 24px;
        font-weight: bold;
        color: #1f77b4;
    }
    .metric-label {
        font-size: 14px;
        color: #555;
    }
    /* Estilos para modo oscuro (Streamlit adapta colores, pero aseguramos legibilidad) */
    @media (prefers-color-scheme: dark) {
        .card { background-color: #2E303E; }
        .metric-value { color: #4da6ff; }
        .metric-label { color: #ccc; }
    }
</style>
""", unsafe_allow_html=True)

@st.cache_resource
def get_manager():
    return NatilleraManager()

mng = get_manager()

def reload_data():
    mng.load_data()

# -----------------
# NAVEGACIÓN
# -----------------
st.sidebar.title("💰 Natillera La Unión")
st.sidebar.markdown("---")
pagina = st.sidebar.radio("Navegación", [
    "📊 Dashboard",
    "👥 Participantes",
    "💵 Aportes",
    "🏦 Préstamos y Retiros",
    "🎟️ Rifas",
    "⚙️ Administración"
])

# -----------------
# DASHBOARD
# -----------------
if pagina == "📊 Dashboard":
    st.title("📊 Dashboard - Fondo Común")
    estado = mng.get_fondo_comun_total()
    
    col1, col2, col3 = st.columns(3)
    
    with col1:
        st.markdown(f'<div class="card"><div class="metric-label">Total Aportes</div><div class="metric-value">${estado["Total Aportes"]:,.2f}</div></div>', unsafe_allow_html=True)
        st.markdown(f'<div class="card"><div class="metric-label">Total Rifas (Fondo)</div><div class="metric-value">${estado["Total Rifas"]:,.2f}</div></div>', unsafe_allow_html=True)

    with col2:
        st.markdown(f'<div class="card"><div class="metric-label">Total Intereses Ganados</div><div class="metric-value">${estado["Total Intereses"]:,.2f}</div></div>', unsafe_allow_html=True)
        st.markdown(f'<div class="card"><div class="metric-label">Dinero Prestado (Activo)</div><div class="metric-value">${estado["Dinero Prestado"]:,.2f}</div></div>', unsafe_allow_html=True)

    with col3:
        # Destacar el total en banco
        st.markdown(f"""
        <div class="card" style="background-color: #e6f3ff; border: 2px solid #1f77b4;">
            <div class="metric-label" style="font-size: 18px;">Saldo Banco (Disponible)</div>
            <div class="metric-value" style="font-size: 32px; color: #005ce6;">${estado["Fondo Disponible (Bancolombia)"]:,.2f}</div>
        </div>
        """, unsafe_allow_html=True)
    
    st.markdown("### 🏆 Top Participantes con más cupos")
    if mng.participants:
        df_p = pd.DataFrame([{ "ID": p.id, "Nombre": p.name, "Cupos": p.cupos, "Estado": p.estado } for p in mng.participants.values()])
        st.dataframe(df_p.sort_values(by="Cupos", ascending=False).head(5), use_container_width=True, hide_index=True)
    else:
        st.info("Aún no hay participantes registrados.")

# -----------------
# PARTICIPANTES
# -----------------
elif pagina == "👥 Participantes":
    st.title("👥 Gestión de Participantes")
    
    tab1, tab2 = st.tabs(["Listado", "Registrar Nuevo"])
    
    with tab1:
        if not mng.participants:
            st.info("No hay participantes.")
        else:
            data = []
            for p in mng.participants.values():
                ahorrado = mng.get_participant_total_contributions(p.id)
                data.append({
                    "ID": p.id,
                    "Nombre": p.name,
                    "Cupos": p.cupos,
                    "Estado": p.estado,
                    "Ingreso": p.fecha_ingreso[:10],
                    "Total Aportado": ahorrado
                })
            df = pd.DataFrame(data)
            st.dataframe(df, use_container_width=True, hide_index=True)

    with tab2:
        with st.form("form_participante"):
            col1, col2 = st.columns(2)
            c_id = col1.text_input("ID o Cédula")
            c_nombre = col2.text_input("Nombre Completo")
            c_cupos = st.number_input("Número de Cupos", min_value=1, value=1)
            submit = st.form_submit_button("Registrar Participante")
            
            if submit:
                if c_id and c_nombre:
                    try:
                        mng.add_participant(c_id, c_nombre, c_cupos)
                        st.success(f"Participante {c_nombre} registrado.")
                        reload_data()
                    except ValueError as e:
                        st.error(str(e))
                else:
                    st.warning("Debe llenar todos los campos.")

# -----------------
# APORTES
# -----------------
elif pagina == "💵 Aportes":
    st.title("💵 Registro de Aportes")
    
    col_form, col_hist = st.columns([1, 1.5])
    
    with col_form:
        st.subheader("Nuevo Aporte")
        participantes_lista = {p.name: p.id for p in mng.participants.values() if p.estado == "Activo"}
        if not participantes_lista:
            st.warning("No hay participantes Activos para aportar.")
        else:
            with st.form("form_aporte"):
                sel_p = st.selectbox("Seleccionar Participante", options=list(participantes_lista.keys()))
                monto = st.number_input("Valor del Aporte ($)", min_value=1000.0, step=10000.0)
                submit = st.form_submit_button("Registrar Aporte")
                
                if submit:
                    try:
                        mng.add_contribution(participantes_lista[sel_p], monto)
                        st.success("Aporte registrado correctamente.")
                        reload_data()
                    except ValueError as e:
                        st.error(f"❌ Error: {str(e)}")
                        
    with col_hist:
        st.subheader("Últimos aportes recibidos")
        if mng.contributions:
            c_data = []
            for c in sorted(mng.contributions, key=lambda x: x.date, reverse=True):
                nombre = mng.participants[c.participant_id].name if c.participant_id in mng.participants else "Desconocido"
                c_data.append({"Fecha": c.date[:10], "Participante": nombre, "Monto": f"${c.amount:,.2f}"})
            st.dataframe(pd.DataFrame(c_data), use_container_width=True, hide_index=True)
        else:
            st.info("Aún no hay aportes registrados.")

# -----------------
# PRÉSTAMOS Y RETIROS
# -----------------
elif pagina == "🏦 Préstamos y Retiros":
    st.title("🏦 Gestión de Préstamos y Retiros")
    
    tab_pres, tab_ret = st.tabs(["Préstamos", "Solicitudes de Retiro"])
    
    with tab_pres:
        st.subheader("Otorgar Nuevo Préstamo")
        with st.form("form_prestamo"):
            is_socio = st.checkbox("¿El solicitante es un socio?")
            nombre_sol = st.text_input("Nombre del Solicitante")
            
            p_lista = {p.name: p.id for p in mng.participants.values() if p.estado == "Activo"}
            socio_id = st.selectbox("Socio Garante/Solicitante", options=["Ninguno"] + list(p_lista.keys()))
            
            monto = st.number_input("Monto a prestar ($)", min_value=1000.0)
            submit = st.form_submit_button("Aprobar Préstamo")
            
            if submit:
                s_id = p_lista[socio_id] if socio_id != "Ninguno" else None
                try:
                    prestamo = mng.add_loan(monto, nombre_sol, is_socio, s_id)
                    st.success(f"Préstamo otorgado al {prestamo.interest_rate*100}% de interés.")
                    reload_data()
                except ValueError as e:
                    st.error(str(e))
        
        st.markdown("---")
        st.subheader("Préstamos Activos")
        activos = [l for l in mng.loans if l.status == "Active"]
        if activos:
            l_data = [{"Fecha": l.start_date[:10], "Solicitante": l.applicant_name, "Monto": l.amount, "Interés": f"{l.interest_rate*100}%", "Abonado": l.paid_amount, "Deuda": ((l.amount)*(1+l.interest_rate)) - l.paid_amount} for l in activos]
            st.dataframe(pd.DataFrame(l_data), use_container_width=True, hide_index=True)
        else:
            st.info("No hay préstamos activos.")

    with tab_ret:
        st.subheader("Solicitud de Retiros (Regla de 14 días)")
        with st.form("form_retiro"):
            p_lista = {p.name: p.id for p in mng.participants.values() if p.estado == "Activo"}
            ret_socio = st.selectbox("Socio", options=list(p_lista.keys())) if p_lista else None
            monto_ret = st.number_input("Monto a retirar ($)", min_value=1000.0)
            submit_ret = st.form_submit_button("Crear Solicitud")
            
            if submit_ret and ret_socio:
                try:
                    req = mng.request_withdrawal(p_lista[ret_socio], monto_ret)
                    st.success(f"Solicitud procesada. Disponible a partir de: {req.request_date[:10]}")
                    reload_data()
                except ValueError as e:
                    st.error(str(e))
        
        st.markdown("---")
        st.subheader("Retiros Pendientes")
        pendientes = [w for w in mng.withdrawals if w.status == "Pending"]
        if pendientes:
            w_data = [{"ID": w.id, "Fecha Solicitud": w.request_date[:10], "Monto": w.amount} for w in pendientes]
            st.table(pd.DataFrame(w_data))
        else:
            st.info("No hay retiros pendientes.")

# -----------------
# RIFAS
# -----------------
elif pagina == "🎟️ Rifas":
    st.title("🎟️ Control de Rifas")
    
    with st.form("form_rifa"):
        recaudo = st.number_input("Total Recaudado en la Rifa ($)", min_value=1000.0)
        submit = st.form_submit_button("Ingresar Recaudo")
        
        if submit:
            rifa = mng.add_raffle(recaudo)
            st.success("Rifa registrada con éxito!")
            st.info(f"👉 Al fondo: ${rifa.fondo_amount:,.2f} | Para el ganador: ${rifa.winner_amount:,.2f}")
            reload_data()
    
    st.subheader("Historial de Rifas")
    if mng.raffles:
        r_data = [{"Fecha": r.date[:10], "Recaudo Total": r.total_recaudo, "Al Fondo": r.fondo_amount, "Premio": r.winner_amount} for r in mng.raffles]
        st.dataframe(pd.DataFrame(r_data), use_container_width=True, hide_index=True)

# -----------------
# ADMIN
# -----------------
elif pagina == "⚙️ Administración":
    st.title("⚙️ Panel de Administración")
    
    st.subheader("Generar Reporte de Mora para WhatsApp")
    if st.button("Crear Reporte"):
        reporte = mng.report_quien_debe()
        st.code(reporte, language="markdown")
    
    st.markdown("---")
    st.subheader("Expulsar Socios por Mora > 60 Días")
    expulsables = []
    _, candidates = mng.check_moras()
    if candidates:
        st.warning("⚠️ Los siguientes socios superan los 60 días sin aportes y pueden ser expulsados:")
        for c in candidates:
            col_a, col_b = st.columns([3, 1])
            col_a.write(f"**{c['name']}** - {c['days']} días en mora.")
            if col_b.button("Expulsar", key=f"btn_{c['id']}"):
                mng.expel_participant(c['id'])
                st.success("Participante expulsado exitosamente.")
                reload_data()
                st.rerun()
    else:
        st.success("No hay socios para expulsión en este momento.")

    st.markdown("---")
    st.subheader("Proyección de Liquidación Final")
    if st.button("Calcular Liquidación 07-Dic-2025"):
        liq = mng.calcular_liquidacion()
        st.info("Nota: Esta es una proyección basada en los datos actuales.")
        st.code(liq, language="markdown")

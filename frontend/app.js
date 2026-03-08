const API_URL = "http://localhost:8000/api";

// --- NAVEGACIÓN ---
function navigate(view) {
    document.querySelectorAll('section').forEach(s => s.classList.add('hide'));
    document.querySelectorAll('.nav-btn').forEach(btn => btn.classList.remove('active-nav'));

    document.getElementById(`view-${view}`).classList.remove('hide');
    document.getElementById(`nav-${view}`).classList.add('active-nav');

    // Cambiar Título Principal
    const titles = {
        'dashboard': { t: 'Dashboard Capital', s: 'Resumen consolidado en tiempo real' },
        'socios': { t: 'Participantes y Aportes', s: 'Gestión de caja y pagos' },
        'prestamos': { t: 'Préstamos Activos', s: 'Administra liquidez prestada a participantes y terceros' },
        'actividades': { t: 'Rifas y Actividades Extras', s: 'Aumenta el fondo común divirtiéndose' },
        'admin': { t: 'Centro de Administración', s: 'Operaciones avanzadas y cierres' }
    };
    document.getElementById('page-title').innerText = titles[view].t;
    document.getElementById('page-subtitle').innerText = titles[view].s;

    if (view === 'dashboard' || view === 'socios') loadDashboard();
    if (view === 'prestamos') { loadSociosOptions(); loadPrestamos(); }
    if (view === 'actividades') loadActividades();
}

// --- UTILIDADES ---
function formatMoneda(valor) {
    return new Intl.NumberFormat('es-CO', { style: 'currency', currency: 'COP', minimumFractionDigits: 0 }).format(valor);
}
function formatDate(isoStr) {
    return new Date(isoStr).toLocaleDateString('es-ES', { day: '2-digit', month: 'short', year: 'numeric' });
}
function showAlert(msg, isError = false) {
    const box = document.getElementById('alert-box');
    box.className = `p-4 mb-4 rounded-lg shadow-sm border ${isError ? 'bg-red-50 text-red-700 border-red-200' : 'bg-green-50 text-green-700 border-green-200'}`;
    box.innerHTML = `<i class="fa-solid ${isError ? 'fa-circle-xmark' : 'fa-circle-check'} mr-2"></i> ${msg}`;
    box.classList.remove('hide');
    setTimeout(() => box.classList.add('hide'), 4000);
}

// --- CARGA DE DATOS API ---
async function loadDashboard() {
    try {
        // 1. KPIs Fondo
        const resFondo = await fetch(`${API_URL}/dashboard`);
        const fondo = await resFondo.json();
        document.getElementById('kpi-aportes').innerText = formatMoneda(fondo["Total Aportes"]);
        document.getElementById('kpi-intereses').innerText = formatMoneda(fondo["Ganancias (Intereses + Actividades)"]);
        document.getElementById('kpi-prestamos-cobrar').innerText = formatMoneda(fondo["Prestamos por Cobrar"]);
        document.getElementById('kpi-banco').innerText = formatMoneda(fondo["Fondo Disponible (Bancolombia)"]);

        // 2. Top Socios
        const resSocios = await fetch(`${API_URL}/participantes`);
        const socios = await resSocios.json();
        let htmlSocios = '';
        socios.slice(0, 5).forEach(s => {
            htmlSocios += `<tr>
                <td class="font-medium">${s.nombre}</td>
                <td class="text-center"><span class="badge badge-info">${s.cupos}</span></td>
                <td class="text-right font-bold" style="color:#059669">${formatMoneda(s.total_aportado)}</td>
            </tr>`;
        });
        document.getElementById('top-socios-body').innerHTML = htmlSocios || `<tr><td colspan="3" class="text-center py-6 text-slate-400">No hay socios</td></tr>`;

        // Also Load Directio on Dashboard Load
        loadDirectorio();

        // Llenar Dropdown del form de pago (solo activos)
        let optionsHtml = '';
        socios.forEach(s => {
            if (s.estado === "Activo") optionsHtml += `<option value="${s.id}">${s.nombre}</option>`;
        });
        document.getElementById('a_socio').innerHTML = optionsHtml;

        // 3. Últimos Aportes
        const resAportes = await fetch(`${API_URL}/aportes/ultimos`);
        const aportes = await resAportes.json();
        let htmlAportes = '';
        aportes.forEach(a => {
            htmlAportes += `<tr class="group">
                <td class="px-6 py-4 whitespace-nowrap">${formatDate(a.fecha)}</td>
                <td class="px-6 py-4"><i class="fa-solid fa-circle-user text-gray-400 mr-2"></i>${a.participante}</td>
                <td class="px-6 py-4 text-right text-green-600 font-semibold">+ ${formatMoneda(a.monto)}
                    <button onclick="eliminarAporte('${a.fecha}', '${a.participante_id}')" class="ml-3 text-red-500 hover:text-red-700 opacity-0 group-hover:opacity-100 transition-opacity" title="Eliminar Aporte"><i class="fa-solid fa-trash"></i></button>
                </td>
            </tr>`;
        });
        document.getElementById('aportes-body').innerHTML = htmlAportes || `<tr><td colspan="3" class="px-6 py-4 text-center">Sin aportes</td></tr>`;

    } catch (e) {
        console.error("No se pudo conectar con el backend", e);
    }
}

// --- FORMULARIOS ---
document.getElementById('form-socio').addEventListener('submit', async (e) => {
    e.preventDefault();
    const data = { id: document.getElementById('s_id').value, nombre: document.getElementById('s_nombre').value, cupos: parseInt(document.getElementById('s_cupos').value) };
    try {
        const res = await fetch(`${API_URL}/participantes`, { method: 'POST', headers: { 'Content-Type': 'application/json' }, body: JSON.stringify(data) });
        const json = await res.json();
        if (!res.ok) throw new Error(json.detail);
        showAlert(json.msg);
        e.target.reset();
        loadDashboard();
    } catch (err) { showAlert(err.message, true); }
});

let todosLosSocios = [];

async function loadDirectorio() {
    try {
        const res = await fetch(`${API_URL}/participantes`);
        todosLosSocios = await res.json();
        renderDirectorio(todosLosSocios);
    } catch (e) {
        console.error("Error cargando directorio:", e);
    }
}

function renderDirectorio(socios) {
    const mesNombre = {
        '01': 'Ene', '02': 'Feb', '03': 'Mar', '04': 'Abr', '05': 'May', '06': 'Jun',
        '07': 'Jul', '08': 'Ago', '09': 'Sep', '10': 'Oct', '11': 'Nov', '12': 'Dic'
    };
    let html = '';
    socios.forEach(s => {
        const estado = s.estado_pago || 'critico';
        let badge = '';
        if (estado === 'al_dia') {
            badge = `<span class="badge badge-success">&#10004; Al Día</span>`;
        } else {
            const pendientes = (s.meses_pendientes || []).map(m => {
                const [y, mo] = m.split('-');
                return (mesNombre[mo] || mo) + ' ' + y;
            }).join(', ');
            const cls = estado === 'critico' ? 'background:#fee2e2;color:#dc2626' : 'background:#fefce8;color:#b45309';
            const icon = estado === 'critico' ? '&#128680;' : '&#9888;&#65039;';
            badge = `<span class="badge" style="${cls}" title="Pendiente: ${pendientes}">${icon} ${s.num_pendientes} mes${s.num_pendientes > 1 ? 'es' : ''} pendiente</span>`;
        }
        html += `<tr class="group hover:bg-gray-50 transition">
            <td class="px-6 py-4 whitespace-nowrap font-medium text-gray-900">${s.id}</td>
            <td class="px-6 py-4 text-gray-700">${s.nombre}</td>
            <td class="px-6 py-4 text-center text-blue-600 font-bold">${s.cupos}</td>
            <td class="px-6 py-4 text-right text-green-600 font-bold">${formatMoneda(s.total_aportado)}</td>
            <td class="px-6 py-4 text-center">${badge}</td>
            <td class="px-6 py-4 text-center">
                <button onclick="abrirDetallesSocio('${s.id}')" class="text-sm bg-blue-50 text-blue-600 hover:bg-blue-100 px-3 py-1.5 rounded-lg transition" title="Ver Detalles">
                    <i class="fa-solid fa-eye"></i> Historial
                </button>
                <button onclick="abrirEditarSocio('${s.id}','${s.nombre.replace(/'/g, "\\'")}',${s.cupos},'${s.estado || 'Activo'}')" class="text-sm bg-amber-50 text-amber-600 hover:bg-amber-100 px-3 py-1.5 rounded-lg transition ml-1" title="Editar">
                    <i class="fa-solid fa-pen-to-square"></i>
                </button>
                <button onclick="eliminarSocio('${s.id}')" class="text-sm bg-red-50 text-red-500 hover:bg-red-100 px-3 py-1.5 rounded-lg transition ml-1" title="Eliminar Socio">
                    <i class="fa-solid fa-trash"></i>
                </button>
            </td>
        </tr>`;
    });
    document.getElementById('directorio-body').innerHTML = html || '<tr><td colspan="6" class="px-6 py-4 text-center">No hay participantes registrados</td></tr>';
}

function filtrarDirectorio() {
    const q = document.getElementById('search-socio').value.toLowerCase();
    const filtrados = todosLosSocios.filter(s => s.id.toLowerCase().includes(q) || s.nombre.toLowerCase().includes(q));
    renderDirectorio(filtrados);
}

async function abrirDetallesSocio(id) {
    try {
        const res = await fetch(`${API_URL}/participantes/${id}/detalles`);
        if (!res.ok) throw new Error("No se pudo cargar detalles");
        const data = await res.json();

        document.getElementById('sm_titulo').textContent = data.socio.nombre;
        document.getElementById('sm_id_sub').textContent = `ID: ${data.socio.id}`;
        document.getElementById('sm_cupos').textContent = data.socio.cupos;
        document.getElementById('sm_estado').textContent = data.socio.estado;
        document.getElementById('sm_total').textContent = formatMoneda(data.socio.total_aportado);

        const mesNombreMap = {
            '01': 'Ene', '02': 'Feb', '03': 'Mar', '04': 'Abr', '05': 'May', '06': 'Jun',
            '07': 'Jul', '08': 'Ago', '09': 'Sep', '10': 'Oct', '11': 'Nov', '12': 'Dic'
        };
        let bodyHtml = '';
        data.aportes.forEach(a => {
            const sopHtml = a.soporte
                ? `<a href="http://localhost:8000${a.soporte}" target="_blank" class="badge badge-info" style="gap:5px"><i class="fa-solid fa-paperclip text-xs"></i> Ver</a>`
                : '<span class="text-xs text-slate-400">Sin soporte</span>';
            const mesLabel = a.mes ? (() => { const [y, mo] = a.mes.split('-'); return `${mesNombreMap[mo] || mo} ${y}`; })() : '—';
            const b64date = btoa(a.date).replace(/=/g, '').replace(/\+/g, '-').replace(/\//g, '_');
            bodyHtml += `<tr>
                <td>${mesLabel}</td>
                <td>${formatDate(a.date)}</td>
                <td class="text-right font-bold" style="color:#059669">${formatMoneda(a.amount)}</td>
                <td class="text-center">${sopHtml}</td>
                <td class="text-center">
                    <button onclick="abrirEditarAporte('${data.socio.id}','${a.date.replace(/'/g, '\\&apos;')}','${a.mes || ''}',${a.amount})" class="text-xs bg-amber-50 text-amber-600 hover:bg-amber-100 px-2 py-1 rounded transition" title="Editar">
                        <i class="fa-solid fa-pen"></i>
                    </button>
                    <button onclick="eliminarAporte('${a.date}','${data.socio.id}')" class="text-xs bg-red-50 text-red-500 hover:bg-red-100 px-2 py-1 rounded transition ml-1" title="Eliminar">
                        <i class="fa-solid fa-trash"></i>
                    </button>
                </td>
            </tr>`;
        });
        document.getElementById('sm_aportes_body').innerHTML = bodyHtml || '<tr><td colspan="5" class="text-center py-6" style="color:#94a3b8">Sin aportes registrados</td></tr>';

        document.getElementById('socio-modal').classList.remove('hide');
    } catch (e) {
        showAlert(e.message, true);
    }
}

document.getElementById('form-aporte').addEventListener('submit', async (e) => {
    e.preventDefault();
    const formData = new FormData();
    formData.append('participante_id', document.getElementById('a_socio').value);
    formData.append('monto', document.getElementById('a_monto').value);
    formData.append('mes', document.getElementById('a_mes').value);

    const fecha = document.getElementById('a_fecha').value;
    if (fecha) formData.append('fecha', fecha);

    const fileInput = document.getElementById('a_soporte');
    if (fileInput.files.length > 0) {
        formData.append('soporte', fileInput.files[0]);
    }

    try {
        const res = await fetch(`${API_URL}/aportes`, { method: 'POST', body: formData });
        const json = await res.json();
        if (!res.ok) throw new Error(json.detail);
        showAlert(json.msg);
        e.target.reset();
        loadDashboard();
        loadDirectorio();
    } catch (err) { showAlert(err.message, true); }
});

// --- PRÉSTAMOS ---
document.getElementById('p_es_socio').addEventListener('change', function () {
    document.getElementById('div_p_socio').style.display = this.checked ? 'block' : 'none';
});

async function loadSociosOptions() {
    try {
        const res = await fetch(`${API_URL}/participantes`);
        const socios = await res.json();
        let optionsHtml = '';
        socios.forEach(s => {
            if (s.estado === "Activo") optionsHtml += `<option value="${s.id}">${s.nombre}</option>`;
        });
        document.getElementById('p_socio_id').innerHTML = optionsHtml;
    } catch (e) { console.error("Error cargando socios", e); }
}

async function loadPrestamos() {
    try {
        const res = await fetch(`${API_URL}/prestamos`);
        const prestamos = await res.json();
        let htmlActivos = '';
        let htmlPagados = '';
        prestamos.forEach(p => {
            const totalDeuda = p.amount + (p.amount * p.interest_rate);
            if (p.status === "Active") {
                htmlActivos += `<tr>
                    <td>${formatDate(p.start_date)}</td>
                    <td class="font-medium">${p.applicant_name} ${p.is_partner ? '<span class="badge badge-info">Socio</span>' : ''}</td>
                    <td class="font-bold" style="color:#d97706">${formatMoneda(p.amount)}</td>
                    <td class="font-bold" style="color:#059669">${formatMoneda(p.paid_amount)} / ${formatMoneda(totalDeuda)}</td>
                    <td>${p.interest_rate * 100}%</td>
                    <td class="text-center">
                        <button onclick="abrirAbonoModal('${p.id}', '${p.applicant_name.replace(/'/g,"\\'")}')" class="btn-sm btn-info-sm" title="Abonos">Abonar</button>
                        <button onclick="abrirEditarPrestamo('${p.id}', '${p.applicant_name.replace(/'/g,"\\'")}', ${p.amount}, ${p.interest_rate}, '${p.status}')" class="btn-sm bg-amber-50 text-amber-600 hover:bg-amber-100 ml-1" title="Editar Préstamo">
                            <i class="fa-solid fa-pen"></i>
                        </button>
                        <button onclick="eliminarPrestamo('${p.id}')" class="btn-sm bg-red-50 text-red-500 hover:bg-red-100 ml-1" title="Eliminar Préstamo">
                            <i class="fa-solid fa-trash"></i>
                        </button>
                    </td>
                </tr>`;
            } else {
                htmlPagados += `<tr>
                    <td>${formatDate(p.start_date)}</td>
                    <td class="font-medium">${p.applicant_name} ${p.is_partner ? '<span class="badge badge-info">Socio</span>' : ''}</td>
                    <td class="font-bold" style="color:#059669">${formatMoneda(p.amount)} / ${formatMoneda(p.paid_amount)}</td>
                    <td>${p.interest_rate * 100}%</td>
                    <td class="text-center">
                        <button onclick="abrirAbonoModal('${p.id}', '${p.applicant_name.replace(/'/g,"\\'")}')" class="btn-sm btn-info-sm" title="Abonos y Detalles">Abonos</button>
                        <button onclick="abrirEditarPrestamo('${p.id}', '${p.applicant_name.replace(/'/g,"\\'")}', ${p.amount}, ${p.interest_rate}, '${p.status}')" class="btn-sm bg-amber-50 text-amber-600 hover:bg-amber-100 ml-1" title="Editar Préstamo">
                            <i class="fa-solid fa-pen"></i>
                        </button>
                        <button onclick="eliminarPrestamo('${p.id}')" class="btn-sm bg-red-50 text-red-500 hover:bg-red-100 ml-1" title="Eliminar Préstamo">
                            <i class="fa-solid fa-trash"></i>
                        </button>
                    </td>
                </tr>`;
            }
        });
        document.getElementById('prestamos-body').innerHTML = htmlActivos || `<tr><td colspan="6" class="text-center py-8 text-slate-400">No hay préstamos activos</td></tr>`;
        document.getElementById('prestamos-pagados-body').innerHTML = htmlPagados || `<tr><td colspan="5" class="text-center text-slate-400 py-6">No hay préstamos pagados aún</td></tr>`;
    } catch (e) { console.error("Error cargando prestamos", e); }
}

document.getElementById('form-prestamo').addEventListener('submit', async (e) => {
    e.preventDefault();
    const isSocio = document.getElementById('p_es_socio').checked;
    const data = {
        solicitante: document.getElementById('p_solicitante').value,
        es_socio: isSocio,
        monto: parseFloat(document.getElementById('p_monto').value),
        socio_id: isSocio ? document.getElementById('p_socio_id').value : null,
        fecha: document.getElementById('p_fecha').value || null
    };
    try {
        const res = await fetch(`${API_URL}/prestamos`, { method: 'POST', headers: { 'Content-Type': 'application/json' }, body: JSON.stringify(data) });
        const json = await res.json();
        if (!res.ok) throw new Error(json.detail);
        showAlert(json.msg);
        e.target.reset();
        loadPrestamos();
        loadDashboard();
    } catch (err) { showAlert(err.message, true); }
});

// --- EDITAR / ELIMINAR PRÉSTAMO ---
function abrirEditarPrestamo(id, solicitante, monto, tasa, estado) {
    document.getElementById('ep_loan_id').value = id;
    document.getElementById('ep_solicitante').value = solicitante;
    document.getElementById('ep_monto').value = monto;
    document.getElementById('ep_tasa').value = tasa.toFixed(2);
    document.getElementById('ep_estado').value = estado;
    document.getElementById('modal-edit-prestamo').classList.remove('hide');
}

function cerrarEditarPrestamo() {
    document.getElementById('modal-edit-prestamo').classList.add('hide');
}

document.getElementById('form-edit-prestamo').addEventListener('submit', async (e) => {
    e.preventDefault();
    const id = document.getElementById('ep_loan_id').value;
    const data = {
        solicitante: document.getElementById('ep_solicitante').value,
        monto: parseFloat(document.getElementById('ep_monto').value),
        tasa: parseFloat(document.getElementById('ep_tasa').value),
        estado: document.getElementById('ep_estado').value
    };
    try {
        const res = await fetch(`${API_URL}/prestamos/${id}`, { method: 'PUT', headers: { 'Content-Type': 'application/json' }, body: JSON.stringify(data) });
        const json = await res.json();
        if (!res.ok) throw new Error(json.detail);
        cerrarEditarPrestamo();
        showAlert(json.msg);
        loadPrestamos();
        loadDashboard();
    } catch (err) { showAlert(err.message, true); }
});

async function eliminarPrestamo(id) {
    if (!confirm('¿Estás seguro de que quieres eliminar este préstamo? ESTA ACCIÓN BORRARÁ TAMBIÉN TODOS LOS ABONOS RELACIONADOS.')) return;
    try {
        const res = await fetch(`${API_URL}/prestamos/${id}`, { method: 'DELETE' });
        const json = await res.json();
        if (!res.ok) throw new Error(json.detail);
        showAlert(json.msg);
        loadPrestamos();
        loadDashboard();
    } catch (err) { showAlert(err.message, true); }
}

function abrirAbonoModal(loanId, nombre) {
    document.getElementById('abono_loan_id').value = loanId;
    document.getElementById('abono_nombre').value = nombre;
    document.getElementById('abono_monto').value = '';
    document.getElementById('abono_fecha').value = '';
    loadAbonosHistory(loanId);
    document.getElementById('abono-modal').classList.remove('hide');
}

async function loadAbonosHistory(loanId) {
    try {
        const res = await fetch(`${API_URL}/prestamos/${loanId}/abonos`);
        const abonos = await res.json();
        let html = '';
        abonos.forEach(a => {
            html += `<tr>
                <td>${formatDate(a.date)}</td>
                <td class="text-right font-bold" style="color:#059669">${formatMoneda(a.amount)}</td>
                <td class="text-center">
                    <button onclick="abrirEditarAbono('${a.id}','${loanId}',${a.amount},'${a.date}')" class="text-xs bg-amber-50 text-amber-600 hover:bg-amber-100 px-2 py-1 rounded transition" title="Editar">
                        <i class="fa-solid fa-pen"></i>
                    </button>
                    <button onclick="eliminarAbono('${a.id}','${loanId}')" class="text-xs bg-red-50 text-red-500 hover:bg-red-100 px-2 py-1 rounded transition ml-1" title="Eliminar">
                        <i class="fa-solid fa-trash"></i>
                    </button>
                </td>
            </tr>`;
        });
        document.getElementById('abonos_history_body').innerHTML = html || '<tr><td colspan="3" class="text-center py-4 text-slate-400">Sin abonos registrados</td></tr>';
    } catch (e) { console.error("Error loading abonos", e); }
}

document.getElementById('form-abono').addEventListener('submit', async (e) => {
    e.preventDefault();
    const loanId = document.getElementById('abono_loan_id').value;
    const data = {
        loan_id: loanId,
        monto: parseFloat(document.getElementById('abono_monto').value),
        fecha: document.getElementById('abono_fecha').value || null
    };
    try {
        const res = await fetch(`${API_URL}/prestamos/abonos`, { method: 'POST', headers: { 'Content-Type': 'application/json' }, body: JSON.stringify(data) });
        const json = await res.json();
        if (!res.ok) throw new Error(json.detail);
        showAlert(json.msg);
        document.getElementById('abono_monto').value = '';
        document.getElementById('abono_fecha').value = '';
        loadAbonosHistory(loanId);
        loadPrestamos();
        loadDashboard();
    } catch (err) { showAlert(err.message, true); }
});

// --- EDITAR / ELIMINAR ABONO ---
function abrirEditarAbono(paymentId, loanId, monto, fecha) {
    document.getElementById('eab_payment_id').value = paymentId;
    document.getElementById('eab_loan_id').value = loanId;
    document.getElementById('eab_monto').value = monto;
    try { document.getElementById('eab_fecha').value = fecha.substring(0, 10); } catch(_) {}
    document.getElementById('modal-edit-abono').classList.remove('hide');
}
function cerrarEditarAbono() {
    document.getElementById('modal-edit-abono').classList.add('hide');
}

document.getElementById('form-edit-abono').addEventListener('submit', async (e) => {
    e.preventDefault();
    const paymentId = document.getElementById('eab_payment_id').value;
    const loanId = document.getElementById('eab_loan_id').value;
    const data = {
        monto: parseFloat(document.getElementById('eab_monto').value),
        fecha: document.getElementById('eab_fecha').value || null,
    };
    try {
        const res = await fetch(`${API_URL}/prestamos/abonos/${paymentId}`, {
            method: 'PUT', headers: { 'Content-Type': 'application/json' }, body: JSON.stringify(data)
        });
        const json = await res.json();
        if (!res.ok) throw new Error(json.detail);
        cerrarEditarAbono();
        showAlert(json.msg);
        loadAbonosHistory(loanId);
        loadPrestamos();
        loadDashboard();
    } catch (err) { showAlert(err.message, true); }
});

async function eliminarAbono(paymentId, loanId) {
    if (!confirm('¿Eliminar este abono permanentemente?')) return;
    try {
        const res = await fetch(`${API_URL}/prestamos/abonos/${paymentId}`, { method: 'DELETE' });
        const json = await res.json();
        if (!res.ok) throw new Error(json.detail);
        showAlert(json.msg);
        loadAbonosHistory(loanId);
        loadPrestamos();
        loadDashboard();
    } catch (err) { showAlert(err.message, true); }
}

// --- ACTIVIDADES (RIFAS) ---
// Tipo distribution rules
const TIPO_DIST = {
    rifa: { fondoPct: 0.5, label: '50% fondo / 50% ganador' },
    paseo: { fondoPct: 1.0, label: '100% al fondo' },
    actividad: { fondoPct: 0.8, label: '80% fondo / 20% otros' }
};

const TIPO_LABELS = {
    rifa: { text: 'Rifa', cls: 'badge-warning' },
    paseo: { text: 'Paseo', cls: 'badge badge-info' },
    actividad: { text: 'Actividad', cls: 'badge', style: 'background:#f3e8ff;color:#7c3aed' }
};

function onTipoActividad() {
    const tipo = document.getElementById('r_tipo').value;
    const dist = TIPO_DIST[tipo] || TIPO_DIST.actividad;
    document.getElementById('r_fondo_pct').value = dist.fondoPct;
    const fPct = Math.round(dist.fondoPct * 100);
    const gPct = 100 - fPct;
    document.getElementById('r_desc_fondo').textContent = `${fPct}%`;
    document.getElementById('r_desc_ganador').textContent = `${gPct}%`;
}

async function loadActividades() {
    try {
        const res = await fetch(`${API_URL}/actividades`);
        const act = await res.json();
        let htmlActs = '';
        act.forEach(a => {
            const tl = TIPO_LABELS[a.tipo] || { text: a.tipo, cls: 'badge', style: '' };
            const badge = `<span class="badge ${tl.cls}" style="${tl.style || ''}">${tl.text}</span>`;
            htmlActs += `<tr>
                <td>${formatDate(a.date)}</td>
                <td class="text-center">${badge}</td>
                <td class="text-slate-600">${a.descripcion || '—'}</td>
                <td class="text-right font-medium">${formatMoneda(a.total_recaudo)}</td>
                <td class="text-right font-bold" style="color:#059669">+ ${formatMoneda(a.fondo_amount)}</td>
                <td class="text-right text-slate-500">${a.winner_amount > 0 ? formatMoneda(a.winner_amount) : '—'}</td>
            </tr>`;
        });
        document.getElementById('actividades-body').innerHTML = htmlActs || `<tr><td colspan="6" class="text-center py-6 text-slate-400">No hay actividades registradas</td></tr>`;
    } catch (e) { console.error("Error cargando actividades", e); }
}

document.getElementById('form-actividad').addEventListener('submit', async (e) => {
    e.preventDefault();
    const data = {
        tipo: document.getElementById('r_tipo').value,
        descripcion: document.getElementById('r_descripcion').value,
        valor_recaudado: parseFloat(document.getElementById('r_monto').value),
        fondo_pct: parseFloat(document.getElementById('r_fondo_pct').value),
        fecha: document.getElementById('r_fecha').value || null
    };
    try {
        const res = await fetch(`${API_URL}/actividades`, { method: 'POST', headers: { 'Content-Type': 'application/json' }, body: JSON.stringify(data) });
        const json = await res.json();
        if (!res.ok) throw new Error(json.detail);
        showAlert(json.msg);
        e.target.reset();
        onTipoActividad(); // reset distribution display
        loadActividades();
        loadDashboard();
    } catch (err) { showAlert(err.message, true); }
});

// --- ADMIN ---
async function generarLiquidacion() {
    const box = document.getElementById('res_liquidacion');
    box.innerHTML = "Calculando..."; box.classList.remove('hide');
    const res = await fetch(`${API_URL}/admin/liquidacion`);
    const data = await res.json();
    box.innerHTML = data.reporte;
}

async function generarReporteMora() {
    const box = document.getElementById('res_mora');
    box.innerHTML = "Generando..."; box.classList.remove('hide');
    const res = await fetch(`${API_URL}/admin/reporte_mora`);
    const data = await res.json();
    box.innerHTML = data.reporte;
}

async function generarReporteCompleto() {
    try {
        const btn = document.querySelector('[onclick="generarReporteCompleto()"]');
        if (btn) { btn.disabled = true; btn.innerHTML = '<i class="fa-solid fa-spinner fa-spin mr-2"></i>Generando...'; }
        const res = await fetch(`${API_URL}/admin/reporte`);
        if (!res.ok) throw new Error("Error al generar el reporte");
        const d = await res.json();

        // Header summary
        document.getElementById('rpt_generado').textContent = `Generado el ${d.generado}`;
        document.getElementById('rpt_total_socios').textContent = d.resumen.total_socios_activos;
        document.getElementById('rpt_saldo').textContent = formatMoneda(d.fondo['Fondo Disponible (Bancolombia)']);
        document.getElementById('rpt_mora_count').textContent = d.resumen.socios_en_mora + d.resumen.socios_criticos;
        document.getElementById('rpt_creditos').textContent = formatMoneda(d.resumen.valor_prestado_pendiente);
        document.getElementById('rpt_valor_cupo').textContent = formatMoneda(d.valor_por_cupo);

        // Socios table  
        const mesNombre = {
            '01': 'Ene', '02': 'Feb', '03': 'Mar', '04': 'Abr', '05': 'May', '06': 'Jun',
            '07': 'Jul', '08': 'Ago', '09': 'Sep', '10': 'Oct', '11': 'Nov', '12': 'Dic'
        };
        let socHtml = '';
        (d.socios || []).forEach(s => {
            const estado = s.estado_pago;
            const ultimoPago = s.ultimo_aporte ? formatDate(s.ultimo_aporte) : 'Sin pagos';
            let badgeHtml = '';
            if (estado === 'al_dia') {
                badgeHtml = `<span class="badge badge-success">✔ Al Día</span>`;
            } else {
                const pendStr = (s.meses_pendientes || []).map(m => { const [y, mo] = m.split('-'); return (mesNombre[mo] || mo); }).join(', ');
                const cls = estado === 'critico' ? 'background:#fee2e2;color:#dc2626' : 'background:#fefce8;color:#b45309';
                const icon = estado === 'critico' ? '🚨' : '⚠️';
                badgeHtml = `<span class="badge" style="${cls}" title="Pendiente: ${pendStr}">${icon} ${s.num_pendientes} mes${s.num_pendientes > 1 ? 'es' : ''} pend.</span>`;
            }
            const mesesHtml = (s.meses_pagados || []).map(m => { const [y, mo] = m.split('-'); return `<span class="badge badge-info" style="font-size:10px">${mesNombre[mo] || mo}</span>`; }).join(' ') || '<span class="text-slate-400 text-xs">—</span>';
            socHtml += `<tr>
                <td class="font-medium">${s.nombre}</td>
                <td class="text-center"><span class="badge badge-info">${s.cupos}</span></td>
                <td class="text-right font-bold" style="color:#059669">${formatMoneda(s.total_aportado)}</td>
                <td class="text-center">${mesesHtml}</td>
                <td class="text-center text-slate-500 text-xs">${ultimoPago}</td>
                <td class="text-center">${badgeHtml}</td>
            </tr>`;
        });
        document.getElementById('rpt_socios_body').innerHTML = socHtml || '<tr><td colspan="6" class="text-center py-6 text-slate-400">Sin socios activos</td></tr>';

        // Préstamos table
        let presHtml = '';
        (d.prestamos_activos || []).forEach(p => {
            const pct = p.pct_pagado;
            const barColor = pct >= 70 ? '#059669' : pct >= 30 ? '#d97706' : '#dc2626';
            presHtml += `<tr>
                <td class="font-medium">${p.solicitante}</td>
                <td class="text-right font-bold" style="color:#dc2626">${formatMoneda(p.total_deuda)}</td>
                <td class="text-center" style="min-width:90px">
                    <div style="background:#f1f5f9;border-radius:20px;height:7px;overflow:hidden;margin:0 auto;width:80px">
                        <div style="height:100%;width:${pct}%;background:${barColor};border-radius:20px;transition:width 0.5s"></div>
                    </div>
                    <span class="text-xs text-slate-500 mt-0.5 block">${pct}%</span>
                </td>
                <td class="text-right font-bold" style="color:#d97706">${formatMoneda(p.pendiente)}</td>
            </tr>`;
        });
        document.getElementById('rpt_prestamos_body').innerHTML = presHtml || '<tr><td colspan="4" class="text-center py-6 text-slate-400">✔ Sin créditos activos</td></tr>';

        // Liquidación table
        let liqHtml = '';
        (d.liquidacion || []).forEach(l => {
            liqHtml += `<tr>
                <td class="font-medium">${l.nombre}</td>
                <td class="text-center"><span class="badge badge-info">${l.cupos}</span></td>
                <td class="text-right text-slate-600">${formatMoneda(l.aportado)}</td>
                <td class="text-right font-bold" style="color:#059669">${formatMoneda(l.total_recibe)}</td>
            </tr>`;
        });
        document.getElementById('rpt_liquidacion_body').innerHTML = liqHtml || '<tr><td colspan="4" class="text-center py-6 text-slate-400">Sin datos</td></tr>';

        // Show report, hide placeholder
        document.getElementById('reporte-placeholder').classList.add('hide');
        document.getElementById('reporte-content').classList.remove('hide');

        if (btn) { btn.disabled = false; btn.innerHTML = '<i class="fa-solid fa-chart-bar mr-2"></i>Generar Informe Completo'; }
    } catch (e) {
        showAlert(e.message, true);
    }
}

function exportarExcel() {
    // Redirigir al navegador para forzar la descarga del archivo binario
    window.open(`${API_URL}/admin/export`, '_blank');
}

// --- ELIMINAR REGISTROS ---
async function eliminarSocio(id) {
    if (!confirm("¿Estás seguro de que quieres eliminar a este socio permanentemente? (Esto borrará también sus aportes previos)")) return;
    try {
        const res = await fetch(`${API_URL}/participantes/${id}`, { method: 'DELETE' });
        const json = await res.json();
        if (!res.ok) throw new Error(json.detail);
        showAlert(json.msg);
        loadDashboard();
    } catch (err) { showAlert(err.message, true); }
}

async function eliminarAporte(fecha, pid) {
    if (!confirm('¿Borrar este aporte permanentemente?')) return;
    try {
        // encode the date to base64url to safely pass in URL
        const b64 = btoa(fecha).replace(/=/g, '').replace(/\+/g, '-').replace(/\//g, '_');
        const res = await fetch(`${API_URL}/aportes/${pid}/${b64}`, { method: 'DELETE' });
        const json = await res.json();
        if (!res.ok) throw new Error(json.detail);
        showAlert(json.msg);
        abrirDetallesSocio(pid);
        loadDashboard();
    } catch (err) { showAlert(err.message, true); }
}

// --- EDITAR SOCIO ---
function abrirEditarSocio(id, nombre, cupos, estado) {
    document.getElementById('ed_socio_id').value = id;
    document.getElementById('ed_socio_nombre').value = nombre;
    document.getElementById('ed_socio_cupos').value = cupos;
    document.getElementById('ed_socio_estado').value = estado || 'Activo';
    document.getElementById('modal-edit-socio').classList.remove('hide');
}
function cerrarEditarSocio() {
    document.getElementById('modal-edit-socio').classList.add('hide');
}
document.getElementById('form-edit-socio').addEventListener('submit', async (e) => {
    e.preventDefault();
    const id = document.getElementById('ed_socio_id').value;
    const data = {
        nombre: document.getElementById('ed_socio_nombre').value,
        cupos: parseInt(document.getElementById('ed_socio_cupos').value),
        estado: document.getElementById('ed_socio_estado').value,
    };
    try {
        const res = await fetch(`${API_URL}/participantes/${id}`, {
            method: 'PUT', headers: { 'Content-Type': 'application/json' }, body: JSON.stringify(data)
        });
        const json = await res.json();
        if (!res.ok) throw new Error(json.detail);
        cerrarEditarSocio();
        showAlert(json.msg);
        loadDashboard();
        loadDirectorio();
    } catch (err) { showAlert(err.message, true); }
});

// --- EDITAR APORTE ---
function abrirEditarAporte(pid, fecha, mes, monto) {
    document.getElementById('ea_participant_id').value = pid;
    document.getElementById('ea_original_date').value = fecha;
    document.getElementById('ea_monto').value = monto;
    document.getElementById('ea_mes').value = mes || '2026-01';
    // pre-fill date input with YYYY-MM-DD from ISO date
    try { document.getElementById('ea_fecha').value = fecha.substring(0, 10); } catch (_) { }
    document.getElementById('modal-edit-aporte').classList.remove('hide');
}
function cerrarEditarAporte() {
    document.getElementById('modal-edit-aporte').classList.add('hide');
}
document.getElementById('form-edit-aporte').addEventListener('submit', async (e) => {
    e.preventDefault();
    const pid = document.getElementById('ea_participant_id').value;
    const originalDate = document.getElementById('ea_original_date').value;
    const b64 = btoa(originalDate).replace(/=/g, '').replace(/\+/g, '-').replace(/\//g, '_');
    const data = {
        monto: parseFloat(document.getElementById('ea_monto').value),
        mes: document.getElementById('ea_mes').value,
        fecha: document.getElementById('ea_fecha').value || null,
    };
    try {
        const res = await fetch(`${API_URL}/aportes/${pid}/${b64}`, {
            method: 'PUT', headers: { 'Content-Type': 'application/json' }, body: JSON.stringify(data)
        });
        const json = await res.json();
        if (!res.ok) throw new Error(json.detail);
        cerrarEditarAporte();
        showAlert(json.msg);
        abrirDetallesSocio(pid);
        loadDashboard();
    } catch (err) { showAlert(err.message, true); }
});

// INIT
loadDashboard();

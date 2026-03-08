from fastapi import FastAPI, HTTPException, File, UploadFile, Form
from fastapi.responses import StreamingResponse, FileResponse
from fastapi.middleware.cors import CORSMiddleware
from fastapi.staticfiles import StaticFiles
from pydantic import BaseModel
import os
import shutil
from datetime import datetime
from typing import Optional
from manager import NatilleraManager

app = FastAPI(title="API Natillera La Unión")

# Permitir CORS para que el frontend (HTML/JS) se comunique sin problemas
app.add_middleware(
    CORSMiddleware,
    allow_origins=["*"],
    allow_credentials=True,
    allow_methods=["*"],
    allow_headers=["*"],
)

# Servir los uploads como estáticos
os.makedirs("uploads", exist_ok=True)
app.mount("/uploads", StaticFiles(directory="uploads"), name="uploads")

# Servir el frontend
@app.get("/")
def serve_frontend():
    return FileResponse(os.path.join("frontend", "index.html"))

app.mount("/frontend", StaticFiles(directory="frontend"), name="frontend")

mng = NatilleraManager()

# --- MODELOS PYDANTIC ---
class ParticipanteIn(BaseModel):
    id: str
    nombre: str
    cupos: int = 1

class PrestamoIn(BaseModel):
    monto: float
    solicitante: str
    es_socio: bool
    socio_id: Optional[str] = None
    fecha: Optional[str] = None

class AbonoIn(BaseModel):
    loan_id: str
    monto: float
    fecha: Optional[str] = None

class RetiroIn(BaseModel):
    participante_id: str
    monto: float

class ActivityIn(BaseModel):
    tipo: str           # 'rifa' | 'paseo' | 'actividad'
    descripcion: str
    valor_recaudado: float
    fondo_pct: float    # 0.0 to 1.0 — portion going to the fund
    fecha: Optional[str] = None

# Keep old alias for backward compat
class RifaIn(BaseModel):
    valor_recaudado: float

# --- ENDPOINTS ---
@app.get("/api/dashboard")
def get_dashboard():
    mng.load_data()
    return mng.get_fondo_comun_total()

@app.get("/api/participantes")
def get_participantes():
    mng.load_data()
    result = []
    expected_months = mng.get_expected_months()
    for p in mng.participants.values():
        total_ahorrado = mng.get_participant_total_contributions(p.id)
        status = mng.get_payment_status(p.id)
        result.append({
            "id": p.id,
            "nombre": p.name,
            "cupos": p.cupos,
            "estado": p.estado.strip(),
            "ingreso": p.fecha_ingreso,
            "total_aportado": total_ahorrado,
            "estado_pago": status["estado_pago"],
            "meses_pagados": status["meses_pagados"],
            "meses_pendientes": status["meses_pendientes"],
            "num_pendientes": status["num_pendientes"],
        })
    return sorted(result, key=lambda x: x["num_pendientes"], reverse=True)

@app.post("/api/participantes")
def add_participante(data: ParticipanteIn):
    try:
        mng.add_participant(data.id, data.nombre, data.cupos)
        return {"msg": "Participante agregado exitosamente."}
    except Exception as e:
        raise HTTPException(status_code=400, detail=str(e))

@app.get("/api/participantes/{participant_id}/detalles")
def get_participante_detalles(participant_id: str):
    mng.load_data()
    if participant_id not in mng.participants:
        raise HTTPException(status_code=404, detail="Participante no encontrado")
        
    p = mng.participants[participant_id]
    aportes = [c.__dict__ for c in mng.contributions if c.participant_id == participant_id]
    aportes = []
    for c in mng.contributions:
        if c.participant_id == participant_id:
            aportes.append({"amount": c.amount, "date": c.date, "soporte": c.soporte, "mes": c.mes})
    prestamos = [l.__dict__ for l in mng.loans if l.applicant_name == p.name]
    status = mng.get_payment_status(participant_id)
    
    return {
        "socio": {
            "id": p.id,
            "nombre": p.name,
            "cupos": p.cupos,
            "estado": p.estado.strip(),
            "ingreso": p.fecha_ingreso,
            "total_aportado": sum(a["amount"] for a in aportes),
            "estado_pago": status["estado_pago"],
            "meses_pagados": status["meses_pagados"],
            "meses_pendientes": status["meses_pendientes"],
        },
        "aportes": sorted(aportes, key=lambda x: x["date"], reverse=True),
        "prestamos": prestamos
    }

@app.delete("/api/participantes/{participant_id}")
def delete_participante(participant_id: str):
    try:
        mng.delete_participant(participant_id)
        return {"msg": "Participante eliminado exitosamente."}
    except Exception as e:
        raise HTTPException(status_code=400, detail=str(e))

class ParticipanteUpdateIn(BaseModel):
    nombre: Optional[str] = None
    cupos: Optional[int] = None
    estado: Optional[str] = None

@app.put("/api/participantes/{participant_id}")
def update_participante(participant_id: str, data: ParticipanteUpdateIn):
    try:
        mng.load_data()
        p = mng.update_participant(participant_id, name=data.nombre, cupos=data.cupos, estado=data.estado)
        return {"msg": "Participante actualizado.", "id": p.id, "nombre": p.name, "cupos": p.cupos, "estado": p.estado}
    except Exception as e:
        raise HTTPException(status_code=400, detail=str(e))

class AporteUpdateIn(BaseModel):
    monto: Optional[float] = None
    mes: Optional[str] = None       # YYYY-MM
    fecha: Optional[str] = None     # ISO date string

@app.put("/api/aportes/{participant_id}/{date_b64}")
def update_aporte(participant_id: str, date_b64: str, data: AporteUpdateIn):
    """Edit an existing aporte. date_b64 is the original date (base64url-encoded to avoid path issues)."""
    import base64
    try:
        # Add padding back (JS strips '=' chars)
        padded = date_b64 + '==' 
        original_date = base64.urlsafe_b64decode(padded.encode()).decode()
        mng.load_data()
        mng.update_contribution(participant_id, original_date, new_amount=data.monto, new_mes=data.mes, new_fecha=data.fecha)
        return {"msg": "Aporte actualizado correctamente."}
    except Exception as e:
        raise HTTPException(status_code=400, detail=str(e))

@app.delete("/api/aportes/{participant_id}/{date_b64}")
def delete_aporte(participant_id: str, date_b64: str):
    """Delete an aporte. date_b64 is the original date (base64url-encoded)."""
    import base64
    try:
        padded = date_b64 + '=='
        original_date = base64.urlsafe_b64decode(padded.encode()).decode()
        mng.load_data()
        mng.delete_contribution(original_date, participant_id)
        return {"msg": "Aporte eliminado."}
    except Exception as e:
        raise HTTPException(status_code=400, detail=str(e))



@app.post("/api/aportes")
async def add_aporte(
    participante_id: str = Form(...),
    monto: float = Form(...),
    fecha: Optional[str] = Form(None),
    mes: Optional[str] = Form(None),  # YYYY-MM e.g. '2026-01'
    soporte: Optional[UploadFile] = File(None)
):
    try:
        soporte_path = None
        if soporte and soporte.filename:
            file_extension = soporte.filename.split(".")[-1]
            unique_filename = f"{participante_id}_{datetime.now().strftime('%Y%m%d%H%M%S')}.{file_extension}"
            file_path = os.path.join("uploads", unique_filename)
            with open(file_path, "wb") as buffer:
                shutil.copyfileobj(soporte.file, buffer)
            soporte_path = f"/uploads/{unique_filename}"

        mng.add_contribution(participante_id, monto, fecha, soporte=soporte_path, mes=mes)
        return {"msg": "Aporte registrado correctamente."}
    except Exception as e:
        raise HTTPException(status_code=400, detail=str(e))

@app.get("/api/aportes/ultimos")
def get_ultimos_aportes():
    mng.load_data()
    aportes = []
    for c in sorted(mng.contributions, key=lambda x: x.date, reverse=True)[:10]:
        nombre = mng.participants[c.participant_id].name if c.participant_id in mng.participants else "Desconocido"
        aportes.append({
            "fecha": c.date,
            "participante_id": c.participant_id,
            "participante": nombre,
            "monto": c.amount
        })
    return aportes

class DeleteAporteIn(BaseModel):
    fecha: str
    participante_id: str

@app.delete("/api/aportes/eliminar")
def delete_aporte(data: DeleteAporteIn):
    try:
        mng.delete_contribution(data.fecha, data.participante_id)
        return {"msg": "Aporte eliminado."}
    except Exception as e:
        raise HTTPException(status_code=400, detail=str(e))

@app.get("/api/prestamos")
def get_prestamos():
    mng.load_data()
    return mng.loans

@app.post("/api/prestamos")
def add_prestamo(data: PrestamoIn):
    try:
        prestamo = mng.add_loan(data.monto, data.solicitante, data.es_socio, data.socio_id, data.fecha)
        return {"msg": f"Préstamo a {data.solicitante} registrado exitosamente a una tasa del {prestamo.interest_rate * 100}%."}
    except Exception as e:
        raise HTTPException(status_code=400, detail=str(e))

class PrestamoUpdateIn(BaseModel):
    monto: Optional[float] = None
    solicitante: Optional[str] = None
    tasa: Optional[float] = None       # e.g. 0.10
    estado: Optional[str] = None       # "Active" or "Paid"

@app.put("/api/prestamos/{loan_id}")
def update_prestamo(loan_id: str, data: PrestamoUpdateIn):
    try:
        mng.load_data()
        loan = mng.update_loan(loan_id, amount=data.monto, applicant_name=data.solicitante,
                               interest_rate=data.tasa, status=data.estado)
        return {"msg": "Préstamo actualizado.", "status": loan.status}
    except Exception as e:
        raise HTTPException(status_code=400, detail=str(e))

@app.delete("/api/prestamos/{loan_id}")
def delete_prestamo(loan_id: str):
    try:
        mng.load_data()
        mng.delete_loan(loan_id)
        return {"msg": "Préstamo eliminado."}
    except Exception as e:
        raise HTTPException(status_code=400, detail=str(e))

@app.post("/api/prestamos/abonos")
def add_abono(data: AbonoIn):
    try:
        loan = mng.add_loan_payment(data.loan_id, data.monto, data.fecha)
        return {"msg": f"Abono de ${data.monto:,.0f} registrado exitosamente."}
    except Exception as e:
        raise HTTPException(status_code=400, detail=str(e))

@app.get("/api/prestamos/{loan_id}/abonos")
def get_abonos(loan_id: str):
    mng.load_data()
    payments = mng.get_loan_payments(loan_id)
    return [{"id": p.id, "loan_id": p.loan_id, "amount": p.amount, "date": p.date} for p in payments]

class AbonoUpdateIn(BaseModel):
    monto: Optional[float] = None
    fecha: Optional[str] = None

@app.put("/api/prestamos/abonos/{payment_id}")
def update_abono(payment_id: str, data: AbonoUpdateIn):
    try:
        mng.load_data()
        mng.update_loan_payment(payment_id, new_amount=data.monto, new_fecha=data.fecha)
        return {"msg": "Abono actualizado correctamente."}
    except Exception as e:
        raise HTTPException(status_code=400, detail=str(e))

@app.delete("/api/prestamos/abonos/{payment_id}")
def delete_abono(payment_id: str):
    try:
        mng.load_data()
        mng.delete_loan_payment(payment_id)
        return {"msg": "Abono eliminado."}
    except Exception as e:
        raise HTTPException(status_code=400, detail=str(e))

@app.get("/api/actividades")
def get_actividades():
    mng.load_data()
    # Combine old raffles (backward compat) and new activities
    old = [{"id": r.id, "tipo": "rifa", "descripcion": "Rifa", "total_recaudo": r.total_recaudo,
            "fondo_pct": 0.5, "fondo_amount": r.fondo_amount, "winner_amount": r.winner_amount, "date": r.date}
           for r in mng.raffles]
    new = [a.__dict__ for a in mng.activities]
    return sorted(old + new, key=lambda x: x["date"], reverse=True)

@app.post("/api/actividades")
def add_actividad(data: ActivityIn):
    try:
        act = mng.add_activity(data.tipo, data.descripcion, data.valor_recaudado, data.fondo_pct, data.fecha)
        tipo_labels = {"rifa": "Rifa", "paseo": "Paseo", "actividad": "Actividad"}
        label = tipo_labels.get(data.tipo, data.tipo.capitalize())
        return {"msg": f"{label} registrada. Fondo: ${act.fondo_amount:,.0f}, Ganador/Otros: ${act.winner_amount:,.0f}"}
    except Exception as e:
        raise HTTPException(status_code=400, detail=str(e))

@app.get("/api/admin/liquidacion")
def get_liquidacion():
    mng.load_data()
    return {"reporte": mng.calcular_liquidacion()}

@app.get("/api/admin/reporte_mora")
def get_reporte_mora():
    mng.load_data()
    return {"reporte": mng.report_quien_debe()}

@app.get("/api/admin/reporte")
def get_reporte_completo():
    mng.load_data()
    return mng.report_resumen_completo()

@app.get("/api/admin/export")
def export_to_excel():
    mng.load_data()
    try:
        excel_file = mng.export_excel()
        return StreamingResponse(
            excel_file,
            media_type="application/vnd.openxmlformats-officedocument.spreadsheetml.sheet",
            headers={"Content-Disposition": "attachment; filename=natillera_export.xlsx"}
        )
    except Exception as e:
        raise HTTPException(status_code=500, detail=str(e))

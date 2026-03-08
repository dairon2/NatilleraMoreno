import json
import os
import uuid
import pandas as pd
from io import BytesIO
from datetime import datetime, timedelta
from typing import List, Dict, Optional

from models import Participant, Contribution, Loan, LoanPayment, Raffle, Activity, WithdrawalRequest

DB_FILE = "natillera_db.json"

class NatilleraManager:
    def __init__(self, db_path=DB_FILE):
        self.db_path = db_path
        self.participants: Dict[str, Participant] = {}
        self.contributions: List[Contribution] = []
        self.loans: List[Loan] = []
        self.raffles: List[Raffle] = []
        self.activities: List[Activity] = []
        self.loan_payments: List[LoanPayment] = []  # Individual abonos a préstamos
        self.withdrawals: List[WithdrawalRequest] = []
        self.fondo_comun_base: float = 0.0
        self.load_data()

    def load_data(self):
        if os.path.exists(self.db_path):
            with open(self.db_path, "r", encoding="utf-8") as f:
                data = json.load(f)
                self.participants = {k: Participant(**v) for k, v in data.get("participants", {}).items()}
                # Sanitize estado field in case it has stray whitespace
                for p in self.participants.values():
                    p.estado = p.estado.strip()
                self.contributions = [Contribution(**v) for v in data.get("contributions", [])]
                self.loans = [Loan(**v) for v in data.get("loans", [])]
                self.raffles = [Raffle(**v) for v in data.get("raffles", [])]
                self.activities = [Activity(**v) for v in data.get("activities", [])]
                self.loan_payments = [LoanPayment(**v) for v in data.get("loan_payments", [])]
                self.withdrawals = [WithdrawalRequest(**v) for v in data.get("withdrawals", [])]
                self.fondo_comun_base = data.get("fondo_comun_base", 0.0)

    def save_data(self):
        data = {
            "participants": {k: v.__dict__ for k, v in self.participants.items()},
            "contributions": [v.__dict__ for v in self.contributions],
            "loans": [v.__dict__ for v in self.loans],
            "raffles": [v.__dict__ for v in self.raffles],
            "activities": [v.__dict__ for v in self.activities],
            "loan_payments": [v.__dict__ for v in self.loan_payments],
            "withdrawals": [v.__dict__ for v in self.withdrawals],
            "fondo_comun_base": self.fondo_comun_base
        }
        with open(self.db_path, "w", encoding="utf-8") as f:
            json.dump(data, f, indent=4)

    # --- Participantes ---
    def add_participant(self, participant_id: str, name: str, cupos: int = 1):
        if participant_id in self.participants:
            raise ValueError(f"El participante con ID {participant_id} ya existe.")
        p = Participant(id=participant_id, name=name, cupos=cupos)
        self.participants[participant_id] = p
        self.save_data()
        return p

    def delete_participant(self, participant_id: str):
        if participant_id in self.participants:
            del self.participants[participant_id]
            # También eliminamos aportes, préstamos, retiros asociados
            self.contributions = [c for c in self.contributions if c.participant_id != participant_id]
            self.withdrawals = [w for w in self.withdrawals if w.participant_id != participant_id]
            self.save_data()
            return True
        raise ValueError("Participante no encontrado")

    def get_participant_total_contributions(self, participant_id: str) -> float:
        return sum(c.amount for c in self.contributions if c.participant_id == participant_id)

    # --- Aportes ---
    def add_contribution(self, participant_id: str, amount: float, date_str: str = None, soporte: str = None, mes: str = None):
        if participant_id not in self.participants:
            raise ValueError("Participante no existe.")
        
        p = self.participants[participant_id]
        if p.estado != "Activo":
            raise ValueError(f"El participante está {p.estado}.")

        dt_now = datetime.fromisoformat(date_str) if date_str else datetime.now()
        day = dt_now.day
        
        # Regla: Pago debe ser entre el día 15 y el 5 del mes siguiente
        if not (day >= 15 or day <= 5):
            raise ValueError("Los pagos solo se permiten entre el 15 y el 5 de cada mes.")

        # Si no se especifica el mes, inferirlo de la fecha del pago
        if not mes:
            mes = dt_now.strftime("%Y-%m")

        c = Contribution(participant_id=participant_id, amount=amount, date=dt_now.isoformat(), soporte=soporte, mes=mes)
        self.contributions.append(c)
        self.save_data()
        return c

    def delete_contribution(self, date_str: str, participant_id: str):
        initial_count = len(self.contributions)
        self.contributions = [c for c in self.contributions if not (c.date == date_str and c.participant_id == participant_id)]
        if len(self.contributions) < initial_count:
            self.save_data()
            return True
        raise ValueError("Aporte no encontrado")

    def update_participant(self, participant_id: str, name: str = None, cupos: int = None, estado: str = None):
        if participant_id not in self.participants:
            raise ValueError("Participante no encontrado")
        p = self.participants[participant_id]
        if name is not None:
            p.name = name.strip()
        if cupos is not None:
            p.cupos = cupos
        if estado is not None:
            p.estado = estado.strip()
        self.save_data()
        return p

    def update_contribution(self, participant_id: str, original_date: str, new_amount: float = None, new_mes: str = None, new_fecha: str = None):
        """Editar un aporte existente por participant_id + fecha original."""
        c = next((c for c in self.contributions if c.participant_id == participant_id and c.date == original_date), None)
        if not c:
            raise ValueError("Aporte no encontrado")
        if new_amount is not None:
            c.amount = new_amount
        if new_mes is not None:
            c.mes = new_mes
        if new_fecha is not None:
            try:
                c.date = datetime.fromisoformat(new_fecha).isoformat()
            except ValueError:
                raise ValueError("Formato de fecha inválido")
        self.save_data()
        return c


    # --- Préstamos (Regla 9.2) ---
    def add_loan(self, amount: float, applicant_name: str, is_partner: bool, participant_id: Optional[str] = None, date_str: str = None):
        if is_partner:
            if not participant_id or participant_id not in self.participants:
                raise ValueError("Se requiere un ID de socio válido para préstamos a socios.")
            interest_rate = 0.10
        else:
            interest_rate = 0.15

        l_id = str(uuid.uuid4())
        dt_now = datetime.fromisoformat(date_str) if date_str else datetime.now()
        loan = Loan(id=l_id, amount=amount, applicant_name=applicant_name, is_partner=is_partner, interest_rate=interest_rate, start_date=dt_now.isoformat())
        self.loans.append(loan)
        self.save_data()
        return loan

    def update_loan(self, loan_id: str, amount: float = None, applicant_name: str = None,
                    interest_rate: float = None, status: str = None):
        loan = next((l for l in self.loans if l.id == loan_id), None)
        if not loan:
            raise ValueError("Préstamo no encontrado")
        if amount is not None:
            loan.amount = amount
        if applicant_name is not None:
            loan.applicant_name = applicant_name.strip()
        if interest_rate is not None:
            loan.interest_rate = interest_rate
        if status is not None:
            loan.status = status.strip()
            if status == "Paid":
                total_deuda = loan.amount + (loan.amount * loan.interest_rate)
                loan.paid_amount = total_deuda
        self.save_data()
        return loan

    def delete_loan(self, loan_id: str):
        loan = next((l for l in self.loans if l.id == loan_id), None)
        if not loan:
            raise ValueError("Préstamo no encontrado")
        self.loans = [l for l in self.loans if l.id != loan_id]
        self.loan_payments = [p for p in self.loan_payments if p.loan_id != loan_id]
        self.save_data()
        return True

    def add_loan_payment(self, loan_id: str, amount: float, date_str: str = None):
        loan = next((l for l in self.loans if l.id == loan_id), None)
        if not loan:
            raise ValueError("Préstamo no encontrado")
        
        dt_now = datetime.fromisoformat(date_str) if date_str else datetime.now()
        payment = LoanPayment(
            id=str(uuid.uuid4()),
            loan_id=loan_id,
            amount=amount,
            date=dt_now.isoformat()
        )
        self.loan_payments.append(payment)
        self._recalc_loan_paid(loan_id)
        self.save_data()
        return loan

    def _recalc_loan_paid(self, loan_id: str):
        """Recalcula paid_amount del préstamo a partir de los abonos individuales."""
        loan = next((l for l in self.loans if l.id == loan_id), None)
        if not loan:
            return
        loan.paid_amount = sum(p.amount for p in self.loan_payments if p.loan_id == loan_id)
        total_deuda = loan.amount + (loan.amount * loan.interest_rate)
        loan.status = "Paid" if loan.paid_amount >= total_deuda else "Active"

    def update_loan_payment(self, payment_id: str, new_amount: float = None, new_fecha: str = None):
        """Editar un abono existente."""
        p = next((p for p in self.loan_payments if p.id == payment_id), None)
        if not p:
            raise ValueError("Abono no encontrado")
        if new_amount is not None:
            p.amount = new_amount
        if new_fecha is not None:
            p.date = datetime.fromisoformat(new_fecha).isoformat()
        self._recalc_loan_paid(p.loan_id)
        self.save_data()
        return p

    def delete_loan_payment(self, payment_id: str):
        """Eliminar un abono y recalcular el préstamo."""
        p = next((p for p in self.loan_payments if p.id == payment_id), None)
        if not p:
            raise ValueError("Abono no encontrado")
        loan_id = p.loan_id
        self.loan_payments = [x for x in self.loan_payments if x.id != payment_id]
        self._recalc_loan_paid(loan_id)
        self.save_data()
        return True

    def get_loan_payments(self, loan_id: str) -> list:
        """Retorna los abonos individuales de un préstamo."""
        return sorted(
            [p for p in self.loan_payments if p.loan_id == loan_id],
            key=lambda x: x.date, reverse=True
        )

    # --- Utilidades de Mes ---
    INICIO_NATILLERA = datetime(2026, 1, 1)  # La natillera inició en Enero 2026

    def get_expected_months(self, as_of: datetime = None) -> list:
        """Retorna la lista de meses (YYYY-MM) que se esperan pagados hasta hoy."""
        now = as_of or datetime.now()
        months = []
        cur = self.INICIO_NATILLERA
        while (cur.year, cur.month) <= (now.year, now.month):
            months.append(cur.strftime("%Y-%m"))
            if cur.month == 12:
                cur = cur.replace(year=cur.year + 1, month=1)
            else:
                cur = cur.replace(month=cur.month + 1)
        return months

    def get_paid_months(self, participant_id: str) -> set:
        """Retorna el set de meses pagados por el participante.
        Si el aporte tiene campo 'mes', lo usa; si no, lo infiere de la fecha del aporte.
        """
        paid = set()
        for c in self.contributions:
            if c.participant_id != participant_id:
                continue
            if c.mes:
                paid.add(c.mes)
            else:
                # Inferir mes de la fecha del aporte
                try:
                    paid.add(datetime.fromisoformat(c.date).strftime("%Y-%m"))
                except Exception:
                    pass
        return paid

    def get_payment_status(self, participant_id: str) -> dict:
        """Calcula el estado de pago basado en meses esperados vs meses pagados."""
        expected = self.get_expected_months()
        paid = self.get_paid_months(participant_id)
        missing = [m for m in expected if m not in paid]
        num_missing = len(missing)

        if num_missing == 0:
            estado = "al_dia"
        elif num_missing == 1:
            estado = "mora"
        else:
            estado = "critico"

        return {
            "estado_pago": estado,
            "meses_esperados": expected,
            "meses_pagados": sorted(paid),
            "meses_pendientes": missing,
            "num_pendientes": num_missing,
        }

    # --- Gestión de Mora (Regla 6) ---
    def check_moras(self):
        """Retorna listas de participantes en mora y candidatos a expulsión basado en meses."""
        alerts = []
        expulsions_candidates = []

        for p_id, p in self.participants.items():
            if p.estado != "Activo":
                continue
            status = self.get_payment_status(p_id)
            n = status["num_pendientes"]
            if n == 1:
                alerts.append({"id": p_id, "name": p.name, "months_pending": n, "pending": status["meses_pendientes"]})
            elif n >= 2:
                expulsions_candidates.append({"id": p_id, "name": p.name, "months_pending": n, "pending": status["meses_pendientes"]})

        return alerts, expulsions_candidates


    def expel_participant(self, participant_id: str):
        if participant_id not in self.participants:
            raise ValueError("Socio no encontrado")
        p = self.participants[participant_id]
        p.estado = "Expulsado"
        # Regla 6: Pierde intereses acumulados (solo le queda el capital para devolver luego)
        self.save_data()

    # --- Retiros (Regla 7) ---
    def request_withdrawal(self, participant_id: str, amount: float):
        if participant_id not in self.participants:
            raise ValueError("Socio no encontrado")
        
        total_ahorrado = self.get_participant_total_contributions(participant_id)
        if amount > total_ahorrado:
            raise ValueError("No puede retirar más del capital aportado.")

        req_id = str(uuid.uuid4())
        req = WithdrawalRequest(id=req_id, participant_id=participant_id, amount=amount)
        self.withdrawals.append(req)
        self.save_data()
        return req

    def process_withdrawal_availability(self):
        """Verifica qué retiros pueden ser aprobados (> 14 días)"""
        now = datetime.now()
        available = []
        for req in self.withdrawals:
            if req.status == "Pending":
                req_date = datetime.fromisoformat(req.request_date)
                if (now - req_date).days >= 14:
                    available.append(req)
        return available

    # --- Actividades (Rifas, Paseos, Otras) ---
    def add_activity(self, tipo: str, descripcion: str, total_recaudo: float, fondo_pct: float, date_str: str = None):
        """Registra una actividad generadora de ingresos.
        tipo: 'rifa' | 'paseo' | 'actividad'
        fondo_pct: proporción que va al fondo (ej: 0.5 para rifa, 1.0 para paseo)
        """
        a_id = str(uuid.uuid4())
        dt = datetime.fromisoformat(date_str) if date_str else datetime.now()
        act = Activity(
            id=a_id, tipo=tipo, descripcion=descripcion,
            total_recaudo=total_recaudo, fondo_pct=fondo_pct,
            date=dt.isoformat()
        )
        self.activities.append(act)
        self.save_data()
        return act

    # Backward compat: old raffl endpoint still used in DB
    def add_raffle(self, total_recaudo: float):
        return self.add_activity('rifa', 'Rifa', total_recaudo, 0.5)

    # --- Fondo Común y Reportes ---
    def get_fondo_comun_total(self):
        total_aportes = sum(c.amount for c in self.contributions)
        total_intereses_prestamos = sum(l.paid_amount - l.amount for l in self.loans if l.paid_amount > l.amount)
        # Ingresos de actividades (rifas, paseos, otras) — solo la parte que va al fondo
        total_fondo_actividades = (
            sum(r.fondo_amount for r in self.raffles) +
            sum(a.fondo_amount for a in self.activities)
        )
        total_retiros = sum(w.amount for w in self.withdrawals if w.status == "Completed")
        total_prestado_activo = sum(l.amount - l.paid_amount for l in self.loans if l.status == "Active")

        # Pendiente por cobrar = capital pendiente + intereses no cobrados aún
        prestamos_por_cobrar = sum(
            (l.amount * (1 + l.interest_rate)) - l.paid_amount
            for l in self.loans if l.status == "Active"
        )

        ganancias_totales = total_intereses_prestamos + total_fondo_actividades

        fondo_liquid = (total_aportes + ganancias_totales) - total_retiros - total_prestado_activo
        return {
            "Total Aportes": total_aportes,
            "Total Intereses": total_intereses_prestamos,
            "Total Actividades": total_fondo_actividades,
            "Ganancias (Intereses + Actividades)": ganancias_totales,
            "Prestamos por Cobrar": prestamos_por_cobrar,
            "Dinero Prestado": total_prestado_activo,
            "Fondo Disponible (Bancolombia)": fondo_liquid,
        }


    def report_quien_debe(self):
        alerts, expulsions = self.check_moras()
        report = "🚨 *Reporte de Mora - Natillera La Unión* 🚨\n\n"
        if alerts:
            report += "*Atrasos (30-60 días):*\n"
            for a in alerts:
                report += f"• {a['name']} ({a['days']} días)\n"
        if expulsions:
            report += "\n*Candidatos a Expulsión (>60 días):*\n"
            for e in expulsions:
                report += f"• {e['name']} ({e['days']} días) - ¡Pasar a votación!\n"
                
        if not alerts and not expulsions:
            report += "Todos están al día con sus aportes. ¡Excelente!"
        return report

    def calcular_liquidacion(self):
        total_cupos = sum(p.cupos for p in self.participants.values() if p.estado == "Activo")
        if total_cupos == 0:
            return "No hay socios activos para liquidar."
            
        estado_fondo = self.get_fondo_comun_total()
        fondo_total_teorico = (estado_fondo["Total Aportes"] + 
                               estado_fondo["Total Intereses"] + 
                               estado_fondo["Total Rifas"]) - sum(w.amount for w in self.withdrawals if w.status == "Completed")
                               
        valor_por_cupo = fondo_total_teorico / total_cupos

        report = f"💰 *Liquidación Final (07-Dic-2025)* 💰\n"
        report += f"Fondo Total a Repartir: ${fondo_total_teorico:,.2f}\n"
        report += f"Valor por Cupo: ${valor_por_cupo:,.2f}\n\n"
        
        for p_id, p in self.participants.items():
            if p.estado == "Activo":
                capital_aportado = self.get_participant_total_contributions(p_id)
                total_recibe = valor_por_cupo * p.cupos
                rendimiento = total_recibe - capital_aportado
                report += f"👤 {p.name}:\n   Cupos: {p.cupos}\n   Capital: ${capital_aportado:,.2f}\n   Rendimiento: ${rendimiento:,.2f}\n   *Total a Recibir: ${total_recibe:,.2f}*\n\n"

        return report

    def report_resumen_completo(self):
        """Genera un reporte completo y estructurado del estado de la natillera."""
        now = datetime.now()
        estado_fondo = self.get_fondo_comun_total()

        # --- Estado por Socio ---
        socios_data = []
        for p_id, p in self.participants.items():
            if p.estado != "Activo":
                continue
            aportes_socio = sorted(
                [c for c in self.contributions if c.participant_id == p_id],
                key=lambda x: x.date, reverse=True
            )
            total_aportado = sum(c.amount for c in aportes_socio)
            status = self.get_payment_status(p_id)

            socios_data.append({
                "id": p_id,
                "nombre": p.name,
                "cupos": p.cupos,
                "total_aportado": total_aportado,
                "num_aportes": len(aportes_socio),
                "ultimo_aporte": aportes_socio[0].date if aportes_socio else None,
                "meses_pagados": status["meses_pagados"],
                "meses_pendientes": status["meses_pendientes"],
                "num_pendientes": status["num_pendientes"],
                "estado_pago": status["estado_pago"],
            })

        socios_data.sort(key=lambda x: x["num_pendientes"], reverse=True)

        # --- Préstamos Activos ---
        prestamos_activos = []
        for l in self.loans:
            if l.status == "Active":
                total_deuda = l.amount + (l.amount * l.interest_rate)
                pendiente = total_deuda - l.paid_amount
                pct_pagado = round((l.paid_amount / total_deuda) * 100, 1) if total_deuda > 0 else 0
                prestamos_activos.append({
                    "solicitante": l.applicant_name,
                    "monto_prestado": l.amount,
                    "total_deuda": total_deuda,
                    "abonado": l.paid_amount,
                    "pendiente": pendiente,
                    "pct_pagado": pct_pagado,
                    "is_partner": l.is_partner,
                    "fecha": l.start_date,
                })

        # --- Liquidación CORRECTA ---
        # Regla: cada socio recibe exactamente su capital aportado +
        # una parte igual de los ingresos extra (intereses + actividades).
        num_socios_activos = len(socios_data)
        total_capital_todos = sum(s["total_aportado"] for s in socios_data)
        ingresos_extra = (
            estado_fondo["Total Intereses"] +
            estado_fondo["Total Actividades"]
        )
        ingreso_por_socio = ingresos_extra / num_socios_activos if num_socios_activos > 0 else 0

        liquidacion = []
        for s in socios_data:
            total_recibe = s["total_aportado"] + ingreso_por_socio
            liquidacion.append({
                "nombre": s["nombre"],
                "cupos": s["cupos"],
                "aportado": s["total_aportado"],
                "ingreso_extra": ingreso_por_socio,
                "total_recibe": total_recibe,
                "rendimiento": ingreso_por_socio,
            })
        liquidacion.sort(key=lambda x: x["total_recibe"], reverse=True)

        return {
            "generado": now.strftime("%d/%m/%Y %H:%M"),
            "fondo": estado_fondo,
            "fondo_liquidacion_estimado": sum(s["total_aportado"] for s in socios_data) + ingresos_extra,
            "valor_por_cupo": ingreso_por_socio,
            "socios": socios_data,
            "prestamos_activos": prestamos_activos,
            "liquidacion": liquidacion,
            "resumen": {
                "total_socios_activos": len(socios_data),
                "socios_al_dia": sum(1 for s in socios_data if s["estado_pago"] == "al_dia"),
                "socios_en_mora": sum(1 for s in socios_data if s["estado_pago"] == "mora"),
                "socios_criticos": sum(1 for s in socios_data if s["estado_pago"] == "critico"),
                "prestamos_activos": len(prestamos_activos),
                "valor_prestado_pendiente": sum(p["pendiente"] for p in prestamos_activos),
            }
        }


    def export_excel(self) -> BytesIO:
        """Exports all major datasets to different sheets in an Excel file."""
        output = BytesIO()
        writer = pd.ExcelWriter(output, engine='xlsxwriter')
        
        # Socios
        socios_data = []
        for p in self.participants.values():
            socios_data.append({
                "Nombre": p.name,
                "Cupos": p.cupos,
                "Estado": p.estado,
                "Ingreso": p.fecha_ingreso,
                "Total Aportado": self.get_participant_total_contributions(p.id)
            })
        if socios_data:
            pd.DataFrame(socios_data).to_excel(writer, sheet_name="Socios", index=False)
        else:
            pd.DataFrame([{"Msg": "Sin datos"}]).to_excel(writer, sheet_name="Socios", index=False)

        # Aportes
        aportes_data = []
        for c in self.contributions:
            name = self.participants[c.participant_id].name if c.participant_id in self.participants else c.participant_id
            aportes_data.append({
                "Fecha": c.date,
                "Socio": name,
                "Monto": c.amount
            })
        if aportes_data:
            pd.DataFrame(aportes_data).to_excel(writer, sheet_name="Aportes", index=False)
        else:
            pd.DataFrame([{"Msg": "Sin datos"}]).to_excel(writer, sheet_name="Aportes", index=False)

        # Préstamos
        prestamos_data = [l.__dict__ for l in self.loans]
        if prestamos_data:
            pd.DataFrame(prestamos_data).to_excel(writer, sheet_name="Préstamos", index=False)
        else:
            pd.DataFrame([{"Msg": "Sin datos"}]).to_excel(writer, sheet_name="Préstamos", index=False)
            
        # Rifas
        rifas_data = [r.__dict__ for r in self.raffles]
        if rifas_data:
            pd.DataFrame(rifas_data).to_excel(writer, sheet_name="Actividades", index=False)
        else:
            pd.DataFrame([{"Msg": "Sin datos"}]).to_excel(writer, sheet_name="Actividades", index=False)

        writer.close()
        output.seek(0)
        return output

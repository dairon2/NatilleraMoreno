from dataclasses import dataclass, field
from datetime import datetime
from typing import Optional, List

@dataclass
class Participant:
    id: str
    name: str
    cupos: int = 1
    estado: str = "Activo"  # Activo, Retirado, Expulsado
    fecha_ingreso: str = field(default_factory=lambda: datetime.now().isoformat())

@dataclass
class Contribution:
    participant_id: str
    amount: float
    date: str = field(default_factory=lambda: datetime.now().isoformat())
    soporte: Optional[str] = None
    mes: Optional[str] = None  # e.g. '2026-01' (YYYY-MM) for January 2026

@dataclass
class Loan:
    id: str
    amount: float
    applicant_name: str
    is_partner: bool
    interest_rate: float # 0.10 or 0.15
    start_date: str = field(default_factory=lambda: datetime.now().isoformat())
    paid_amount: float = 0.0
    status: str = "Active" # Active, Paid

@dataclass
class LoanPayment:
    """Individual abono (payment) on a loan."""
    id: str
    loan_id: str
    amount: float
    date: str = field(default_factory=lambda: datetime.now().isoformat())

@dataclass
class Raffle:
    id: str
    total_recaudo: float
    fondo_amount: float = 0.0
    winner_amount: float = 0.0
    date: str = field(default_factory=lambda: datetime.now().isoformat())

    def __post_init__(self):
        self.fondo_amount = self.total_recaudo * 0.5
        self.winner_amount = self.total_recaudo * 0.5

@dataclass
class Activity:
    """Actividad generadora de ingresos: rifa, paseo, actividad varia."""
    id: str
    tipo: str           # 'rifa' | 'paseo' | 'actividad'
    descripcion: str
    total_recaudo: float
    fondo_pct: float    # Proporción que va al fondo (0.0 – 1.0)
    fondo_amount: float = 0.0
    winner_amount: float = 0.0
    date: str = field(default_factory=lambda: datetime.now().isoformat())

    def __post_init__(self):
        self.fondo_amount = round(self.total_recaudo * self.fondo_pct, 2)
        self.winner_amount = round(self.total_recaudo * (1 - self.fondo_pct), 2)

@dataclass
class WithdrawalRequest:
    id: str
    participant_id: str
    amount: float
    request_date: str = field(default_factory=lambda: datetime.now().isoformat())
    status: str = "Pending" # Pending, Approved, Completed

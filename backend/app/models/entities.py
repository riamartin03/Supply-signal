from sqlalchemy import String, Integer, Float, Boolean, DateTime, ForeignKey, Text, JSON, UniqueConstraint
from sqlalchemy.orm import Mapped, mapped_column, relationship
from sqlalchemy.sql import func
from app.db.session import Base
class User(Base):
    __tablename__='users'
    id: Mapped[int]=mapped_column(primary_key=True)
    email: Mapped[str]=mapped_column(String(255), unique=True, index=True)
    full_name: Mapped[str]=mapped_column(String(160))
    password_hash: Mapped[str]=mapped_column(String(255))
    role: Mapped[str]=mapped_column(String(30), default='analyst', index=True)
    business_id: Mapped[int|None]=mapped_column(ForeignKey('businesses.id'), nullable=True)
    is_active: Mapped[bool]=mapped_column(Boolean, default=True)
    created_at= mapped_column(DateTime(timezone=True), server_default=func.now())
class Business(Base):
    __tablename__='businesses'
    id: Mapped[int]=mapped_column(primary_key=True)
    name: Mapped[str]=mapped_column(String(180))
    district: Mapped[str]=mapped_column(String(80), index=True)
    business_type: Mapped[str]=mapped_column(String(40), default='shop')
    created_at=mapped_column(DateTime(timezone=True), server_default=func.now())
class Commodity(Base):
    __tablename__='commodities'
    id: Mapped[int]=mapped_column(primary_key=True)
    name: Mapped[str]=mapped_column(String(120), unique=True, index=True)
    category: Mapped[str]=mapped_column(String(80), default='General')
    default_unit: Mapped[str]=mapped_column(String(30), default='kg')
class District(Base):
    __tablename__='districts'
    id: Mapped[int]=mapped_column(primary_key=True)
    name: Mapped[str]=mapped_column(String(80), unique=True)
class Dataset(Base):
    __tablename__='datasets'
    id: Mapped[int]=mapped_column(primary_key=True)
    filename: Mapped[str]=mapped_column(String(255))
    source: Mapped[str]=mapped_column(String(120), default='DES sample / user import')
    row_count: Mapped[int]=mapped_column(Integer, default=0)
    status: Mapped[str]=mapped_column(String(30), default='imported')
    created_at=mapped_column(DateTime(timezone=True), server_default=func.now())
class DESRecord(Base):
    __tablename__='des_records'
    id: Mapped[int]=mapped_column(primary_key=True)
    dataset_id: Mapped[int|None]=mapped_column(ForeignKey('datasets.id'))
    commodity: Mapped[str]=mapped_column(String(120), index=True)
    district: Mapped[str]=mapped_column(String(80), index=True)
    market: Mapped[str|None]=mapped_column(String(120), nullable=True)
    observed_on: Mapped[str]=mapped_column(String(20), index=True)
    price: Mapped[float|None]=mapped_column(Float, nullable=True)
    unit: Mapped[str]=mapped_column(String(30), default='kg')
    source: Mapped[str]=mapped_column(String(120), default='DES')
    original_payload: Mapped[dict]=mapped_column(JSON, default=dict)
    created_at=mapped_column(DateTime(timezone=True), server_default=func.now())
class QualityIssue(Base):
    __tablename__='quality_issues'
    id: Mapped[int]=mapped_column(primary_key=True)
    record_id: Mapped[int|None]=mapped_column(ForeignKey('des_records.id'))
    category: Mapped[str]=mapped_column(String(60), index=True)
    description: Mapped[str]=mapped_column(Text)
    severity: Mapped[str]=mapped_column(String(20), default='medium', index=True)
    evidence: Mapped[dict]=mapped_column(JSON, default=dict)
    status: Mapped[str]=mapped_column(String(30), default='pending', index=True)
    created_at=mapped_column(DateTime(timezone=True), server_default=func.now())
class Anomaly(Base):
    __tablename__='anomalies'
    id: Mapped[int]=mapped_column(primary_key=True)
    record_id: Mapped[int|None]=mapped_column(ForeignKey('des_records.id'))
    commodity: Mapped[str]=mapped_column(String(120), index=True)
    district: Mapped[str]=mapped_column(String(80), index=True)
    observed_on: Mapped[str]=mapped_column(String(20))
    observed_price: Mapped[float]=mapped_column(Float)
    reference_price: Mapped[float]=mapped_column(Float)
    change_pct: Mapped[float]=mapped_column(Float)
    method: Mapped[str]=mapped_column(String(60))
    severity: Mapped[str]=mapped_column(String(20), default='medium')
    evidence: Mapped[dict]=mapped_column(JSON, default=dict)
    status: Mapped[str]=mapped_column(String(30), default='under review')
class Transaction(Base):
    __tablename__='transactions'
    id: Mapped[int]=mapped_column(primary_key=True)
    reference: Mapped[str]=mapped_column(String(40), unique=True, index=True)
    business_id: Mapped[int]=mapped_column(ForeignKey('businesses.id'), index=True)
    user_id: Mapped[int]=mapped_column(ForeignKey('users.id'))
    commodity: Mapped[str]=mapped_column(String(120), index=True)
    quantity: Mapped[float]=mapped_column(Float)
    unit: Mapped[str]=mapped_column(String(30))
    unit_price: Mapped[float]=mapped_column(Float)
    total: Mapped[float]=mapped_column(Float)
    transaction_date: Mapped[str]=mapped_column(String(20), index=True)
    status: Mapped[str]=mapped_column(String(30), default='submitted')
    source: Mapped[str]=mapped_column(String(30), default='business contribution')
    created_at=mapped_column(DateTime(timezone=True), server_default=func.now())
class Correction(Base):
    __tablename__='corrections'
    id: Mapped[int]=mapped_column(primary_key=True)
    record_id: Mapped[int]=mapped_column(ForeignKey('des_records.id'))
    proposed_value: Mapped[dict]=mapped_column(JSON)
    status: Mapped[str]=mapped_column(String(30), default='pending')
    reviewer_id: Mapped[int|None]=mapped_column(ForeignKey('users.id'))
    comment: Mapped[str|None]=mapped_column(Text)
    created_at=mapped_column(DateTime(timezone=True), server_default=func.now())
class AuditLog(Base):
    __tablename__='audit_logs'
    id: Mapped[int]=mapped_column(primary_key=True)
    user_id: Mapped[int|None]=mapped_column(ForeignKey('users.id'), nullable=True)
    action: Mapped[str]=mapped_column(String(80))
    entity_type: Mapped[str]=mapped_column(String(80))
    entity_id: Mapped[str]=mapped_column(String(80))
    description: Mapped[str]=mapped_column(Text)
    previous_hash: Mapped[str]=mapped_column(String(64))
    event_hash: Mapped[str]=mapped_column(String(64), unique=True)
    payload: Mapped[dict]=mapped_column(JSON, default=dict)
    created_at=mapped_column(DateTime(timezone=True), server_default=func.now())
class Notification(Base):
    __tablename__='notifications'
    id: Mapped[int]=mapped_column(primary_key=True)
    user_id: Mapped[int|None]=mapped_column(ForeignKey('users.id'))
    message: Mapped[str]=mapped_column(Text)
    read: Mapped[bool]=mapped_column(Boolean, default=False)
    created_at=mapped_column(DateTime(timezone=True), server_default=func.now())

class CropProductionRecord(Base):
    __tablename__ = 'crop_production_records'

    id: Mapped[int] = mapped_column(primary_key=True)
    dataset_id: Mapped[int | None] = mapped_column(
        ForeignKey('datasets.id'), nullable=True
    )

    state: Mapped[str] = mapped_column(String(100), index=True)
    district: Mapped[str] = mapped_column(String(100), index=True)
    crop: Mapped[str] = mapped_column(String(120), index=True)
    season: Mapped[str] = mapped_column(String(50))

    area: Mapped[float | None] = mapped_column(Float, nullable=True)
    production: Mapped[float | None] = mapped_column(Float, nullable=True)
    yield_value: Mapped[float | None] = mapped_column(Float, nullable=True)

    original_payload: Mapped[dict] = mapped_column(JSON, default=dict)

    created_at = mapped_column(
        DateTime(timezone=True), server_default=func.now()
    )


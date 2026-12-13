from sqlalchemy import create_engine
from sqlalchemy.orm import sessionmaker, DeclarativeBase
from app.core.config import settings
class Base(DeclarativeBase): pass
url=settings.database_url
connect_args={"check_same_thread":False} if url.startswith('sqlite') else {}
engine=create_engine(url, pool_pre_ping=True, pool_recycle=300, pool_size=3, max_overflow=2, connect_args=connect_args)
SessionLocal=sessionmaker(bind=engine, autoflush=False, autocommit=False)
def get_db():
    db=SessionLocal()
    try: yield db
    finally: db.close()

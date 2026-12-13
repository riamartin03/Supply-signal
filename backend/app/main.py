from fastapi import FastAPI
from fastapi.middleware.cors import CORSMiddleware
from sqlalchemy import text
from app.core.config import settings
from app.db.session import Base,engine
from app.models import *
from app.api.routes import router
app=FastAPI(title='SupplySignal Kerala API',version='1.0.0',description='Evidence-based commodity data quality and market intelligence for Kerala.')
app.add_middleware(CORSMiddleware,allow_origins=settings.cors_origin_list,allow_credentials=True,allow_methods=['*'],allow_headers=['*'])
app.include_router(router)
@app.on_event('startup')
def startup():
    try: Base.metadata.create_all(bind=engine)
    except Exception as exc: print(f'Database unavailable at startup; apply migrations after checking DATABASE_URL: {exc}')
@app.get('/health')
def health():
    try:
        with engine.connect() as c:c.execute(text('SELECT 1'))
        return {'status':'ok','database':'connected'}
    except Exception as e:return {'status':'degraded','database':'unavailable','detail':'Check DATABASE_URL and Neon SSL settings.'}

import sys, os, random
sys.path.insert(0,os.path.dirname(os.path.dirname(__file__)))
from app.db.session import Base,engine,SessionLocal
from app.models.entities import *
from app.core.security import hash_password
from app.services.audit import append_audit
from sqlalchemy import select
from datetime import date,timedelta
DISTRICTS=['Thiruvananthapuram','Kollam','Pathanamthitta','Alappuzha','Kottayam','Idukki','Ernakulam','Thrissur','Palakkad','Malappuram','Kozhikode','Wayanad','Kannur','Kasaragod']
COMMODITIES=['Coconut','Rice','Tomato','Onion','Banana','Green chilli']
Base.metadata.create_all(engine); db=SessionLocal()
try:
    for d in DISTRICTS:
        if not db.scalar(select(District).where(District.name==d)):db.add(District(name=d))
    for c in COMMODITIES:
        if not db.scalar(select(Commodity).where(Commodity.name==c)):db.add(Commodity(name=c,category='Agricultural produce',default_unit='kg'))
    db.flush()
    accounts=[('admin@supplysig.local','Admin User','admin','admin12345'),('reviewer@supplysig.local','Sample Reviewer','reviewer','review12345'),('shop@supplysig.local','Sample Shop','shop','shop12345'),('analyst@supplysig.local','Sample Analyst','analyst','analyst12345')]
    biz=db.scalar(select(Business).where(Business.name=='Demo Retail Cooperative'))
    if not biz:biz=Business(name='Demo Retail Cooperative',district='Ernakulam');db.add(biz);db.flush()
    for email,name,role,pw in accounts:
        if not db.scalar(select(User).where(User.email==email)):db.add(User(email=email,full_name=name,role=role,password_hash=hash_password(pw),business_id=biz.id if role=='shop' else None))
    db.flush(); admin=db.scalar(select(User).where(User.email==accounts[0][0]))
    if not db.scalar(select(DESRecord.id)):
        ds=Dataset(filename='kerala_des_demo_sample.csv',source='Synthetic demonstration data',row_count=14*6*8);db.add(ds);db.flush()
        for di,d in enumerate(DISTRICTS):
            for ci,c in enumerate(COMMODITIES):
                base=38+ci*17+di*1.3
                for day in range(8):
                    val=base+random.uniform(-3,3)
                    if d=='Ernakulam' and c=='Tomato' and day==7:val*=1.65
                    db.add(DESRecord(dataset_id=ds.id,commodity=c,district=d,observed_on=(date.today()-timedelta(days=7-day)).isoformat(),price=round(val,2),unit='kg',source='DES sample (synthetic)',original_payload={'label':'SYNTHETIC DEMO DATA'}))
    if not db.scalar(select(Business.id).where(Business.name=='Demo Retail Cooperative')):pass
    db.commit()
    if not db.scalar(select(Transaction.id)):
        shop=db.scalar(select(User).where(User.email=='shop@supplysig.local'))
        for i in range(6):db.add(Transaction(reference=f'SSK-DEMO-{i+1:04}',business_id=biz.id,user_id=shop.id,commodity=COMMODITIES[i%len(COMMODITIES)],quantity=10+i,unit='kg',unit_price=45+i*4,total=(10+i)*(45+i*4),transaction_date=date.today().isoformat(),status='approved',source='synthetic demo contribution'))
        db.commit()
    print('Seed complete. Demo accounts are documented in README.')
finally:db.close()

import csv, io, uuid
from datetime import date
from fastapi import APIRouter, Depends, HTTPException, UploadFile, File, Query
from fastapi.responses import StreamingResponse
from sqlalchemy.orm import Session
from sqlalchemy import select, func
from app.db.session import get_db
from app.models.entities import *
from app.schemas import *
from app.core.security import *
from app.services.audit import append_audit, verify_chain
from app.ml.detection import validate_record, detect_outliers, detect_duplicates
from app.core.config import settings
router=APIRouter(prefix='/api')
ADMIN=('admin',); REVIEW=('admin','reviewer')

def user_dict(u): return {'id':u.id,'email':u.email,'full_name':u.full_name,'role':u.role,'business_id':u.business_id}
@router.post('/auth/register')
def register(data:RegisterIn,db:Session=Depends(get_db)):
    if data.role not in ('analyst','shop'): raise HTTPException(400,'Public registration is limited to analyst and shop roles')
    if db.scalar(select(User).where(User.email==data.email)): raise HTTPException(409,'Email already registered')
    biz=None
    if data.role=='shop':
        biz=Business(name=data.full_name+' Business',district='Ernakulam'); db.add(biz); db.flush()
    u=User(email=data.email,full_name=data.full_name,password_hash=hash_password(data.password),role=data.role,business_id=biz.id if biz else None)
    db.add(u); db.commit(); db.refresh(u); return {'access_token':create_token(u),'token_type':'bearer','user':user_dict(u)}
@router.post('/auth/login')
def login(data:LoginIn,db:Session=Depends(get_db)):
    u=db.scalar(select(User).where(User.email==data.email))
    if not u or not verify_password(data.password,u.password_hash): raise HTTPException(401,'Incorrect email or password')
    return {'access_token':create_token(u),'token_type':'bearer','user':user_dict(u)}
@router.get('/auth/me')
def me(u:User=Depends(current_user)): return user_dict(u)
@router.get('/dashboard/summary')
def dashboard(db:Session=Depends(get_db),u:User=Depends(current_user)):
    records=db.scalar(select(func.count(DESRecord.id))) or 0; commodities=db.scalar(select(func.count(func.distinct(DESRecord.commodity)))) or 0
    issues=db.scalar(select(func.count(QualityIssue.id)).where(QualityIssue.status=='pending')) or 0
    anomalies=db.scalar(select(func.count(Anomaly.id)).where(Anomaly.status.in_(['under review','confirmed anomaly']))) or 0
    txq=select(func.count(Transaction.id)).where(Transaction.status.in_(['validated','approved']))
    if u.role=='shop': txq=txq.where(Transaction.business_id==u.business_id)
    tx=db.scalar(txq) or 0
    total=db.scalar(select(func.count(QualityIssue.id))) or 0; score=max(0,round(100*(1-(total/max(records,1))),1))
    return {'des_records':records,'commodities':commodities,'quality_issues':issues,'anomalies':anomalies,'pending_reviews':issues,'verified_transactions':tx,'quality_score':score}
@router.get('/dashboard/trends')
def trends(db:Session=Depends(get_db),u:User=Depends(current_user)):
    rows=db.scalars(select(DESRecord).where(DESRecord.price.is_not(None)).order_by(DESRecord.observed_on)).all(); out={}
    for r in rows: out.setdefault(r.observed_on,[]).append(r.price)
    return [{'date':k,'average_price':round(sum(v)/len(v),2)} for k,v in sorted(out.items())]
@router.post('/des/upload')
async def des_upload(file:UploadFile=File(...),db:Session=Depends(get_db),u:User=Depends(roles(*REVIEW))):
    if not file.filename.lower().endswith('.csv'): raise HTTPException(400,'Upload a CSV file')
    raw=await file.read()
    if len(raw)>10*1024*1024: raise HTTPException(413,'File exceeds 10 MB limit')
    try: text=raw.decode('utf-8-sig'); rows=list(csv.DictReader(io.StringIO(text)))
    except Exception: raise HTTPException(400,'Unable to read CSV. Use UTF-8 encoding.')
    if not rows: raise HTTPException(400,'CSV has no data rows')
    ds=Dataset(filename=file.filename,row_count=len(rows)); db.add(ds); db.flush()
    for row in rows:
        low={str(k).strip().lower().replace(' ','_'):v for k,v in row.items()}
        def pick(*keys): return next((low[k] for k in keys if k in low),None)
        price=pick('price','average_price','market_price')
        try: price=float(price) if price not in (None,'') else None
        except ValueError: price=None
        rec=DESRecord(dataset_id=ds.id,commodity=pick('commodity','crop','commodity_name') or '',district=pick('district') or '',market=pick('market','location'),observed_on=pick('date','observed_on','year') or str(date.today()),price=price,unit=pick('unit') or 'kg',source='DES import',original_payload=row)
        db.add(rec); db.flush()
        for cat,desc,sev in validate_record({'commodity':rec.commodity,'district':rec.district,'observed_on':rec.observed_on,'price':rec.price,'unit':rec.unit}): db.add(QualityIssue(record_id=rec.id,category=cat,description=desc,severity=sev,evidence={'original':row}))
    append_audit(db,u.id,'des_import','dataset',ds.id,f'Imported {len(rows)} DES rows',{'filename':file.filename,'rows':len(rows)})
    db.commit(); return {'dataset_id':ds.id,'filename':file.filename,'rows_imported':len(rows),'message':'Original source rows retained; validation issues created where needed.'}
@router.get('/des/datasets')
def datasets(db:Session=Depends(get_db),u:User=Depends(current_user)):
    return [{'id':d.id,'filename':d.filename,'source':d.source,'row_count':d.row_count,'status':d.status,'created_at':d.created_at} for d in db.scalars(select(Dataset).order_by(Dataset.id.desc())).all()]
@router.get('/des/records')
def des_records(db:Session=Depends(get_db),u:User=Depends(current_user),district:str|None=None,commodity:str|None=None,limit:int=Query(100,le=500),offset:int=0):
    q=select(DESRecord)
    if district:q=q.where(DESRecord.district.ilike(f'%{district}%'))
    if commodity:q=q.where(DESRecord.commodity.ilike(f'%{commodity}%'))
    return [{'id':r.id,'commodity':r.commodity,'district':r.district,'date':r.observed_on,'price':r.price,'unit':r.unit,'source':r.source,'original':r.original_payload} for r in db.scalars(q.order_by(DESRecord.id.desc()).offset(offset).limit(limit)).all()]
@router.post('/quality/validate')
def run_validation(db:Session=Depends(get_db),u:User=Depends(roles(*REVIEW))):
    records=db.scalars(select(DESRecord)).all(); made=0
    for r in records:
        for cat,desc,sev in validate_record({'commodity':r.commodity,'district':r.district,'observed_on':r.observed_on,'price':r.price,'unit':r.unit}):
            exists=db.scalar(select(QualityIssue.id).where(QualityIssue.record_id==r.id,QualityIssue.category==cat,QualityIssue.status=='pending'))
            if not exists: db.add(QualityIssue(record_id=r.id,category=cat,description=desc,severity=sev,evidence={'record_id':r.id})); made+=1
    duplicates=detect_duplicates(records)
    for dup,original_id in duplicates:
        exists=db.scalar(select(QualityIssue.id).where(QualityIssue.record_id==dup.id,QualityIssue.category=='exact_duplicate',QualityIssue.status=='pending'))
        if not exists: db.add(QualityIssue(record_id=dup.id,category='exact_duplicate',description=f'Exact duplicate of DES record #{original_id}',severity='medium',evidence={'duplicate_of':original_id})); made+=1
    append_audit(db,u.id,'validation_run','dataset','all',f'Validation run created {made} issues'); db.commit(); return {'issues_created':made,'records_checked':len(records),'duplicates_detected':len(duplicates)}
@router.get('/quality/issues')
def issues(db:Session=Depends(get_db),u:User=Depends(current_user),status:str|None=None,severity:str|None=None):
    q=select(QualityIssue)
    if status:q=q.where(QualityIssue.status==status)
    if severity:q=q.where(QualityIssue.severity==severity)
    return [{'id':x.id,'record_id':x.record_id,'category':x.category,'description':x.description,'severity':x.severity,'status':x.status,'evidence':x.evidence} for x in db.scalars(q.order_by(QualityIssue.id.desc())).all()]
@router.get('/quality/summary')
def quality_summary(db:Session=Depends(get_db),u:User=Depends(current_user)):
    return {'total':db.scalar(select(func.count(QualityIssue.id))) or 0,'pending':db.scalar(select(func.count(QualityIssue.id)).where(QualityIssue.status=='pending')) or 0}
@router.post('/anomalies/detect')
def run_anomalies(db:Session=Depends(get_db),u:User=Depends(roles(*REVIEW))):
    rows=db.scalars(select(DESRecord).where(DESRecord.price.is_not(None))).all(); found=detect_outliers(rows); made=0
    for r,ref,pct,method,sev,evidence in found:
        if db.scalar(select(Anomaly.id).where(Anomaly.record_id==r.id)): continue
        db.add(Anomaly(record_id=r.id,commodity=r.commodity,district=r.district,observed_on=r.observed_on,observed_price=r.price,reference_price=ref,change_pct=pct,method=method,severity=sev,evidence=evidence)); made+=1
    append_audit(db,u.id,'anomaly_detection','dataset','all',f'Anomaly scan flagged {made} observations'); db.commit(); return {'anomalies_created':made,'records_checked':len(rows)}
@router.get('/anomalies')
def anomalies(db:Session=Depends(get_db),u:User=Depends(current_user),severity:str|None=None,district:str|None=None):
    q=select(Anomaly)
    if severity:q=q.where(Anomaly.severity==severity)
    if district:q=q.where(Anomaly.district.ilike(f'%{district}%'))
    return [{'id':a.id,'record_id':a.record_id,'commodity':a.commodity,'district':a.district,'date':a.observed_on,'observed_price':a.observed_price,'reference_price':a.reference_price,'change_pct':round(a.change_pct,1),'method':a.method,'severity':a.severity,'evidence':a.evidence,'status':a.status} for a in db.scalars(q.order_by(Anomaly.id.desc())).all()]
@router.get('/anomalies/{item_id}')
def anomaly_detail(item_id:int,db:Session=Depends(get_db),u:User=Depends(current_user)):
    a=db.get(Anomaly,item_id)
    if not a: raise HTTPException(404,'Anomaly not found')
    return {'id':a.id,'commodity':a.commodity,'district':a.district,'date':a.observed_on,'observed_price':a.observed_price,'reference_price':a.reference_price,'change_pct':a.change_pct,'method':a.method,'severity':a.severity,'evidence':a.evidence,'status':a.status}
@router.patch('/anomalies/{item_id}/status')
def update_anomaly_status(item_id:int,payload:dict,db:Session=Depends(get_db),u:User=Depends(roles(*REVIEW))):
    a=db.get(Anomaly,item_id)
    if not a: raise HTTPException(404,'Anomaly not found')
    status_value=payload.get('status')
    if status_value not in ('under review','confirmed anomaly','false positive','resolved'): raise HTTPException(422,'Invalid anomaly review status')
    a.status=status_value
    append_audit(db,u.id,'anomaly_status_updated','anomaly',a.id,f'Anomaly marked {status_value}')
    db.commit(); return {'id':a.id,'status':a.status}

@router.get('/transactions/export')
def export_transactions(db:Session=Depends(get_db),u:User=Depends(current_user)):
    q=select(Transaction)
    if u.role=='shop': q=q.where(Transaction.business_id==u.business_id)
    elif u.role not in ('admin','reviewer'): raise HTTPException(403,'Transaction-level exports are restricted')
    rows=db.scalars(q.order_by(Transaction.id.desc())).all()
    output=io.StringIO(); writer=csv.writer(output)
    writer.writerow(['reference','commodity','quantity','unit','unit_price','total','transaction_date','status'])
    for t in rows: writer.writerow([t.reference,t.commodity,t.quantity,t.unit,t.unit_price,t.total,t.transaction_date,t.status])
    return StreamingResponse(iter([output.getvalue()]),media_type='text/csv',headers={'Content-Disposition':'attachment; filename=supplysig-transactions.csv'})

@router.post('/transactions')
def create_transaction(data:TransactionIn,db:Session=Depends(get_db),u:User=Depends(roles('admin','shop'))):
    if not u.business_id: raise HTTPException(400,'A business profile is required')
    t=Transaction(reference='SSK-'+uuid.uuid4().hex[:10].upper(),business_id=u.business_id,user_id=u.id,commodity=data.commodity,quantity=data.quantity,unit=data.unit,unit_price=data.unit_price,total=round(data.quantity*data.unit_price,2),transaction_date=data.transaction_date)
    db.add(t); db.flush(); append_audit(db,u.id,'transaction_submitted','transaction',t.id,'Business transaction submitted',{'reference':t.reference}); db.commit(); db.refresh(t)
    return transaction_dict(t)
def transaction_dict(t): return {'id':t.id,'reference':t.reference,'commodity':t.commodity,'quantity':t.quantity,'unit':t.unit,'unit_price':t.unit_price,'total':t.total,'transaction_date':t.transaction_date,'status':t.status,'source':t.source}
@router.get('/transactions')
def transactions(db:Session=Depends(get_db),u:User=Depends(current_user),status:str|None=None):
    q=select(Transaction)
    if u.role=='shop': q=q.where(Transaction.business_id==u.business_id)
    elif u.role not in ('admin','reviewer'): raise HTTPException(403,'Transaction-level data is restricted to contributing businesses and authorized reviewers')
    if status:q=q.where(Transaction.status==status)
    return [transaction_dict(t) for t in db.scalars(q.order_by(Transaction.id.desc())).all()]
@router.get('/transactions/{item_id}')
def transaction_detail(item_id:int,db:Session=Depends(get_db),u:User=Depends(current_user)):
    t=db.get(Transaction,item_id)
    if not t:raise HTTPException(404,'Transaction not found')
    if u.role=='shop' and t.business_id!=u.business_id:raise HTTPException(403,'Not your business record')
    if u.role not in ('shop','admin','reviewer'):raise HTTPException(403,'Transaction-level data is restricted')
    return transaction_dict(t)
@router.put('/transactions/{item_id}')
def update_transaction(item_id:int,data:TransactionIn,db:Session=Depends(get_db),u:User=Depends(roles('admin','shop'))):
    t=db.get(Transaction,item_id)
    if not t:raise HTTPException(404,'Transaction not found')
    if u.role=='shop' and t.business_id!=u.business_id:raise HTTPException(403,'Not your business record')
    if t.status not in ('draft','submitted'):raise HTTPException(409,'This transaction is no longer editable')
    for k,v in data.model_dump().items():setattr(t,k,v)
    t.total=round(t.quantity*t.unit_price,2); append_audit(db,u.id,'transaction_updated','transaction',t.id,'Transaction updated'); db.commit(); return transaction_dict(t)
@router.post('/transactions/import')
async def import_transactions(file:UploadFile=File(...),db:Session=Depends(get_db),u:User=Depends(roles('admin','shop'))):
    if not u.business_id:raise HTTPException(400,'Business profile required')
    if not file.filename.lower().endswith('.csv'):raise HTTPException(400,'Upload CSV')
    rows=list(csv.DictReader(io.StringIO((await file.read()).decode('utf-8-sig')))); count=0
    for r in rows:
        try:
            q=float(r['quantity']); p=float(r['unit_price'])
            if q<=0 or p<=0:continue
            t=Transaction(reference='SSK-'+uuid.uuid4().hex[:10].upper(),business_id=u.business_id,user_id=u.id,commodity=r['commodity'],quantity=q,unit=r.get('unit','kg'),unit_price=p,total=round(q*p,2),transaction_date=r['transaction_date'])
            db.add(t); count+=1
        except (KeyError,ValueError):continue
    append_audit(db,u.id,'transaction_import','transactions','bulk',f'Imported {count} transaction rows'); db.commit(); return {'imported':count,'received':len(rows)}
@router.get('/reviews')
def reviews(db:Session=Depends(get_db),u:User=Depends(roles(*REVIEW))):
    issues=db.scalars(select(QualityIssue).where(QualityIssue.status=='pending')).all(); corrections=db.scalars(select(Correction).where(Correction.status=='pending')).all()
    return {'issues':[{'id':x.id,'type':'quality_issue','record_id':x.record_id,'description':x.description,'severity':x.severity} for x in issues], 'corrections':[{'id':c.id,'type':'correction','record_id':c.record_id,'proposed_value':c.proposed_value} for c in corrections]}
@router.post('/reviews/{item_id}/approve')
def approve(item_id:int,body:ReviewIn,db:Session=Depends(get_db),u:User=Depends(roles(*REVIEW))):
    issue=db.get(QualityIssue,item_id)
    if issue: issue.status='reviewed'
    else:
        c=db.get(Correction,item_id)
        if not c:raise HTTPException(404,'Review item not found')
        c.status='approved'; c.reviewer_id=u.id; c.comment=body.comment
    append_audit(db,u.id,'review_approved','review',item_id,'Review item approved; original DES record unchanged',{'comment':body.comment}); db.commit(); return {'status':'approved','original_record_modified':False}
@router.post('/reviews/{item_id}/reject')
def reject(item_id:int,body:ReviewIn,db:Session=Depends(get_db),u:User=Depends(roles(*REVIEW))):
    issue=db.get(QualityIssue,item_id)
    if issue:issue.status='rejected'
    else:
        c=db.get(Correction,item_id)
        if not c:raise HTTPException(404,'Review item not found')
        c.status='rejected';c.reviewer_id=u.id;c.comment=body.comment
    append_audit(db,u.id,'review_rejected','review',item_id,'Review item rejected',{'comment':body.comment});db.commit();return {'status':'rejected'}
@router.post('/corrections')
def propose_correction(data:CorrectionIn,db:Session=Depends(get_db),u:User=Depends(roles(*REVIEW))):
    if not db.get(DESRecord,data.record_id):raise HTTPException(404,'DES record not found')
    c=Correction(record_id=data.record_id,proposed_value=data.proposed_value);db.add(c);append_audit(db,u.id,'correction_proposed','correction','new','Proposed a separate correction',data.proposed_value);db.commit();return {'id':c.id,'status':c.status}
@router.get('/audit')
def audit(db:Session=Depends(get_db),u:User=Depends(roles(*REVIEW))):
    return [{'id':a.id,'user_id':a.user_id,'action':a.action,'entity_type':a.entity_type,'entity_id':a.entity_id,'description':a.description,'previous_hash':a.previous_hash,'event_hash':a.event_hash,'created_at':a.created_at} for a in db.scalars(select(AuditLog).order_by(AuditLog.id.desc()).limit(300)).all()]
@router.get('/audit/verify')
def audit_verify(db:Session=Depends(get_db),u:User=Depends(roles(*REVIEW))):return verify_chain(db)
@router.get('/analytics/commodities')
def commodity_analytics(db:Session=Depends(get_db),u:User=Depends(current_user)):
    rows=db.execute(select(DESRecord.commodity,func.avg(DESRecord.price),func.count(DESRecord.id)).where(DESRecord.price.is_not(None)).group_by(DESRecord.commodity)).all()
    return [{'commodity':r[0],'average_price':round(float(r[1]),2),'observations':r[2],'source':'DES'} for r in rows]
@router.get('/analytics/districts')
def district_analytics(db:Session=Depends(get_db),u:User=Depends(current_user)):
    rows=db.execute(select(DESRecord.district,DESRecord.commodity,func.avg(DESRecord.price),func.count(DESRecord.id)).where(DESRecord.price.is_not(None)).group_by(DESRecord.district,DESRecord.commodity)).all()
    # Business-derived groups are only returned after distinct-business suppression threshold.
    biz=db.execute(select(Business.district,Transaction.commodity,func.avg(Transaction.unit_price),func.count(func.distinct(Transaction.business_id))).join(Transaction,Business.id==Transaction.business_id).group_by(Business.district,Transaction.commodity)).all()
    contributed=[{'district':r[0],'commodity':r[1],'average_price':round(float(r[2]),2),'businesses':r[3],'source':'Contributed business aggregate'} for r in biz if r[3]>=settings.min_businesses_for_aggregation]
    return {'des':[{'district':r[0],'commodity':r[1],'average_price':round(float(r[2]),2),'observations':r[3],'source':'DES'} for r in rows],'business_aggregates':contributed,'suppression_threshold':settings.min_businesses_for_aggregation}
@router.get('/analytics/trends')
def analytics_trends(db:Session=Depends(get_db),u:User=Depends(current_user),commodity:str|None=None):
    q=select(DESRecord.observed_on,func.avg(DESRecord.price)).where(DESRecord.price.is_not(None)).group_by(DESRecord.observed_on).order_by(DESRecord.observed_on)
    if commodity:q=q.where(DESRecord.commodity==commodity)
    return [{'date':r[0],'average_price':round(float(r[1]),2)} for r in db.execute(q).all()]
@router.get('/geo/districts')
def geo_districts(db:Session=Depends(get_db),u:User=Depends(current_user)):
    return district_analytics(db,u)
@router.get('/geo/anomalies')
def geo_anomalies(db:Session=Depends(get_db),u:User=Depends(current_user)):
    return [{'district':a.district,'commodity':a.commodity,'severity':a.severity,'change_pct':a.change_pct} for a in db.scalars(select(Anomaly)).all()]
@router.post('/ai/explain')
def ai_explain(payload:dict,db:Session=Depends(get_db),u:User=Depends(current_user)):
    aid=payload.get('anomaly_id'); a=db.get(Anomaly,int(aid)) if aid else None
    if a:return {'explanation':f"{a.commodity} in {a.district} was flagged by {a.method}. Its observed price was ₹{a.observed_price:.2f}, compared with a group reference of ₹{a.reference_price:.2f} ({a.change_pct:+.1f}%). This is a statistical signal, not proof of an error or manipulation. Review the source record and nearby observations before drawing conclusions.",'evidence':a.evidence,'mode':'deterministic'}
    return {'explanation':'Select a flagged observation to receive an evidence-based explanation. This assistant only summarizes available records and does not approve corrections.','mode':'deterministic'}
@router.post('/ai/query')
def ai_query(payload:dict,db:Session=Depends(get_db),u:User=Depends(current_user)):
    q=str(payload.get('question','')).lower(); count=db.scalar(select(func.count(Anomaly.id))) or 0
    if 'anomal' in q: answer=f'The current dataset contains {count} flagged statistical observations. These are potential anomalies and require human review.'
    else: answer='I can summarize aggregated DES commodity and district trends or explain a flagged anomaly. Individual business transactions are not available through this assistant.'
    return {'answer':answer,'mode':'deterministic'}
@router.get('/users')
def users(db:Session=Depends(get_db),u:User=Depends(roles(*ADMIN))):return [{'id':x.id,'email':x.email,'full_name':x.full_name,'role':x.role,'active':x.is_active} for x in db.scalars(select(User)).all()]
@router.get('/commodities')
def commodities(db:Session=Depends(get_db),u:User=Depends(current_user)):return [{'id':c.id,'name':c.name,'category':c.category,'unit':c.default_unit} for c in db.scalars(select(Commodity).order_by(Commodity.name)).all()]
# Crop production endpoints

@router.get('/production/records')
def production_records(
    db: Session = Depends(get_db),
    u: User = Depends(current_user),
    district: str | None = None,
    crop: str | None = None,
    season: str | None = None,
    limit: int = Query(100, ge=1, le=500),
    offset: int = Query(0, ge=0)
):
    query = select(CropProductionRecord)

    if district:
        query = query.where(
            CropProductionRecord.district.ilike(f'%{district}%')
        )

    if crop:
        query = query.where(
            CropProductionRecord.crop.ilike(f'%{crop}%')
        )

    if season:
        query = query.where(
            CropProductionRecord.season.ilike(f'%{season}%')
        )

    records = db.scalars(
        query.order_by(
            CropProductionRecord.district,
            CropProductionRecord.crop,
            CropProductionRecord.season
        ).offset(offset).limit(limit)
    ).all()

    return [
        {
            'id': r.id,
            'state': r.state,
            'district': r.district,
            'crop': r.crop,
            'season': r.season,
            'area': r.area,
            'production': r.production,
            'yield': r.yield_value
        }
        for r in records
    ]
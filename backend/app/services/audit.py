import hashlib, json
from sqlalchemy import select
from app.models.entities import AuditLog
def append_audit(db,user_id,action,entity_type,entity_id,description,payload=None):
    last=db.scalar(select(AuditLog).order_by(AuditLog.id.desc()).limit(1))
    prev=last.event_hash if last else '0'*64
    body={'user_id':user_id,'action':action,'entity_type':entity_type,'entity_id':str(entity_id),'description':description,'payload':payload or {},'previous_hash':prev}
    digest=hashlib.sha256(json.dumps(body,sort_keys=True,default=str,separators=(',',':')).encode()).hexdigest()
    event=AuditLog(**body,event_hash=digest)
    db.add(event); db.flush(); return event
def verify_chain(db):
    events=db.scalars(select(AuditLog).order_by(AuditLog.id.asc())).all(); prev='0'*64
    for e in events:
        body={'user_id':e.user_id,'action':e.action,'entity_type':e.entity_type,'entity_id':e.entity_id,'description':e.description,'payload':e.payload or {},'previous_hash':prev}
        digest=hashlib.sha256(json.dumps(body,sort_keys=True,default=str,separators=(',',':')).encode()).hexdigest()
        if e.previous_hash!=prev or e.event_hash!=digest: return {'valid':False,'checked':len(events),'failed_event_id':e.id}
        prev=e.event_hash
    return {'valid':True,'checked':len(events),'failed_event_id':None}

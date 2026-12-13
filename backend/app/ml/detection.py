import numpy as np
from datetime import date

def validate_record(row):
    issues=[]
    for key in ('commodity','district','observed_on','unit'):
        if not row.get(key): issues.append((f'missing_{key}',f'Missing required field: {key}','high'))
    price=row.get('price')
    if price in (None,''): issues.append(('missing_price','Price is missing','high'))
    else:
        try:
            if float(price)<=0: issues.append(('invalid_price','Price must be greater than zero','critical'))
        except (ValueError,TypeError): issues.append(('invalid_price','Price is not numeric','critical'))
    if row.get('observed_on'):
        try: date.fromisoformat(str(row['observed_on'])[:10])
        except ValueError: issues.append(('invalid_date','Date must use YYYY-MM-DD format','high'))
    if row.get('unit') and str(row['unit']).lower() not in {'kg','g','quintal','tonne','piece','litre','l','dozen'}:
        issues.append(('inconsistent_unit',f"Unrecognized or inconsistent unit: {row['unit']}",'medium'))
    return issues

def detect_duplicates(records):
    seen={}; duplicates=[]
    for r in records:
        key=(r.commodity.strip().lower(),r.district.strip().lower(),str(r.observed_on)[:10],r.price,(r.unit or '').strip().lower())
        if key in seen: duplicates.append((r,seen[key]))
        else: seen[key]=r.id
    return duplicates

def detect_outliers(records):
    groups={}
    for r in records: groups.setdefault((r.commodity,r.district),[]).append(r)
    found=[]
    for (commodity,district), rows in groups.items():
        vals=np.array([r.price for r in rows if r.price is not None],dtype=float)
        if len(vals)<4: continue
        q1,q3=np.percentile(vals,[25,75]); iqr=q3-q1; median=float(np.median(vals))
        for r in rows:
            if r.price is None: continue
            z=(r.price-float(np.mean(vals)))/(float(np.std(vals)) or 1)
            outside=(r.price<q1-1.5*iqr or r.price>q3+1.5*iqr) if iqr else abs(z)>2.5
            if outside and r.price!=median:
                pct=((r.price-median)/median*100) if median else 0
                severity='critical' if abs(z)>=3.5 else ('high' if abs(pct)>=40 else 'medium')
                found.append((r,median,pct,'IQR / Z-score',severity,{'z_score':round(float(z),2),'q1':float(q1),'q3':float(q3),'group_size':len(vals)}))
    return found

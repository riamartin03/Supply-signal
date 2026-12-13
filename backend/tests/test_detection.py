from types import SimpleNamespace
from app.ml.detection import validate_record, detect_duplicates, detect_outliers

def test_missing_and_invalid_price_validation():
    issues=validate_record({'commodity':'Rice','district':'Kollam','observed_on':'2026-12-04','price':-2,'unit':'kg'})
    assert any(x[0]=='invalid_price' for x in issues)

def test_invalid_date_validation():
    issues=validate_record({'commodity':'Rice','district':'Kollam','observed_on':'not-a-date','price':22,'unit':'kg'})
    assert any(x[0]=='invalid_date' for x in issues)

def test_exact_duplicate_detection():
    a=SimpleNamespace(id=1,commodity='Rice',district='Kollam',observed_on='2026-12-04',price=40,unit='kg')
    b=SimpleNamespace(id=2,commodity='Rice',district='Kollam',observed_on='2026-12-04',price=40,unit='kg')
    assert detect_duplicates([a,b])==[(b,1)]

def test_outlier_detection_flags_extreme_price():
    rows=[SimpleNamespace(id=i,commodity='Tomato',district='Ernakulam',observed_on=f'2026-12-0{i}',price=p) for i,p in enumerate([20,21,19,22,20,100],1)]
    assert any(row.id==6 for row,*_ in detect_outliers(rows))

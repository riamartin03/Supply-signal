from pydantic import BaseModel, EmailStr, Field, ConfigDict
from typing import Optional
class RegisterIn(BaseModel): email:EmailStr; full_name:str=Field(min_length=2); password:str=Field(min_length=8); role:str='analyst'
class LoginIn(BaseModel): email:EmailStr; password:str
class TransactionIn(BaseModel): commodity:str; quantity:float=Field(gt=0); unit:str; unit_price:float=Field(gt=0); transaction_date:str
class ReviewIn(BaseModel): comment:Optional[str]=None
class CorrectionIn(BaseModel): record_id:int; proposed_value:dict

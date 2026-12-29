from uuid import uuid4
from sqlalchemy import select
from sqlalchemy.orm import Session
def list_models(db,model): return list(db.scalars(select(model)))
def get(db,model,item_id): return db.get(model,item_id)
def create(db,model,data,item_id=None):
 x=model(id=item_id or str(uuid4()),**data); db.add(x); db.commit(); db.refresh(x); return x
def update(db,x,data):
 for k,v in data.items(): setattr(x,k,v)
 db.commit(); db.refresh(x); return x
def delete(db,x): db.delete(x); db.commit()
def exists_value(db,model,field,value,exclude=None): return any(getattr(x,field).casefold()==value.casefold() and x.id!=exclude for x in list_models(db,model))

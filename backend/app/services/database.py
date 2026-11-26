from fastapi import HTTPException
def require(db,model,item_id,label):
 x=db.get(model,item_id)
 if not x: raise HTTPException(404,f"Không tìm thấy {label} với id '{item_id}'.")
 return x

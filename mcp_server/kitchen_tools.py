import json
from pathlib import Path
MENU=Path(__file__).resolve().parents[1]/'data'/'menu.json'

def get_menu():
 return json.load(open(MENU))

def order_food(context,items):
 menu=get_menu()
 for item in items:
  found=next((m for m in menu if m['name'].lower()==item.lower()),None)
  if not found: raise ValueError('item not found')
  if found['stock']==0: raise ValueError('out of stock')
 return {'status':'confirmed','room':context.room,'items':items}

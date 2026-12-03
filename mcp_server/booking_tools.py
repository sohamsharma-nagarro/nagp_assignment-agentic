import json
from pathlib import Path
DATA=Path(__file__).resolve().parents[1]/'data'/'bookings.json'

def get_booking(context):
 d=json.load(open(DATA))
 return next((x for x in d if x['guest_id']==context.guest_id),None)

def checkout_guest(context,time):
 b=get_booking(context)
 if b['status']!='checked-in': raise ValueError('Invalid booking transition')
 return {'status':'confirmed','time':time}

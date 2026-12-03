from agents.booking_agent import BookingAgent
from agents.kitchen_agent import KitchenAgent
class Orchestrator:
 def __init__(self):
  self.memory=[]
  self.booking=BookingAgent(); self.kitchen=KitchenAgent(); self.pending=None
 def route(self,msg,ctx):
  self.memory.append(msg)
  if msg.upper()=='APPROVE' and self.pending: return 'Approved '+self.pending
  if 'menu' in msg.lower() or 'kitchen' in msg.lower() or 'order' in msg.lower():
   r=self.kitchen.handle(msg,ctx)
  else:
   r=self.booking.handle(msg,ctx)
  if isinstance(r,dict) and r.get('approval_required'):
   self.pending=r['action']; return 'Reply APPROVE or REJECT'
  return str(r)

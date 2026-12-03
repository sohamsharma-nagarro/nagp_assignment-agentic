from mcp_server.booking_tools import *
class BookingAgent:
 allowed=['get_booking','checkout_guest']
 def handle(self,msg,ctx):
  if 'checkout' in msg.lower():
   return {'approval_required':True,'action':'checkout'}
  b=get_booking(ctx)
  return f"Room {b['room']} checkout {b['checkout']} status {b['status']}"

from mcp_server.kitchen_tools import *
class KitchenAgent:
 allowed=['get_menu','order_food']
 def handle(self,msg,ctx):
  if 'order' in msg.lower():
   return {'approval_required':True,'action':'order'}
  return get_menu()

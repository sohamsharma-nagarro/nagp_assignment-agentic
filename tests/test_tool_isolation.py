from agents.booking_agent import BookingAgent
from agents.kitchen_agent import KitchenAgent

def test_isolation():
 assert 'order_food' not in BookingAgent.allowed
 assert 'get_booking' not in KitchenAgent.allowed

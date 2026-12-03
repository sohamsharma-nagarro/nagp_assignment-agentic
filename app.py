from agents.orchestrator import Orchestrator
from core.context import Context
bot=Orchestrator(); ctx=Context()
print(bot.route('When is my checkout?',ctx))

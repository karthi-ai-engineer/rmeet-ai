"""Max in a Teams call (Step 12): the call socket, hearing lanes, the transcript, "was Max called?".

  Calls(hear_llm, check_llm, meetings, chat_out, clock, limits)   service.py; route: await calls.handle(websocket)
"""

from .service import Calls

__all__ = ["Calls"]

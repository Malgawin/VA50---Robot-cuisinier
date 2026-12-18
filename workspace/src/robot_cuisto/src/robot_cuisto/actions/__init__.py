from . import grab
from . import cut
from . import press
from . import move

ACTIONS = {
    "GRAB": grab.execute,
    "CUT": cut.execute,
    "PRESS": press.execute,
    "MOVE": move.execute
}
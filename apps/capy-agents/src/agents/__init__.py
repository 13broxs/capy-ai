from .base import BaseAgent
from .worker import WorkerAgent
from .strategist import StrategistAgent
from .curator import CuratorAgent
from .watcher import WatcherAgent
from .communicator import CommunicatorAgent

# Legacy aliases kept so existing case studies / configs that import
# the old class names keep working without a hard break.
GrinderAgent = WorkerAgent
FighterAgent = StrategistAgent
QuesterAgent = CuratorAgent
SocializerAgent = CommunicatorAgent

__all__ = [
    "BaseAgent",
    "WorkerAgent",
    "StrategistAgent",
    "CuratorAgent",
    "WatcherAgent",
    "CommunicatorAgent",
    # Aliases
    "GrinderAgent",
    "FighterAgent",
    "QuesterAgent",
    "SocializerAgent",
]

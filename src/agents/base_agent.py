from abc import ABC, abstractmethod

class BaseAgent(ABC):
    """Base class for agents."""

    @abstractmethod
    def run(self, *args, **kwargs):
        raise NotImplementedError

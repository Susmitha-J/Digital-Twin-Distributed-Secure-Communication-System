# comms-adapter/base.py
from abc import ABC, abstractmethod

class CommsAdapter(ABC):
    @abstractmethod
    def send(self, data: dict) -> dict:
        """Send data to AM subsystem"""
        pass

    @abstractmethod
    def receive(self):
        """Receive data (if applicable)"""
        pass

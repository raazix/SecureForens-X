from abc import ABC, abstractmethod
from typing import Dict, Any, List

class DeviceAgent(ABC):
    """
    Abstract interface for cross-platform forensic device agents.
    Strictly enforces read-only operations.
    """

    @abstractmethod
    def identify(self) -> Dict[str, Any]:
        """Returns identity information about the agent itself (version, platform)."""
        pass

    @abstractmethod
    def get_capabilities(self) -> Dict[str, bool]:
        """Returns a truthful mapping of agent capabilities."""
        pass

    @abstractmethod
    def list_devices(self) -> List[Dict[str, Any]]:
        """Enumerates available read-only devices with safe normalized models."""
        pass

    @abstractmethod
    def get_device_metadata(self, device_id: str) -> Dict[str, Any]:
        """Retrieves specific metadata for a single device, safely."""
        pass

    @abstractmethod
    def open_read_only(self, device_id: str) -> Any:
        """
        Returns an opened, strictly read-only stream or handle.
        MUST fail if the target cannot be opened safely without writes.
        """
        pass

    @abstractmethod
    def close(self) -> None:
        """Releases any resources held by the agent."""
        pass

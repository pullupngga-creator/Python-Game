"""Service container (dependency injection / service locator)."""

from __future__ import annotations

from typing import Any

from .logger import get_logger


class ServiceContainer:
    """Simple service locator for centralising shared game systems.

    Systems are registered by string name and retrieved by name.
    ``LazyService`` entries are instantiated on first access so that
    expensive objects are only created when actually needed.
    """

    def __init__(self) -> None:
        self._services: dict[str, Any] = {}
        self._factories: dict[str, Any] = {}  # lazy factories
        self._logger = get_logger()

    # ── registration ────────────────────────────────────────────────────

    def register(self, name: str, service: Any) -> None:
        """Register an already-constructed service instance."""
        self._services[name] = service

    def register_factory(self, name: str, factory: Any) -> None:
        """Register a lazy factory; *factory* is called on first ``get``."""
        self._factories[name] = factory

    # ── retrieval ───────────────────────────────────────────────────────

    def get(self, name: str) -> Any:
        """Return the service registered under *name*.

        Raises ``KeyError`` if the name is unknown.
        """
        if name in self._services:
            return self._services[name]
        if name in self._factories:
            service = self._factories[name]()
            self._services[name] = service
            del self._factories[name]
            return service
        raise KeyError(f"No service registered under '{name}'")

    def get_or_none(self, name: str) -> Any | None:
        """Return the service or ``None`` if not registered."""
        try:
            return self.get(name)
        except KeyError:
            return None

    def has(self, name: str) -> bool:
        """Check whether a service is registered (eager or lazy)."""
        return name in self._services or name in self._factories

    # ── housekeeping ────────────────────────────────────────────────────

    def unregister(self, name: str) -> None:
        """Remove a service registration."""
        self._services.pop(name, None)
        self._factories.pop(name, None)

    def clear(self) -> None:
        """Remove all registrations."""
        self._services.clear()
        self._factories.clear()

    def names(self) -> list[str]:
        """Return all registered service names."""
        return list(set(self._services) | set(self._factories))

    def __repr__(self) -> str:
        eager = len(self._services)
        lazy = len(self._factories)
        return f"<ServiceContainer eager={eager} lazy={lazy}>"

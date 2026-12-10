from __future__ import annotations

from typing import Any, Dict, Optional

from ..client_base import ClientBase


class PayoutMethodsService(ClientBase):
    """Public merchant API — generated from OpenAPI allowlist."""

    def create(self, body: Optional[Dict[str, Any]] = None) -> Any:
        """Add a payout method"""
        path = "/payout-methods"
        return self._request("POST", path, data=body)

    def delete(self, id: str) -> Any:
        """Delete a payout method"""
        path = "/payout-methods/{id}"
        path = path.replace("{id}", str(id))
        return self._request("DELETE", path)

    def get(self, id: str) -> Any:
        """Retrieve a payout method"""
        path = "/payout-methods/{id}"
        path = path.replace("{id}", str(id))
        return self._request("GET", path)

    def list(self) -> Any:
        """List payout methods"""
        path = "/payout-methods"
        return self._request("GET", path)

    def set_default(self, id: str) -> Any:
        """Set the default payout method"""
        path = "/payout-methods/{id}/default"
        path = path.replace("{id}", str(id))
        return self._request("POST", path)

    def update(self, id: str, body: Optional[Dict[str, Any]] = None) -> Any:
        """Update a payout method"""
        path = "/payout-methods/{id}"
        path = path.replace("{id}", str(id))
        return self._request("PATCH", path, data=body)


from __future__ import annotations

from typing import Any, Dict, Iterator, Optional

from ..client_base import ClientBase


class CompanyFormationsService(ClientBase):
    """Create a company through the public merchant API.

    Identity document text is sent to the API and stored encrypted.
    Responses contain document metadata only. This client does not decrypt them.
    Pass idempotency_key on create, submit, and create_checkout.
    update and upload_document are the founder reply: while status is
    needs_founder, either call returns the file to in_progress.
    """

    def create(
        self,
        body: Optional[Dict[str, Any]] = None,
        idempotency_key: Optional[str] = None,
    ) -> Any:
        """Create a company file. Requires idempotency_key."""
        path = "/company-formations"
        return self._request(
            "POST", path, data=body, idempotency_key=idempotency_key
        )

    def create_checkout(
        self,
        id: str,
        body: Optional[Dict[str, Any]] = None,
        idempotency_key: Optional[str] = None,
    ) -> Any:
        """Pay the company file. Requires idempotency_key."""
        path = "/company-formations/{id}/checkout"
        path = path.replace("{id}", str(id))
        return self._request(
            "POST", path, data=body, idempotency_key=idempotency_key
        )

    def get(self, id: str) -> Any:
        """Retrieve a company file"""
        path = "/company-formations/{id}"
        path = path.replace("{id}", str(id))
        return self._request("GET", path)

    def get_quote(self, id: str) -> Any:
        """Company file quote"""
        path = "/company-formations/{id}/quote"
        path = path.replace("{id}", str(id))
        return self._request("GET", path)

    def get_requirements(self, params: Optional[Dict[str, Any]] = None) -> Any:
        """Company formation requirements"""
        path = "/company-formations/requirements"
        return self._request("GET", path, params=params)

    def list(self, params: Optional[Dict[str, Any]] = None) -> Any:
        """List company files"""
        path = "/company-formations"
        return self._request("GET", path, params=params)

    def list_all(self, params: Optional[Dict[str, Any]] = None) -> Iterator[Any]:
        """Yield every company file, following next_cursor."""
        cursor = None if params is None else params.get("cursor")
        while True:
            query: Dict[str, Any] = dict(params or {})
            if cursor:
                query["cursor"] = cursor
            page = self.list(params=query)
            if not isinstance(page, dict):
                break
            items = page.get("data") or []
            for item in items:
                yield item
            next_cursor = page.get("next_cursor")
            if (
                not page.get("has_more")
                or next_cursor is None
                or next_cursor == ""
            ):
                break
            cursor = next_cursor

    def submit(
        self,
        id: str,
        body: Optional[Dict[str, Any]] = None,
        idempotency_key: Optional[str] = None,
    ) -> Any:
        """Submit a company file. Requires idempotency_key."""
        path = "/company-formations/{id}/submit"
        path = path.replace("{id}", str(id))
        return self._request(
            "POST", path, data=body, idempotency_key=idempotency_key
        )

    def update(self, id: str, body: Optional[Dict[str, Any]] = None) -> Any:
        """Update a company file draft.

        A file in needs_founder can be updated too. That reply returns it
        to in_progress.
        """
        path = "/company-formations/{id}"
        path = path.replace("{id}", str(id))
        return self._request("PATCH", path, data=body)

    def upload_document(
        self, id: str, body: Optional[Dict[str, Any]] = None
    ) -> Any:
        """Upload a company document.

        The API encrypts identity document text. The response is metadata only.
        A file in needs_founder accepts this upload and returns to in_progress.
        """
        path = "/company-formations/{id}/documents"
        path = path.replace("{id}", str(id))
        return self._request("POST", path, data=body)

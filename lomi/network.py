"""lomi. Network resources (hand-written, not regenerated from OpenAPI).

lomi. Network lets an Operator organization charge on behalf of Member
Accounts (``acct_…``):

* **Direct charges**: call the regular endpoints with ``Lomi-Account`` set
  (``LomiClient(api_key=..., account="acct_…")`` or ``client.with_account(...)``).
* **Destination charges**: charge on your own account and pass
  ``transfer_data={"destination": "acct_…"}`` (+ ``application_fee_amount``).
* **Separate charges and transfers**: charge with a ``transfer_group`` and move
  funds later with :meth:`TransfersResource.create`.

Transfers and every ``client.network`` call are Operator-level calls: they use
your Operator API key and never send ``Lomi-Account`` (this module strips the
client default for those routes).

Two-step money confirmation
---------------------------
``POST /transfers`` and ``POST /transfers/{id}/reversals`` follow the same
preview/confirm flow as refunds and payouts. The first call (without
``confirmation_token``) returns::

    {"requires_confirmation": True, "confirmation_token": "…",
     "expires_at": "…", "preview": {...}}

Call again with ``confirmation_token`` set to execute. ``Idempotency-Key`` is
required on the executing call; the SDK generates a UUID when you do not pass
``idempotency_key`` and :meth:`TransfersResource.create_confirmed` /
:meth:`TransfersResource.reverse_confirmed` reuse the same key for both calls.
"""

from __future__ import annotations

import uuid
from typing import Any, Dict, Iterator, Optional

from .client_base import ClientBase

# Explicitly send no Lomi-Account header (Operator-level routes).
OPERATOR = ""


def is_confirmation_required(value: Any) -> bool:
    """True when the API returned a money-confirmation preview."""
    return isinstance(value, dict) and value.get("requires_confirmation") is True


def _drop_none(payload: Dict[str, Any]) -> Dict[str, Any]:
    return {k: v for k, v in payload.items() if v is not None}


class TransfersResource(ClientBase):
    """``/transfers`` — move Operator funds to Member Accounts."""

    def create(
        self,
        amount: int,
        currency_code: str,
        destination: str,
        transfer_group: Optional[str] = None,
        source_transaction_id: Optional[str] = None,
        description: Optional[str] = None,
        metadata: Optional[Dict[str, Any]] = None,
        confirmation_token: Optional[str] = None,
        idempotency_key: Optional[str] = None,
    ) -> Dict[str, Any]:
        """Create a transfer (``POST /transfers``).

        Without ``confirmation_token`` the API answers with a preview; call again
        with the returned token to execute. Pass the same ``idempotency_key`` on
        both calls (auto-generated when omitted).
        """
        body = _drop_none(
            {
                "amount": amount,
                "currency_code": currency_code,
                "destination": destination,
                "transfer_group": transfer_group,
                "source_transaction_id": source_transaction_id,
                "description": description,
                "metadata": metadata,
                "confirmation_token": confirmation_token,
            }
        )
        return self._request(
            "POST",
            "/transfers",
            data=body,
            account=OPERATOR,
            idempotency_key=idempotency_key or str(uuid.uuid4()),
        )

    def create_confirmed(self, **kwargs: Any) -> Dict[str, Any]:
        """Preview then execute a transfer (two HTTP calls, one idempotency key)."""
        kwargs.setdefault("idempotency_key", str(uuid.uuid4()))
        kwargs.pop("confirmation_token", None)
        first = self.create(**kwargs)
        if not is_confirmation_required(first):
            return first
        second = self.create(confirmation_token=first["confirmation_token"], **kwargs)
        if is_confirmation_required(second):
            raise RuntimeError("lomi. API asked for confirmation twice; aborting transfer.")
        return second

    def list(
        self,
        destination: Optional[str] = None,
        transfer_group: Optional[str] = None,
        source_transaction_id: Optional[str] = None,
        transfer_type: Optional[str] = None,
        cursor: Optional[str] = None,
        limit: Optional[int] = None,
    ) -> Dict[str, Any]:
        """List transfers created by your Network (``GET /transfers``)."""
        params = _drop_none(
            {
                "destination": destination,
                "transfer_group": transfer_group,
                "source_transaction_id": source_transaction_id,
                "transfer_type": transfer_type,
                "cursor": cursor,
                "limit": limit,
            }
        )
        return self._request("GET", "/transfers", params=params, account=OPERATOR)

    def list_all(self, **filters: Any) -> Iterator[Dict[str, Any]]:
        """Iterate every transfer across cursor pages."""
        cursor = filters.pop("cursor", None)
        while True:
            page = self.list(cursor=cursor, **filters)
            for item in page.get("data", []):
                yield item
            if not page.get("has_more") or not page.get("next_cursor"):
                return
            cursor = page["next_cursor"]

    def retrieve(self, id: str) -> Dict[str, Any]:
        """Retrieve one transfer (``GET /transfers/{id}``)."""
        return self._request("GET", f"/transfers/{id}", account=OPERATOR)

    get = retrieve

    def reverse(
        self,
        id: str,
        amount: Optional[int] = None,
        description: Optional[str] = None,
        metadata: Optional[Dict[str, Any]] = None,
        confirmation_token: Optional[str] = None,
        idempotency_key: Optional[str] = None,
    ) -> Dict[str, Any]:
        """Reverse a transfer fully or partially (``POST /transfers/{id}/reversals``).

        Same two-step confirmation as :meth:`create`.
        """
        body = _drop_none(
            {
                "amount": amount,
                "description": description,
                "metadata": metadata,
                "confirmation_token": confirmation_token,
            }
        )
        return self._request(
            "POST",
            f"/transfers/{id}/reversals",
            data=body,
            account=OPERATOR,
            idempotency_key=idempotency_key or str(uuid.uuid4()),
        )

    def reverse_confirmed(self, id: str, **kwargs: Any) -> Dict[str, Any]:
        """Preview then execute a reversal (two HTTP calls, one idempotency key)."""
        kwargs.setdefault("idempotency_key", str(uuid.uuid4()))
        kwargs.pop("confirmation_token", None)
        first = self.reverse(id, **kwargs)
        if not is_confirmation_required(first):
            return first
        second = self.reverse(id, confirmation_token=first["confirmation_token"], **kwargs)
        if is_confirmation_required(second):
            raise RuntimeError("lomi. API asked for confirmation twice; aborting reversal.")
        return second


class BalanceResource(ClientBase):
    """``GET /accounts/balance`` — your balance, or a Member Account's with ``account``."""

    def retrieve(self, account: Optional[str] = None) -> Any:
        """Balance rows ``[{currency_code, balance, last_updated}]``.

        ``account="acct_…"`` reads the Member Account balance (``Lomi-Account``).
        Defaults to the client-level account when set.
        """
        return self._request("GET", "/accounts/balance", account=account)

    get = retrieve


class NetworkAccountsResource(ClientBase):
    """``/network/accounts`` — Member Accounts managed by your Operator."""

    def create_login_link(self, account: str) -> Dict[str, Any]:
        """Single-use dashboard login link for a Member Account.

        ``POST /network/accounts/{account}/login_links`` →
        ``{object: "login_link", account, url, created_at, expires_at}``.
        """
        return self._request(
            "POST", f"/network/accounts/{account}/login_links", account=OPERATOR
        )

    def list(self, **filters: Any) -> Dict[str, Any]:
        """List members (``GET /network/accounts``): ``limit``, ``cursor``, ``search``, ``status``."""
        return self._request(
            "GET", "/network/accounts", params=_drop_none(filters), account=OPERATOR
        )

    def retrieve(self, account: str) -> Dict[str, Any]:
        """Read one member (``GET /network/accounts/{account}``)."""
        return self._request("GET", f"/network/accounts/{account}", account=OPERATOR)

    get = retrieve

    def update(self, account: str, **fields: Any) -> Dict[str, Any]:
        """Set ``status`` to restricted, suspended or terminated (``PATCH /network/accounts/{account}``)."""
        return self._request(
            "PATCH", f"/network/accounts/{account}", data=_drop_none(fields), account=OPERATOR
        )

    def activate(self, account: str, **fields: Any) -> Dict[str, Any]:
        """Activate the membership and grant capabilities (``POST …/activate``)."""
        return self._request(
            "POST", f"/network/accounts/{account}/activate", data=_drop_none(fields), account=OPERATOR
        )

    def set_capability(self, account: str, **fields: Any) -> Dict[str, Any]:
        """Grant or revoke one capability (``POST …/capabilities``)."""
        return self._request(
            "POST", f"/network/accounts/{account}/capabilities", data=_drop_none(fields), account=OPERATOR
        )

    def set_fee_rule(self, account: str, fee_rule_id: Optional[str]) -> Dict[str, Any]:
        """Assign a member fee rule, or ``None`` to use the default (``POST …/fee-rule``)."""
        return self._request(
            "POST", f"/network/accounts/{account}/fee-rule", data={"fee_rule_id": fee_rule_id}, account=OPERATOR
        )

    def upload_document(self, account: str, **fields: Any) -> Dict[str, Any]:
        """Send a verification document (``POST …/documents``)."""
        return self._request(
            "POST", f"/network/accounts/{account}/documents", data=_drop_none(fields), account=OPERATOR
        )

    def get_kyc(self, account: str) -> Dict[str, Any]:
        """Verification status and requirements (``GET …/kyc``)."""
        return self._request("GET", f"/network/accounts/{account}/kyc", account=OPERATOR)

    def list_payout_methods(self, account: str) -> Any:
        """Member payout methods (``GET …/payout-methods``)."""
        return self._request("GET", f"/network/accounts/{account}/payout-methods", account=OPERATOR)

    def create_payout_method(self, account: str, **fields: Any) -> Dict[str, Any]:
        """Add a payout method for a member you provisioned (``POST …/payout-methods``).

        Mobile money takes ``mobile_provider="wave"`` or ``"mtn"``.
        """
        return self._request(
            "POST", f"/network/accounts/{account}/payout-methods", data=_drop_none(fields), account=OPERATOR
        )

    def delete_payout_method(self, account: str, id: str) -> Any:
        """Remove a member payout method (``DELETE …/payout-methods/{id}``)."""
        return self._request(
            "DELETE", f"/network/accounts/{account}/payout-methods/{id}", account=OPERATOR
        )


class NetworkEnrollmentsResource(ClientBase):
    """``/network/enrollments`` — member invites."""

    def create(self, **fields: Any) -> Dict[str, Any]:
        """Create an invite; the response carries ``invite_url`` (``POST /network/enrollments``)."""
        return self._request("POST", "/network/enrollments", data=_drop_none(fields), account=OPERATOR)

    def list(self, **filters: Any) -> Dict[str, Any]:
        """List invites, or pass ``email`` to find one (``GET /network/enrollments``)."""
        return self._request(
            "GET", "/network/enrollments", params=_drop_none(filters), account=OPERATOR
        )

    def cancel(self, id: str) -> Dict[str, Any]:
        """Revoke an open invite (``POST /network/enrollments/{id}/cancel``)."""
        return self._request("POST", f"/network/enrollments/{id}/cancel", account=OPERATOR)

    def send(self, id: str, **fields: Any) -> Dict[str, Any]:
        """Email the invite link again (``POST /network/enrollments/{id}/send``)."""
        return self._request(
            "POST", f"/network/enrollments/{id}/send", data=_drop_none(fields), account=OPERATOR
        )


class NetworkProfileResource(ClientBase):
    """``/network/profile`` and ``/network/live-requests`` — Operator setup."""

    def retrieve(self) -> Dict[str, Any]:
        """Read the Operator profile (``GET /network/profile``)."""
        return self._request("GET", "/network/profile", account=OPERATOR)

    get = retrieve

    def setup(self, **fields: Any) -> Dict[str, Any]:
        """Create the Operator profile and collectors (``POST /network/profile``)."""
        return self._request("POST", "/network/profile", data=_drop_none(fields), account=OPERATOR)

    def update(self, **fields: Any) -> Dict[str, Any]:
        """Change the Operator profile (``PATCH /network/profile``)."""
        return self._request("PATCH", "/network/profile", data=_drop_none(fields), account=OPERATOR)

    def request_live(self, **fields: Any) -> Dict[str, Any]:
        """Ask lomi. for live access (``POST /network/live-requests``)."""
        return self._request(
            "POST", "/network/live-requests", data=_drop_none(fields), account=OPERATOR
        )


class NetworkFeeRulesResource(ClientBase):
    """``/network/fee-rules`` — Operator fee rules."""

    def list(self) -> Any:
        """List fee rules (``GET /network/fee-rules``)."""
        return self._request("GET", "/network/fee-rules", account=OPERATOR)

    def create(self, **fields: Any) -> Dict[str, Any]:
        """Create a fee rule (``POST /network/fee-rules``)."""
        return self._request("POST", "/network/fee-rules", data=_drop_none(fields), account=OPERATOR)

    def update(self, id: str, **fields: Any) -> Dict[str, Any]:
        """Change a fee rule; ``is_default=True`` makes it the default (``PATCH /network/fee-rules/{id}``)."""
        return self._request(
            "PATCH", f"/network/fee-rules/{id}", data=_drop_none(fields), account=OPERATOR
        )


class NetworkAccountSessionsResource(ClientBase):
    """``/network/account-sessions`` — client secrets for embedded components."""

    def create(
        self,
        account: str,
        components: Optional[Dict[str, Dict[str, bool]]] = None,
    ) -> Dict[str, Any]:
        """Create an account session for embedded Member onboarding/payments UI.

        ``components`` keys: ``onboarding``, ``payments``, ``payouts``,
        ``balance``, ``notification_banner`` (each ``{"enabled": bool}``).
        Returns ``{object: "account_session", account, client_secret,
        expires_at, components, embed_base_url}``.
        """
        body: Dict[str, Any] = {"account": account}
        if components is not None:
            body["components"] = components
        return self._request(
            "POST", "/network/account-sessions", data=body, account=OPERATOR
        )


class NetworkResource(ClientBase):
    """``client.network`` — Operator profile, fee rules, invites, members, sessions."""

    def __init__(self, client: Any):
        super().__init__(client)
        self.profile = NetworkProfileResource(client)
        self.fee_rules = NetworkFeeRulesResource(client)
        self.enrollments = NetworkEnrollmentsResource(client)
        self.accounts = NetworkAccountsResource(client)
        self.account_sessions = NetworkAccountSessionsResource(client)

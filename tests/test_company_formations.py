"""Company formations: paths, idempotency, founder reply, no decryption."""
import unittest
from unittest import mock

from lomi import LomiClient


class _FakeResponse:
    def __init__(self, payload, status_code=200):
        self._payload = payload
        self.status_code = status_code
        self.content = b"{}"
        self.text = "{}"

    def json(self):
        return self._payload


DOCUMENT = {
    "id": "doc_PASSPORT01",
    "kind": "passport",
    "filename": "passport.txt",
    "mime": "text/plain",
    "source": "uploaded",
    "encrypted": True,
    "sha256": "a1b2c3",
    "signed_at": None,
}

FORMATION = {
    "id": "frm_BENINFILE",
    "status": "draft",
    "documents": [DOCUMENT],
}


def _headers(session, call):
    merged = dict(session.headers)
    for key, value in (call.kwargs.get("headers") or {}).items():
        if value is None:
            merged.pop(key, None)
        else:
            merged[key] = value
    return merged


class TestCompanyFormations(unittest.TestCase):
    def setUp(self):
        self.client = LomiClient(api_key="lomi_sk_test_x")

    def test_writes_that_require_an_idempotency_key(self):
        with mock.patch.object(
            self.client.session,
            "request",
            return_value=_FakeResponse(FORMATION, 201),
        ) as req:
            self.client.company_formations.create(
                {"country": "BJ", "legal_form": "SARL"},
                idempotency_key="idem-create",
            )
            self.client.company_formations.submit(
                "frm_BENINFILE",
                {"signer_name": "Awa Dossou"},
                idempotency_key="idem-submit",
            )
            self.client.company_formations.create_checkout(
                "frm_BENINFILE",
                {"payout_account_name": "Awa Dossou"},
                idempotency_key="idem-pay",
            )
        create, submit, checkout = req.call_args_list
        base = self.client.base_url
        self.assertEqual(create.kwargs["method"], "POST")
        self.assertEqual(create.kwargs["url"], f"{base}/company-formations")
        self.assertEqual(
            create.kwargs["json"], {"country": "BJ", "legal_form": "SARL"}
        )
        self.assertEqual(_headers(self.client.session, create)["Idempotency-Key"], "idem-create")
        self.assertEqual(submit.kwargs["method"], "POST")
        self.assertEqual(
            submit.kwargs["url"], f"{base}/company-formations/frm_BENINFILE/submit"
        )
        self.assertEqual(submit.kwargs["json"], {"signer_name": "Awa Dossou"})
        self.assertEqual(_headers(self.client.session, submit)["Idempotency-Key"], "idem-submit")
        self.assertEqual(checkout.kwargs["method"], "POST")
        self.assertEqual(
            checkout.kwargs["url"],
            f"{base}/company-formations/frm_BENINFILE/checkout",
        )
        self.assertEqual(
            checkout.kwargs["json"], {"payout_account_name": "Awa Dossou"}
        )
        self.assertEqual(_headers(self.client.session, checkout)["Idempotency-Key"], "idem-pay")

    def test_omitted_idempotency_key_is_not_invented(self):
        with mock.patch.object(
            self.client.session,
            "request",
            return_value=_FakeResponse(FORMATION, 201),
        ) as req:
            self.client.company_formations.create({"country": "BJ", "legal_form": "SARL"})
        self.assertNotIn("Idempotency-Key", _headers(self.client.session, req.call_args))

    def test_reads_founder_reply_and_documents_stay_metadata(self):
        replied = {**FORMATION, "status": "in_progress", "documents": [DOCUMENT]}
        with mock.patch.object(
            self.client.session, "request", return_value=_FakeResponse(replied)
        ) as req:
            got = self.client.company_formations.get("frm_BENINFILE")
            updated = self.client.company_formations.update(
                "frm_BENINFILE", {"draft_step": "people"}
            )
            uploaded = self.client.company_formations.upload_document(
                "frm_BENINFILE",
                {
                    "kind": "passport",
                    "filename": "passport.txt",
                    "mime": "text/plain",
                    "text": "PASSPORT-BJ-998877",
                },
            )
            self.client.company_formations.get_quote("frm_BENINFILE")
            self.client.company_formations.get_requirements(
                {"country": "BJ", "legal_form": "SARL"}
            )
            listed = self.client.company_formations.list({"limit": 20})
        self.assertEqual(got["documents"], [DOCUMENT])
        self.assertTrue(got["documents"][0]["encrypted"])
        self.assertNotIn("text", got["documents"][0])
        self.assertEqual(updated["status"], "in_progress")
        self.assertEqual(uploaded["documents"], [DOCUMENT])
        self.assertEqual(listed["documents"], [DOCUMENT])
        base = self.client.base_url
        get, update, upload, quote, requirements, listing = req.call_args_list
        self.assertEqual(get.kwargs["method"], "GET")
        self.assertEqual(get.kwargs["url"], f"{base}/company-formations/frm_BENINFILE")
        self.assertEqual(update.kwargs["method"], "PATCH")
        self.assertEqual(update.kwargs["url"], f"{base}/company-formations/frm_BENINFILE")
        self.assertEqual(update.kwargs["json"], {"draft_step": "people"})
        self.assertEqual(upload.kwargs["method"], "POST")
        self.assertEqual(
            upload.kwargs["url"],
            f"{base}/company-formations/frm_BENINFILE/documents",
        )
        self.assertEqual(upload.kwargs["json"]["text"], "PASSPORT-BJ-998877")
        self.assertNotIn("Idempotency-Key", _headers(self.client.session, upload))
        self.assertEqual(
            quote.kwargs["url"], f"{base}/company-formations/frm_BENINFILE/quote"
        )
        self.assertEqual(
            requirements.kwargs["url"], f"{base}/company-formations/requirements"
        )
        self.assertEqual(
            requirements.kwargs["params"], {"country": "BJ", "legal_form": "SARL"}
        )
        self.assertEqual(listing.kwargs["method"], "GET")
        self.assertEqual(listing.kwargs["url"], f"{base}/company-formations")
        self.assertEqual(listing.kwargs["params"], {"limit": 20})

    def test_list_all_follows_next_cursor(self):
        pages = [
            _FakeResponse(
                {
                    "object": "list",
                    "data": [{"id": "frm_1", "documents": [DOCUMENT]}],
                    "has_more": True,
                    "next_cursor": "c2",
                }
            ),
            _FakeResponse(
                {
                    "object": "list",
                    "data": [{"id": "frm_2", "documents": []}],
                    "has_more": False,
                    "next_cursor": None,
                }
            ),
        ]
        with mock.patch.object(
            self.client.session, "request", side_effect=pages
        ) as req:
            ids = [row["id"] for row in self.client.company_formations.list_all({"limit": 1})]
        self.assertEqual(ids, ["frm_1", "frm_2"])
        first, second = req.call_args_list
        self.assertEqual(first.kwargs["params"], {"limit": 1})
        self.assertEqual(second.kwargs["params"], {"limit": 1, "cursor": "c2"})
        self.assertEqual(first.kwargs["url"], f"{self.client.base_url}/company-formations")


if __name__ == "__main__":
    unittest.main()

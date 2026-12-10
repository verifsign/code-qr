import unittest

from flask import Flask

from integration.crm.signature_blueprint import create_signature_blueprint


class FakeSignatureService:
    output_folder = "/tmp"

    def __init__(self):
        self.sign_calls = 0
        self.list_calls = 0

    def get_payload(self, envelope_id):
        return {"id": envelope_id, "statut": "Termine", "sigs": []}

    def list_all(self, statut=None):
        self.list_calls += 1
        return [{"id": "ENV1", "statut": statut or "Termine"}]

    def create_for_dossier(self, dossier_id, intitule_document=None, signataires_initiaux=None):
        return {"envelope_id": "ENV1", "dossier_id": dossier_id}

    def record_signature(self, envelope_id, nom, role="", email="", ip="", signe_le=None):
        self.sign_calls += 1
        return {"envelope_id": envelope_id, "nom": nom}

    def seal_envelope(self, envelope_id, pdf_path=None):
        return {"envelope_id": envelope_id, "statut": "Termine"}

    def generate_qr(self, envelope_id, mode="id"):
        return {"envelope_id": envelope_id, "url": f"https://example.test/?id={envelope_id}"}

    def list_by_dossier(self, dossier_id):
        return [{"dossier_id": dossier_id}]


def make_client(**blueprint_kwargs):
    service = FakeSignatureService()
    app = Flask(__name__)
    app.register_blueprint(create_signature_blueprint(service, **blueprint_kwargs))
    return app.test_client(), service


class SignatureBlueprintAuthTest(unittest.TestCase):
    def test_public_verification_payload_remains_readable(self):
        client, _ = make_client()

        response = client.get("/api/signature/enveloppe/ENV1")

        self.assertEqual(response.status_code, 200)
        self.assertEqual(response.get_json()["id"], "ENV1")

    def test_unauthenticated_mutation_is_rejected(self):
        client, service = make_client(api_token="secret-token")

        response = client.post(
            "/api/signature/enveloppe/ENV1/signer",
            json={"nom": "Mallory"},
        )

        self.assertEqual(response.status_code, 401)
        self.assertEqual(service.sign_calls, 0)

    def test_bearer_token_allows_mutation(self):
        client, service = make_client(api_token="secret-token")

        response = client.post(
            "/api/signature/enveloppe/ENV1/signer",
            headers={"Authorization": "Bearer secret-token"},
            json={"nom": "Alice"},
        )

        self.assertEqual(response.status_code, 200)
        self.assertEqual(response.get_json()["nom"], "Alice")
        self.assertEqual(service.sign_calls, 1)

    def test_listing_routes_are_protected(self):
        client, service = make_client(api_token="secret-token")

        response = client.get("/api/signature/enveloppes")

        self.assertEqual(response.status_code, 401)
        self.assertEqual(service.list_calls, 0)

    def test_application_auth_callback_can_allow_requests(self):
        client, service = make_client(require_auth=lambda: True)

        response = client.get("/api/signature/enveloppes")

        self.assertEqual(response.status_code, 200)
        self.assertEqual(service.list_calls, 1)


if __name__ == "__main__":
    unittest.main()

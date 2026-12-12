import json
import ssl
import tempfile
import threading
import unittest
from datetime import datetime, timedelta, timezone
from http.server import BaseHTTPRequestHandler, HTTPServer
from pathlib import Path

import requests

from cryptography import x509
from cryptography.hazmat.primitives import hashes, serialization
from cryptography.hazmat.primitives.asymmetric import rsa
from cryptography.x509.oid import NameOID

from scripts.trmnl_transport import GuardedSession, TransportPolicyError


class _Handler(BaseHTTPRequestHandler):
    records = []

    def do_POST(self):
        body = self.rfile.read(int(self.headers.get("Content-Length", "0")))
        type(self).records.append((self.path, self.headers.get("ID"), self.headers.get("access-token"), json.loads(body)))
        self.send_response(200)
        self.end_headers()
        self.wfile.write(b"ok")

    def log_message(self, *_args):
        pass


class _FixtureServer:
    def __init__(self, directory: Path):
        self.directory = directory
        self.server = HTTPServer(("127.0.0.1", 0), _Handler)
        self.context = ssl.SSLContext(ssl.PROTOCOL_TLS_SERVER)
        self.context.load_cert_chain(directory / "server.pem", directory / "server-key.pem")
        self.server.socket = self.context.wrap_socket(self.server.socket, server_side=True)
        self.thread = threading.Thread(target=self.server.serve_forever, daemon=True)

    @property
    def url(self):
        return f"https://localhost:{self.server.server_port}/api/webhook?fixture=1"

    def __enter__(self):
        self.thread.start()
        return self

    def __exit__(self, *_args):
        self.server.shutdown()
        self.server.server_close()
        self.thread.join(timeout=2)


def _make_certificate_fixture(directory: Path):
    key = rsa.generate_private_key(public_exponent=65537, key_size=2048)
    subject = x509.Name([x509.NameAttribute(NameOID.COMMON_NAME, "localhost")])
    cert = (
        x509.CertificateBuilder()
        .subject_name(subject)
        .issuer_name(subject)
        .public_key(key.public_key())
        .serial_number(x509.random_serial_number())
        .not_valid_before(datetime.now(timezone.utc) - timedelta(minutes=1))
        .not_valid_after(datetime.now(timezone.utc) + timedelta(days=1))
        .add_extension(x509.SubjectAlternativeName([x509.DNSName("localhost")]), critical=False)
        .sign(key, hashes.SHA256())
    )
    (directory / "server-key.pem").write_bytes(key.private_bytes(serialization.Encoding.PEM, serialization.PrivateFormat.TraditionalOpenSSL, serialization.NoEncryption()))
    (directory / "server.pem").write_bytes(cert.public_bytes(serialization.Encoding.PEM))
    (directory / "trusted-ca.pem").write_bytes(cert.public_bytes(serialization.Encoding.PEM))


class GuardedTransportTests(unittest.TestCase):
    def setUp(self):
        _Handler.records.clear()

    def test_trusted_https_preserves_webhook_contract_and_headers(self):
        with tempfile.TemporaryDirectory() as tmp:
            root = Path(tmp)
            _make_certificate_fixture(root)
            with _FixtureServer(root) as server:
                session = GuardedSession(policy="https", ca_bundle=str(root / "trusted-ca.pem"))
                response = session.post(server.url, json={"merge_variables": {"status": "fixture"}}, headers={"ID": "fixture-device", "access-token": "fixture-token"}, timeout=2)
                self.assertEqual(response.status_code, 200)
                self.assertEqual(_Handler.records, [("/api/webhook?fixture=1", "fixture-device", "fixture-token", {"merge_variables": {"status": "fixture"}})])

    def test_wrong_trust_fails_without_http_retry(self):
        with tempfile.TemporaryDirectory() as tmp:
            root = Path(tmp)
            _make_certificate_fixture(root)
            with _FixtureServer(root) as server:
                session = GuardedSession(policy="https", ca_bundle=True)
                with self.assertRaises(requests.exceptions.SSLError):
                    session.post(server.url, json={"merge_variables": {}}, timeout=2)
                self.assertEqual(_Handler.records, [])

    def test_https_policy_rejects_downgrade_before_network(self):
        session = GuardedSession(policy="https")
        with self.assertRaises(TransportPolicyError):
            session.post("http://127.0.0.1:1/api/webhook", json={"merge_variables": {}}, timeout=1)

    def test_legacy_policy_keeps_existing_loopback_http_compatibility(self):
        server = HTTPServer(("127.0.0.1", 0), _Handler)
        thread = threading.Thread(target=server.serve_forever, daemon=True)
        thread.start()
        try:
            session = GuardedSession(policy="legacy")
            response = session.post(f"http://127.0.0.1:{server.server_port}/api/webhook", json={"merge_variables": {"ok": True}}, timeout=2)
            self.assertEqual(response.status_code, 200)
            self.assertEqual(_Handler.records[-1][3], {"merge_variables": {"ok": True}})
        finally:
            server.shutdown()
            server.server_close()
            thread.join(timeout=2)

    def test_strict_policy_does_not_follow_redirects(self):
        class RedirectHandler(BaseHTTPRequestHandler):
            hit = False

            def do_POST(self):
                type(self).hit = True
                self.send_response(302)
                self.send_header("Location", "http://127.0.0.1:1/downgrade")
                self.end_headers()

            def log_message(self, *_args):
                pass

        with tempfile.TemporaryDirectory() as tmp:
            root = Path(tmp)
            _make_certificate_fixture(root)
            srv = HTTPServer(("127.0.0.1", 0), RedirectHandler)
            context = ssl.SSLContext(ssl.PROTOCOL_TLS_SERVER)
            context.load_cert_chain(root / "server.pem", root / "server-key.pem")
            srv.socket = context.wrap_socket(srv.socket, server_side=True)
            thread = threading.Thread(target=srv.serve_forever, daemon=True)
            thread.start()
            try:
                with self.assertRaises(TransportPolicyError):
                    GuardedSession(policy="https", ca_bundle=str(root / "trusted-ca.pem")).post(
                        f"https://localhost:{srv.server_port}/", json={}, timeout=2
                    )
                self.assertTrue(RedirectHandler.hit)
            finally:
                srv.shutdown()
                srv.server_close()
                thread.join(timeout=2)


if __name__ == "__main__":
    unittest.main()

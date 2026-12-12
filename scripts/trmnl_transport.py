"""Guarded HTTP transport for LaraPaper webhook writers.

The default ``legacy`` policy preserves existing BYOS deployments. Set
TRMNL_TRANSPORT_POLICY=https to reject cleartext and redirects for LaraPaper
webhooks. Requests keeps normal certificate-chain and hostname validation;
TRMNL_TLS_CA_BUNDLE can point at an additional private CA bundle.
"""

from __future__ import annotations

import os
from urllib.parse import urlsplit

import requests


class TransportPolicyError(ValueError):
    """Raised when a URL violates the configured transport policy."""


class GuardedSession(requests.Session):
    def __init__(self, policy: str | None = None, ca_bundle: str | None = None):
        super().__init__()
        self.policy = (policy or os.getenv("TRMNL_TRANSPORT_POLICY", "legacy")).strip().lower()
        if self.policy not in {"legacy", "https"}:
            raise TransportPolicyError("TRMNL_TRANSPORT_POLICY must be 'legacy' or 'https'")
        self.ca_bundle = ca_bundle or os.getenv("TRMNL_TLS_CA_BUNDLE", "").strip() or True

    def request(self, method, url, *args, **kwargs):
        if self.policy == "https":
            parsed = urlsplit(url)
            if parsed.scheme.lower() != "https" or not parsed.hostname:
                raise TransportPolicyError("HTTPS transport policy requires an absolute HTTPS URL")
            # Don't allow a successful response to silently redirect to HTTP or
            # another origin where a webhook token could be exposed.
            kwargs["allow_redirects"] = False
            kwargs["verify"] = self.ca_bundle
        response = super().request(method, url, *args, **kwargs)
        if self.policy == "https" and 300 <= response.status_code < 400:
            response.close()
            raise TransportPolicyError("HTTPS transport policy refuses redirects")
        return response


def larapaper_session() -> GuardedSession:
    """Create a session for a LaraPaper writer, respecting the staged policy."""
    return GuardedSession()

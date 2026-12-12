# LaraPaper writer transport guard

`scripts/trmnl_transport.py` is shared by the HA dashboard, multi-calendar and
Sonos webhook writers. Its default `legacy` policy preserves the current
LaraPaper BYOS contract, including existing loopback/LAN HTTP installations.
It does not change `merge_variables`, webhook headers, device IDs, request
timeouts, or LaraPaper's device/API limits.

For a writer whose LaraPaper URL has a verified TLS endpoint, set
`TRMNL_TRANSPORT_POLICY=https`. The strict policy requires an absolute HTTPS
URL, keeps Requests' CA-chain and hostname checks enabled, and refuses to
follow redirects. A private trust root can be supplied with
`TRMNL_TLS_CA_BUNDLE=/path/to/ca-bundle.pem`. Certificate verification errors
fail the write; there is no HTTP fallback. Do not enable strict mode until the
writer points at a TLS origin that is reachable from that writer.

This is a transport guard, not proof of post-quantum key exchange. The client
TLS library and the proxy/origin negotiation still need a separate runtime
measurement. Rollback for a failed staged rollout is to restore the writer's
previous `TRMNL_TRANSPORT_POLICY` value; no live service or device needs a
restart for the environment-only rollback after the writer's normal reload.

Run the disconnected fixture with:

```powershell
python -m unittest tests.test_trmnl_transport -v
```

The tests create ephemeral localhost certificates and check trusted HTTPS,
rejection of wrong trust and HTTP downgrade, refusal to follow a redirect,
and legacy HTTP plus LaraPaper webhook contract compatibility.

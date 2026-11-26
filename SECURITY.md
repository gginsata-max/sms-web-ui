# Security Policy & Disclaimer

## Hobby Project Status

**SMS Web UI** is an experimental personal **hobby project** released under the [MIT License](LICENSE). It is provided **"AS IS"**, without warranty of any kind, and has **not** undergone a formal security audit or penetration test.

- The code may contain security vulnerabilities, logic bugs, or hardware-specific edge cases.
- The maintainer provides no SLA, guaranteed patches, or active support.

## Safe Deployment Recommendations

If you choose to run or fork this software on a real device:

1. **Do NOT expose port `7002` directly to the public internet.** Keep it bound to localhost, a private LAN, a VPN (WireGuard, Tailscale, ZeroTier), or behind a hardened reverse proxy.
2. **Always replace the default `ADMIN_PASSWORD`** in `.env` with a strong password before starting the service.
3. **Use TLS (`./scripts/generate_cert.sh` or reverse-proxy HTTPS)** so bearer tokens and cookies are not sent in cleartext over untrusted Wi-Fi.
4. **Keep ModemManager and OS packages up to date** and verify behavior on your own hardware before relying on it.

## Reporting Issues

Since this is a community-usable hobby repository, feel free to open an issue or pull request on GitHub for improvements or bug fixes—understanding that forks and self-maintained patches are encouraged under the MIT License.

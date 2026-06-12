# Security

- Room tokens are bearer secrets.
- TCP traffic is not encrypted in version 0.1.
- Use a trusted LAN, VPN, or an SSH/TLS tunnel for Internet collaboration.
- The server accepts portable scene data and enforces a 32 MiB packet limit.
- Adapters apply remote scene changes. Only join rooms controlled by people
  you trust.
- ZBrush scripts are generated locally and contain the selected executable,
  project, room, and exchange-file paths.

Future protocol versions should add TLS, per-user credentials, permissions,
content hashes, and optional signed operations before public Internet use.

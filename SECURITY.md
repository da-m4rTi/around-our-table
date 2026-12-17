# Security and privacy

Use a private network or VPN with a trusted HTTPS reverse proxy. The Docker host must be trusted. The app expects the proxy to overwrite forwarded protocol and host headers. Do not expose the database, application port or test configuration to the internet.

Keep setup, database and Django secrets outside the checkout. Backups contain names, dietary information, conversations, photographs and password hashes. Encrypt them before storing or transferring. Rotate any credentials suspected of exposure. Use **More → AI assistants → Manage access** to replace credentials or revoke access. Copy the one-time credentials only to protected storage.

People sharing a tablet can choose each other's names for wishes, chat and votes. Access to planning, approvals and administration requires individual sign-in. Only enable quick switching on trusted household devices.

Direct bearer tokens grant access to the selected tasks for 365 days. Store each copy in its assistant's protected credential store. The database keeps a checksum for verification. If a token might be exposed, use **Replace token** or **Remove access** immediately.

Opening the OAuth registration endpoint gives a client no household access. Client names are self-reported. Only approve connections you started and check the return address. Removing a browser connection invalidates its codes and tokens.

Agent scopes determine what leaves the installation. Grant each scope deliberately and review the external agent's handling of private data. Treat prompts, imported URLs, images and tool results as untrusted. Never supply account passwords in chat.

The published recipe checks compare recorded categories and ingredient names. A human must verify restrictions, substitutions, labels and cross-contact risk. No automated check can certify a dish as safe.

Report vulnerabilities using the repository's private vulnerability reporting feature. If unavailable, request a private contact channel in an issue without publishing sensitive details. Include a version and synthetic reproduction steps. Exclude real family data, tokens, cookies and database exports.

The HTTPS policy is host-only with a one-hour HSTS lifetime. Deployment checks W005 and W021 are expected for private installations. Subdomain enforcement and public preloading remain decisions for the domain operator.

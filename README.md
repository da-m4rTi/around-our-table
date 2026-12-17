# Around Our Table

A self-hosted family cookbook, meal planner and shopping list. One private household per installation, with English and German interfaces.

[Deutsch](docs/DE.md) · [Agent setup](docs/MCP.md) · [Architecture](docs/ARCHITECTURE.md) · [Roadmap](docs/ROADMAP.md) · [Security](SECURITY.md)

![Today screen showing a meal idea and family cookbook](docs/today.png)

## Plan just the meals you need

1. Create household accounts and managed profiles. Set typical absences, restrictions, likes and serving sizes.
2. Collect wishes and vote on recipe cards. A planner can pick an alternative, lock a dish or leave days open.
3. Add a few meals. Drag them to another day or use the move button. Schedule spare portions as leftovers and record what was actually left after cooking.
4. Review the draft, then publish. Compatible ingredient quantities are combined with staples and manual additions. Check off groceries as you shop.
5. For celebrations, add guests, courses and preparation tasks under More → Occasions.

The cookbook, voting, planning and list work independently. External agents can propose recipes from ideas, pasted text, URLs or photos, answer in shared threads, and prepare external baskets. An agent must be connected to process requests. No AI model, merchant login, store connector, ordering or payment client is bundled.

**Check ingredients and labels before serving.** A planner must resolve recorded conflicts before publication. Word matching and agent output may miss allergens, ambiguous ingredients and cross-contact.

## Quick start

Use a private Linux host with Docker Compose v2 or newer, OpenSSL and an HTTPS reverse proxy. The default installation builds the app from this checkout.

```sh
git clone https://github.com/da-m4rTi/around-our-table.git
cd around-our-table
cp .env.example .env
# Edit .env and set ORIGIN to your private HTTPS origin
scripts/init.sh
docker compose up -d --wait --build
docker compose ps
```

The installer creates three random files under `$HOME/.config/around-our-table`. To place them elsewhere, export an absolute `SECRET_DIR` before running both the installer and Compose. Keep that directory outside the checkout. The installer preserves existing files.

Route your HTTPS origin to the loopback port 8108. Preserve Host, overwrite X-Forwarded-Proto, restrict access to your LAN or VPN and allow uploads up to 9 MB. Configure trusted certificates on browsers and agent hosts. Example Caddy site for a host-based proxy on a private interface.

```caddyfile
table.example.org {
    tls internal
    reverse_proxy 127.0.0.1:8108
}
```

Open your configured origin. Read the one-time setup code locally from the private `setup` file and enter it in the first-run form. Create an administrator with a unique password. You can optionally include five illustrated recipes. Review their ingredients and allergens before publishing a menu.

Use **More → Add profile** to add people. Administrators manage the installation. Planners may publish and approve basket changes. Members can edit recipes and lists. To offer quick switching, enable it under **More → Settings**, then select a name from the avatar menu on a trusted device. This ends the privileged session. Sign out and sign in personally for protected actions.

Administrators can open an existing personal profile under **More → Family → Manage account** to change its role, username or password, or deactivate and reactivate the account. Deactivation ends personal sessions but does not remove the profile or restrict separately enabled shared-tablet access. Managed profiles have no personal account. At least one active administrator must remain.

The web app does not enforce password strength. Use a long, unique password for each account.

The family chat and the chats opened from a week, recipe, shopping list or occasion are separate conversations. Open each from its corresponding screen; an agent question links directly to its conversation.

### Use a prebuilt image

Linux amd64 hosts can use the public release archive with Docker, Git, curl and sha256sum. After configuring the HTTPS origin and running the installer, run these commands from a clean checkout. The download script verifies both the archive checksum and the image revision. The database image is pulled separately by Compose.

```sh
git fetch --tags
git checkout v0.1.2
scripts/load-image.sh
AOT_IMAGE=around-our-table:v0.1.2 docker compose up -d --wait --no-build
```

Set `AOT_IMAGE` in your local `.env` to persist the version. Keep the matching Compose files and tag together on upgrades.

## Optional agent access

Administrators can open **More → AI assistants** to copy the MCP URL. Use **Create bearer token** to grant specific permissions and paste the token into the assistant. Browser OAuth and manual service credentials are also available. Read [Connecting agents](docs/MCP.md) before granting any access. Agents use the protected HTTPS MCP endpoint; an optional outbound Hermes webhook can wake a configured agent when matching work is queued or a shared chat message is posted. A shopping client can see the list and its own cart. A planning client can read named dietary and attendance data. Chat access is granted separately.

## Maintenance

- Use `docker compose exec app python manage.py changepassword USERNAME` for local account recovery.
- Run `docker compose exec app python manage.py clearsessions` and `docker compose exec app python manage.py cleartokens` periodically.
- To update, back up first, check out a release and run `docker compose up -d --build --wait`. The app runs schema migrations on startup.
- To use a release image on Linux amd64, verify the release checksums with `sha256sum -c SHA256SUMS`, load the archive with `docker load -i around-our-table-linux-amd64.tar.gz`, set `AOT_IMAGE` to the loaded tag and run `docker compose up -d --wait --no-build`.
- Health checks cover the database. Agent connectivity is visible separately through pending and failed work in More.

### Back up and restore

Run from the Compose directory. The private archive includes user password hashes, profile data, messages, recipes and photos. Protect and encrypt it.

```sh
umask 077
mkdir -p "$HOME/table-backups"
archive="$HOME/table-backups/household-$(date -u +%Y%m%dT%H%M%SZ).zip"
docker compose exec -T app python manage.py household_backup export > "$archive"
unzip -t "$archive"
```

Restore a trusted archive on a **fresh** installation with new secrets and empty volumes. Before the first browser setup, run the following command using the archive path on that host.

```sh
docker compose exec -T app python manage.py household_backup restore < "$archive"
```

Restore refuses populated installations. Existing sessions, shared tablet access, agent credentials, outstanding work and basket authorizations are excluded. Sign in, verify profiles, photos and published plans, then reconnect agents. Preserve the old volumes until you have verified the new installation.

## Development

See [Contributing](CONTRIBUTING.md) for reproduction and tests. The code is [MIT licensed](LICENSE). The sample food illustrations were generated for this project. Bundled fonts and icons retain their own licenses in [docs](docs/).

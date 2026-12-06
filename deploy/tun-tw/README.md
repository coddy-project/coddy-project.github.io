# Static hosting on tun-tw

The Compose project in this directory runs the public edge for `coddy.dev` on
`89.169.44.147`. All three long-running services are Docker containers.

- `traefik` listens on host ports 80 and 443, redirects HTTP to HTTPS and obtains
  certificates from Let's Encrypt with the HTTP-01 challenge;
- `static` is an unprivileged-network nginx container serving `coddy.dev`, its
  `www` redirect and the existing `demo1.drteam.rocks` stub;
- `runner` is a repository-level GitHub Actions runner. It has no Docker socket,
  no Linux capabilities and write access only to its own state volume and the
  static release directory.

Traefik also routes the existing demo WebSocket path to xray on
`127.0.0.1:8081`. The old `docker-demo` nginx must stay stopped so it cannot
reclaim ports 80 and 443 after a reboot.

## Host layout

The project is deployed at `/home/pasha/containers/docker-web`. Static releases
live in `site/releases`, and `site/current` is a relative symbolic link to the
active release. The link is switched only after the complete release is in
place. The last five releases are retained.

Certificates are stored in `letsencrypt/acme.json` on the host. The runner's
credentials are stored in the `coddy-web_runner-state` Docker volume. Neither
is committed.

## Operations

```bash
cd /home/pasha/containers/docker-web
docker compose ps
docker compose logs --tail=100 traefik
docker compose logs --tail=100 runner
```

Start the web services:

```bash
docker compose up -d traefik static
```

The runner uses the `runner` profile:

```bash
docker compose --profile runner up -d runner
```

Registration requires a one-time token in `runner/token`. After the first
successful registration, empty that file. The persistent runner state makes it
unnecessary for later starts.

## Rollback

List releases and point `current` at the required one, replacing the example
name below:

```bash
cd /home/pasha/containers/docker-web
ls -1 site/releases
ln -sfn releases/RELEASE_NAME site/.current-rollback
mv -Tf site/.current-rollback site/current
```

The nginx mount is read-only and picks up the new link without a restart.

## DNS

`coddy.dev` and `www.coddy.dev` use DNS-only records in Cloudflare. Proxying is
disabled deliberately, so visitors connect directly to `tun-tw` instead of
Cloudflare shared addresses. The A record is `89.169.44.147`; the published
AAAA address is `2a03:6f00:a::1:7003`. Its `/128` address and default route are
persisted in `/etc/netplan/52-ipv6.yaml`, mirrored here under `netplan/`.

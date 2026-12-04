# Deploying Adrian (pilot)

Big picture: one Azure virtual machine in India runs everything with Docker Compose:
Postgres, the API, one scan worker, the web app, and Caddy for HTTPS (ADR-0026). This
guide takes about 30 minutes the first time. Commands in `code` run on the server unless
marked "on your laptop".

## 1. Create the server (Azure portal, ~10 min)

1. **Virtual machines → Create → Azure virtual machine.**
2. Basics:
   - Subscription: Azure for Students. Resource group: new, `adrian`.
   - Name: `adrian-pilot`. Region: **(Asia Pacific) India South Central**.
   - Image: **Ubuntu Server 24.04 LTS (x64)**.
   - Size: **Standard_B2s** (2 vCPU, 4 GB). If it isn't offered, pick any 2 vCPU / 4 GB
     size the page allows (e.g. B2als_v2). One scan needs about 0.5 GB; the rest is
     Postgres, the web app and headroom.
   - Authentication: **SSH public key**, username `adrian`, "Generate new key pair".
   - Inbound ports: allow **SSH (22)**.
3. Disks: Standard SSD, 32 GB is enough.
4. Networking: keep the defaults (new public IP).
5. **Review + create → Create**, and download the private key (`adrian-pilot_key.pem`).
   Keep it on your laptop only; never paste it into chat or git.
6. When it's ready, open the VM:
   - **Networking → Add inbound port rule**: ports `80,443`, protocol TCP, name `web`.
   - **Overview → DNS name → Configure**: DNS name label `adrian-pilot` (or any free
     name). Your free address becomes something like
     `adrian-pilot.indiasouthcentral.cloudapp.azure.com`. That is `ADRIAN_DOMAIN`.
7. Cost guard: **Cost Management → Budgets → Add**, $20 per month with an email alert at
   80%, so the $100 credit can't drain unnoticed.

## 2. Prepare the server (~10 min)

On your laptop:

```bash
chmod 600 ~/Downloads/adrian-pilot_key.pem
ssh -i ~/Downloads/adrian-pilot_key.pem adrian@<ADRIAN_DOMAIN>
```

On the server:

```bash
git clone https://github.com/AvraCodes/Project_Adrian.git adrian
cd adrian
sudo ./deploy/setup-server.sh
exit   # log out and back in so docker works without sudo
```

## 3. Configure (~5 min)

```bash
cd adrian
cp deploy/production.env.example deploy/production.env
openssl rand -hex 24            # copy the output into POSTGRES_PASSWORD
nano deploy/production.env      # fill ADRIAN_DOMAIN, POSTGRES_PASSWORD, SCAN_USER_AGENT
```

`ANTHROPIC_API_KEY` can stay empty: Adrian then uses its keyword rules and skips the AI
notice draft. `deploy/production.env` is git-ignored; never commit it.

## 4. Start

```bash
docker compose --env-file deploy/production.env -f deploy/docker-compose.prod.yml up -d --build
```

The first build takes 5–10 minutes (Chromium is large). Then open
`https://<ADRIAN_DOMAIN>`: Caddy fetches the HTTPS certificate on the first visit.

Check it:

```bash
curl https://<ADRIAN_DOMAIN>/api/health                 # {"status":"ok","db":"ok"}
docker compose -f deploy/docker-compose.prod.yml ps     # every service Up; migrate Exited (0)
docker compose -f deploy/docker-compose.prod.yml logs -f worker   # JSON lines per scan
```

## Everyday operations

- **Update** to the latest `main`:
  `git pull && docker compose --env-file deploy/production.env -f deploy/docker-compose.prod.yml up -d --build`
  (migrations run by themselves before the API and worker start).
- **Back up the database** (run daily; copy the file off the server now and then):
  `docker compose -f deploy/docker-compose.prod.yml exec -T db pg_dump -U adrian adrian | gzip > ~/adrian-$(date +%F).sql.gz`
- **Restart one part:** `docker compose -f deploy/docker-compose.prod.yml restart worker`.
- **Stop everything:** `docker compose -f deploy/docker-compose.prod.yml down` (data stays
  in Docker volumes; `down -v` would delete it).

## Safety notes

- Only Caddy is reachable from the internet. Postgres, the API and the worker are not.
- The API refuses to start with laptop settings (development password, private targets,
  plain HTTP) because `ENVIRONMENT=production` is set by the Compose file.
- Run **one** worker. The daily AI budget check is not safe with two at once (ADR-0022).
- This is a pilot setup: anyone with the address can scan, and reports are readable by
  anyone with their link. Logins come before a public launch (ADR-0008).

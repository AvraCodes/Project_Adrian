# Deploying Adrian (pilot)

Big picture: one Azure virtual machine in India runs everything with Docker Compose:
Postgres, the API, one scan worker, the web app, and Caddy for HTTPS (ADR-0026). This
guide takes about 30 minutes the first time. Commands in `code` run on the server unless
marked "on your laptop".

## 1. Create the server (Azure portal, ~10 min)

1. Search the portal for **Free services**, find the Linux virtual machine row and click
   **Create**. Starting there keeps you on the free-tier sizes (750 free hours a month,
   enough for one VM all month). Check on that page how long the free hours last for you.
2. Basics:
   - Subscription: Azure for Students. Resource group: new, `adrian`.
   - Name: `adrian-pilot`. Region: **(Asia Pacific) India South Central**.
   - Image: **Ubuntu Server 24.04 LTS (x64)**.
   - Size: **Standard_B2ats_v2** (2 vCPU, 1 GB, free tier). Fallbacks: B2pts_v2 with the
     Arm64 Ubuntu image, then B1s. 1 GB is tight, so `setup-server.sh` adds 4 GB of swap
     and the example settings scan 20 pages instead of 30.
   - Authentication: **SSH public key**, username `adrian`, "Generate new key pair".
   - Inbound ports: allow **SSH (22)**.
3. Disks: OS disk **Premium SSD, 64 GiB** (the P6 size the free tier covers; check the
   Free services page). Don't add data disks.
4. Networking: keep the defaults (new public IP).
5. **Review + create → Create**, and download the private key (`adrian-pilot_key.pem`).
   Keep it on your laptop only; never paste it into chat or git.
6. When it's ready, open the VM:
   - **Networking → Add inbound port rule**: ports `80,443`, protocol TCP, name `web`.
   - **Overview → DNS name → Configure**: DNS name label `adrian-pilot` (or any free
     name). Your free address becomes something like
     `adrian-pilot.indiasouthcentral.cloudapp.azure.com`. That is `ADRIAN_DOMAIN`.
7. Cost guard: **Cost Management → Budgets → Add**, $5 per month with an email alert at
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

The first build takes 15–25 minutes on the 1 GB VM (Chromium is large and the build
leans on swap). Leave it running; it only happens again when you update. Then open
`https://<ADRIAN_DOMAIN>`: Caddy fetches the HTTPS certificate on the first visit.

Check it:

```bash
curl https://<ADRIAN_DOMAIN>/api/health                 # {"status":"ok","db":"ok"}
docker compose --env-file deploy/production.env -f deploy/docker-compose.prod.yml ps -a   # every service Up; migrate Exited (0)
docker compose --env-file deploy/production.env -f deploy/docker-compose.prod.yml logs -f worker   # JSON lines per scan
```

The first `curl` may fail with a TLS "internal error" for up to a minute while Caddy gets
the certificate; try again. Shortcut so you don't type the long prefix every time:

```bash
echo "alias dc='docker compose --env-file ~/adrian/deploy/production.env -f ~/adrian/deploy/docker-compose.prod.yml'" >> ~/.bashrc
source ~/.bashrc   # then: dc ps -a, dc logs -f worker, dc restart worker
```

## Everyday operations

- **Update** to the latest `main`:
  `git pull && docker compose --env-file deploy/production.env -f deploy/docker-compose.prod.yml up -d --build`
  (migrations run by themselves before the API and worker start).
- **Back up the database** (run daily; copy the file off the server now and then):
  `docker compose --env-file deploy/production.env -f deploy/docker-compose.prod.yml exec -T db pg_dump -U adrian adrian | gzip > ~/adrian-$(date +%F).sql.gz`
- **Restart one part:** `dc restart worker`.
- **Is the worker alive?** `dc ps worker` shows `healthy` while its loop keeps running. It
  is capped at 700 MB of memory (ADR-0028), and if its loop stops for 15 minutes it restarts
  itself; `dc logs --tail 50 worker` shows why.
- **Stop everything:** `dc down` (data stays
  in Docker volumes; `down -v` would delete it).

## Memory proof (1 GB, run on a laptop with Docker)

Before trusting the 1 GB VM with heavy sites, run one scan with the worker held to the VM's
budget (1 GB RAM, swap up to 5 GB) against a local, deliberately heavy fixture shop
(`fixtures/sites/heavy/`: 20 000 px pages, 40 large photos and a video each, a frozen page).
It never scans a real site.

```
deploy/memtest/run.sh
docker compose -f deploy/memtest/docker-compose.yml down -v   # afterwards
```

It prints the scan result, seconds and peak memory per stage, the container's exact peak
from cgroup v2, any OOM kills, and how many video requests reached the fixture (must be 0).
Pass: peak ≤ 900 MB, no OOM kill, finished within `SCAN_HARD_TIMEOUT_SECONDS` (360).

Last run (2026-12-05, Docker Desktop on a Mac, frozen page included): done in ~71 s, 20 of 21
pages (the frozen one skipped as too slow, the 19 after it captured on fresh browsers), worker
peak 476 MB, no swap, no OOM, 0 video requests; screenshots median 350 KB, max 726 KB.

## Safety notes

- Only Caddy is reachable from the internet. Postgres, the API and the worker are not.
- The API refuses to start with laptop settings (development password, private targets,
  plain HTTP) because `ENVIRONMENT=production` is set by the Compose file.
- Run **one** worker. The daily AI budget check is not safe with two at once (ADR-0022).
- This is a pilot setup: anyone with the address can scan, and reports are readable by
  anyone with their link. Logins come before a public launch (ADR-0008).

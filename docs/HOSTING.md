# Hosting HireLocal for clients

**Recommendation.** Rent one small Linux server in Mumbai and run several clients on it. Each client gets a separate app, database, secrets and backups. Start with the $12 a month plan on Amazon Lightsail, about ₹1,109 before GST. With five clients that is about ₹222 each. One command, `hirelocal`, does all the work.

After the server is ready, a new client takes one line and about 20 seconds. [Client onboarding](CLIENT_ONBOARDING.md) covers everything around that line.

## What it costs

| Lightsail server in Mumbai | Monthly price | Suggested number of clients | Per client when full |
|---|---:|---|---:|
| 1 GB memory | $7 · ₹647 | 1, when a client wants its own server | ₹647 |
| **2 GB, the place to start** | **$12 · ₹1,109** | **Up to 5** | **₹222** |
| 4 GB | $24 · ₹2,218 | Up to 10 | ₹222 |
| 8 GB | $44 · ₹4,066 | Up to 20 | ₹203 |

- Prices are from [Lightsail](https://aws.amazon.com/lightsail/pricing/) on 23 December 2026, converted at ₹92.4 to the dollar, before GST.
- The first two rows were tested on a simulated server of that size. Seven companies at their busiest used 1.1 GB of the 2 GB. The last two rows are estimates from that test.
- You also pay for a domain name. The second copy of the backups fits in [Cloudflare R2](https://developers.cloudflare.com/r2/pricing/)'s free 10 GB, or in a Lightsail bucket in Mumbai from $1 a month.
- Your own time for support and updates is the larger cost. Include it in what you charge.

### Other places to run it

The kit runs on any Ubuntu 24.04 server, and [recovery](#if-the-server-is-lost) also moves clients from one provider to another.

| Provider | Price | Choose it when | Check first |
|---|---|---|---|
| [DigitalOcean](https://www.digitalocean.com/pricing/droplets), Bangalore | $12 for 2 GB and 1 processor | You already use it | Its own backups cost 20–30% extra. The kit does not need them. |
| [Hostinger](https://www.hostinger.com/in/vps-hosting), India | ₹799 a month for 8 GB, paid as ₹19,176 for two years | You want the most memory for the money | It renews at ₹1,199. Confirm an Indian location at checkout. |
| [Render](https://render.com/pricing) | From $13 a month for every client | You never want to look after a server | No Indian location. The price does not fall as you add clients. |
| [Two servers and a managed database](PRODUCTION_PLAN.md) | About $105 a month for one client | A client cannot accept an outage of a few hours | Needs more engineering work. The plan lists it. |

Vercel is a poor match here. It suits JavaScript sites, and this app is one Python program that keeps running beside its database.

## How it fits together

```mermaid
flowchart LR
  people["Recruiters and applicants"] -- "HTTPS" --> proxy
  subgraph server["One Ubuntu 24.04 server"]
    proxy["Caddy<br/>certificates and addresses"]
    proxy -- "sunrise.example.com" --> app1["Sunrise app"]
    proxy -- "acme.example.com" --> app2["Acme app"]
    app1 --> db1[("Sunrise database")]
    app2 --> db2[("Acme database")]
  end
  db1 -- "encrypted every night" --> copy[("Second copy elsewhere")]
  db2 -- "encrypted every night" --> copy
```

- Only the proxy faces the internet. The apps and databases cannot reach the internet, or another client's database.
- Each app runs without administrator rights on a read-only disk, with a memory limit.
- HTTPS certificates are requested and renewed automatically.
- Everything specific to a client is in `/etc/hirelocal/clients/<name>`, readable only by the administrator.

## Set up the server

Allow about 30 minutes. You do this once.

1. **Create it.** In Lightsail choose Mumbai, Linux, OS only, Ubuntu 24.04 and the $12 plan. Attach a [static IP](https://docs.aws.amazon.com/lightsail/latest/userguide/lightsail-create-static-ip.html), otherwise the address changes when the server stops. Under Networking, add a rule for HTTPS (TCP 443). SSH and HTTP are already open.
2. **Point a domain at it.** Add one DNS record of type A for `*.hire.yourdomain.in` with the static IP. Every client can then have an address such as `sunrise.hire.yourdomain.in` without more DNS work.
3. **Install.** Connect with SSH and run these lines. Restart if the last one asks you to.

   ```bash
   sudo apt-get update && sudo apt-get install -y git
   sudo git clone https://github.com/ManasReddy-11/BluStone-App.git /opt/hirelocal
   sudo /opt/hirelocal/deploy/server-setup.sh
   ```

4. **Save the backup key** it prints in your password manager. Nobody can open the backups without it.
5. **Keep a second copy of the backups somewhere else.** Create a private bucket in Cloudflare R2 and an access key for it. Put this in `/root/.config/rclone/rclone.conf`:

   ```ini
   [r2]
   type = s3
   provider = Cloudflare
   access_key_id = <key id>
   secret_access_key = <secret>
   endpoint = https://<account id>.r2.cloudflarestorage.com
   acl = private
   no_check_bucket = true
   ```

   Then set `OFFSITE=r2:<bucket name>` in `/etc/hirelocal/server.env`. R2 has no India-only storage. The copies are encrypted before they leave the server. If a client's contract requires storage in India, use a Lightsail bucket in Mumbai instead.
6. **Hear about problems.** Create a check with a service that alerts you when a daily visit does not arrive, and set its address as `PING_URL` in the same file. Point an uptime monitor at `https://<client address>/healthz/`.
7. **Try a night now.** Run `sudo hirelocal nightly`. It ends with "All companies are up to date."

## Add a client

```bash
sudo hirelocal demo demo.hire.yourdomain.in
sudo hirelocal add sunrise sunrise.hire.yourdomain.in owner@example.com "Sunrise Homes"
```

The first line starts a demo with invented data that resets every night. The second starts a real, empty workspace and prints a sign-in link for its administrator. The link works once and expires after three days. Send it yourself, the app sends no messages.

A client can use its own address, such as `careers.sunrise.in`. Ask them for a DNS record that points to your server, then run `sudo hirelocal address sunrise careers.sunrise.in`.

## Commands

| Command | What it does |
|---|---|
| `hirelocal list` | Shows every client, its health, version and last backup, and the server's memory and disk |
| `hirelocal add`, `demo`, `address` | Starts a client, starts the demo, changes a client's address |
| `hirelocal password-link <name> <email>` | New sign-in link when a client's administrator is locked out |
| `hirelocal allow-imports <name>` | Unlocks real job board files, after the contract is checked |
| `hirelocal backup <name>` | Takes and checks a copy now |
| `hirelocal restore <name> <file>` | Takes one client back to a copy. The replaced data is kept for seven days |
| `hirelocal recover` | Rebuilds every client on an empty server |
| `hirelocal upgrade [name]` | Moves one or all clients to the code in `/opt/hirelocal` |
| `hirelocal run <name> <command>` | Runs a Django command for one client, such as `run demo demo --reset` |
| `hirelocal logs <name>` | Shows errors. Visits and personal details are not logged |
| `hirelocal remove <name>` | Deletes a client, its data and its backups, after you type its name |

Run them with `sudo`. `hirelocal help` shows the full list.

## Updates

```bash
cd /opt/hirelocal && sudo git pull && sudo hirelocal upgrade
```

Clients are upgraded one at a time, about 25 seconds each. Each is backed up first. A release that fails to load, change the database or answer leaves that client on its old version, and the clients after it are not touched. In the test, visitors waited a moment and saw no errors. When PostgreSQL itself is replaced, pages can fail for about a second.

For developers: the old version keeps running until the new one answers. So a database change must also work with the release before it. Add a column in one release and remove the old one in the next.

Every change on GitHub is tested on both databases before you merge it, and one pull request a week brings library fixes. The server installs Ubuntu's security updates by itself and restarts at 03:00 when a new kernel needs it. Run an upgrade at least once a month, because it also picks up fixes in Python, PostgreSQL and Caddy.

| Part | Supported until | Next step |
|---|---|---|
| [Django 5.2](https://www.djangoproject.com/download/) | April 2028 | 6.2, the next long-term release |
| [Python 3.13](https://devguide.python.org/versions/) | October 2029 | Change one line in the `Dockerfile` |
| [PostgreSQL 17](https://www.postgresql.org/support/versioning/) | November 2029 | Needs a backup and restore into the new version |
| [Ubuntu 24.04](https://ubuntu.com/about/release-cycle) | May 2029 | Recover onto a new server |

## Backups

Every midnight in India each client's data is erased where due, copied, encrypted and read back to prove the copy opens. The settings of all clients are saved too. Copies are kept for seven days, here and at the second location. Old ones are deleted only after a night in which everything succeeded.

- **You can lose up to one day of work** if the server dies. Say so in your agreement, or use the [redundant plan](PRODUCTION_PLAN.md).
- People whom an administrator erased after a copy was made are erased again when it is restored. An import that was rolled back after the copy does come back. Roll it back again.
- Restoring 10,000 applications took 25 seconds.
- Practise on a spare server every month. A backup that nobody has restored is a guess.

### If the server is lost

1. Create a new server with steps 1 and 3 above.
2. Replace `/etc/hirelocal/backup.key` with the key you saved.
3. Repeat the `rclone.conf` part of step 5, then run `sudo rclone copy r2:<bucket name> /var/backups/hirelocal`.
4. Run `sudo hirelocal recover`. If one client fails, solve what it reports and run it again. Finished clients are skipped.
5. Move the static IP to the new server, or change the DNS record.

In the test, a demo and a client with 10,000 applications were back 45 seconds after this command started. A new server first needs about four minutes for downloads. Everyone signs in again with their usual password.

### Move one client to its own server

1. On the old server run `sudo hirelocal backup sunrise`. Copy the file it names, and the backup key, to the new server.
2. On the new server, after setup, replace `/etc/hirelocal/backup.key`, then `add` the client under the same name with any administrator email.
3. Run `sudo hirelocal restore sunrise <file>`. The client's own accounts replace the one you just made.
4. Change the DNS record, check the new address, then `remove` the client from the old server.

## When to grow

Look at `hirelocal list` once a week. Move up when memory stays above 75% or the disk passes 70%. In Lightsail, take a snapshot, create a larger server from it and move the static IP. Or leave the first server alone and put new clients on a second one.

Lightsail's small servers guarantee only [part of each processor](https://docs.aws.amazon.com/lightsail/latest/userguide/baseline-cpu-performance.html), 20% per core on the 2 GB plan, and save up unused time for busy moments. The kit is built for that. Five idle clients used under 1% of one core.

## What was tested

All of this ran on 22 and 23 December 2026 with invented data, on a simulated Ubuntu 24.04 server limited to 2 GB and two processors. The computer behind it is faster than a small cloud server.

| Check | Result |
|---|---|
| Server setup, then a second run | 3 minutes with downloads, then 14 seconds |
| Add a client | 3 min 45 s the first time with downloads, then 18 seconds |
| Seven clients busy at once, 20 people clicking nonstop | 33 pages a second, no errors, half under 0.5 s, 1.1 GB of memory in use |
| One client with 10,000 applications on 1 GB | 26 pages a second with ten people, 0.46 GB in use |
| Reports page with 10,000 applications | 1.2 seconds, the slowest page |
| Download everything about 10,000 applications | 36 MB in 5 seconds |
| Erase 7,677 applications past the limit, then restore an older copy | 3 seconds, then 28 seconds. The erased people stayed erased |
| One client reaching another's app data, database or the internet | Not possible |
| 11 sign-in attempts in a minute, also with a forged address | Blocked, other visitors unaffected |
| 40 pairs of people booking the same time together | One booking each time |
| Broken releases of three kinds | Old version kept running |
| Server restarted with five clients | All answered again after 11 seconds, by themselves |
| Damaged copy, wrong key, missing copy, wrong confirmation | Refused, nothing changed |

**Not tested yet.** A real Lightsail server, a certificate for a public address, storage at R2, a long period of real use and an independent security test. Do the first three with the demo before you add a client.

**Not included yet.** Two-step sign-in, access limited to certain jobs, and virus scanning of uploaded files. [Known limitations](KNOWN_LIMITATIONS.md) and the [launch checklist](LAUNCH_CHECKLIST.md) list what must be settled before real applicants.

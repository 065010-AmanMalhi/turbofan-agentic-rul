# Setup guide: running the project on the shared college PC

This is how the submitted run (`results/real_run_2026-12-10/`) was made. The PC is shared
with another group, so every step stays inside one folder and touches nothing of theirs:

- one project folder: `D:\turbofan\turbofan-agentic-rul` (Ubuntu: `/mnt/d/turbofan/turbofan-agentic-rul`);
- our own Ollama on port **11435** (the lab's Ollama on 11434 is never touched);
- our own n8n container **turbofan-n8n** on port **5680**, from the n8n image already on the PC;
- Python packages in `.venv` inside the folder; nothing installed for the whole PC;
- no `docker pull`, `docker rm`, `docker system prune` or anything aimed at other containers.

Why it is split between Windows and Ubuntu: on this PC, Windows has internet access but
Ubuntu's Docker does not. Python and Ollama therefore run on Windows (from Antigravity's
terminal), and only n8n runs in Docker, from the image that is already there.

---

## 1. Get the code

```
cd /d D:\
mkdir turbofan
cd turbofan
git clone https://065008gif@github.com/065008gif/turbofan-agentic-rul.git
cd turbofan-agentic-rul
git checkout feat/sensor-agentic-pipeline
git config core.autocrlf false
git config user.name "Akshit Kansal"
git config user.email "065008gif@users.noreply.github.com"
```

Open the folder in Antigravity (File → Open Folder). Use only its terminal; do not let its
agent change the code.

## 2. Python (Antigravity terminal, about 10 minutes)

```
copy college_pc.env .env
.\tools\setup_python.cmd
.venv\Scripts\python -m pytest -q
```

Expected: `38 passed, 2 skipped` (the 2 skipped tests need Node.js, which is not needed here).

## 3. Our own Ollama (Antigravity terminal)

Download the portable Ollama straight into the project folder and unpack it:

```
curl.exe -L -o ollama-windows-amd64.zip https://github.com/ollama/ollama/releases/download/v0.40.21/ollama-windows-amd64.zip
mkdir ollama_app
tar -xf ollama-windows-amd64.zip -C ollama_app
del ollama-windows-amd64.zip
```

Start it (a separate window titled **turbofan-ollama** opens; minimise it, do not close it):

```
.\tools\start_ollama.cmd
```

It runs at below-normal priority, keeps one model in memory at a time and unloads it after
one minute idle. If Windows Firewall asks, click **Cancel**: it only needs this PC.

Download the two models (about 6.5 GB, into `ollama_models\`):

```
.\tools\ollama.cmd pull tev1
.\tools\ollama.cmd pull qwen2.5:3b
.\tools\ollama.cmd list
```

## 4. Our own n8n (Ubuntu window)

```
cd /mnt/d/turbofan/turbofan-agentic-rul
docker compose config --services        # must print only: n8n
docker compose up -d n8n
docker ps --filter name=turbofan        # one line: turbofan-n8n, 127.0.0.1:5680
docker cp automation/n8n_action_router.json turbofan-n8n:/tmp/router.json
docker cp automation/n8n_run_trigger.json turbofan-n8n:/tmp/trigger.json
docker exec turbofan-n8n n8n import:workflow --input=/tmp/router.json
docker exec turbofan-n8n n8n import:workflow --input=/tmp/trigger.json
docker exec turbofan-n8n n8n publish:workflow --id=TurbofanActionRt1
docker restart turbofan-n8n
```

`.env` (copied from `college_pc.env`) makes compose use `docker.n8n.io/n8nio/n8n:latest`
(version 2.35.5, already on the PC) with `pull_policy: never`. In n8n 2.x, "Publish" is what
older versions called "Active".

Connection test (Antigravity terminal, one line):

```
.venv\Scripts\python -c "import json; from agents.planner import send_to_n8n; d=json.load(open('results/sample_run/decisions.json')); print(send_to_n8n('http://localhost:5680/webhook/turbofan-action','connection_test', d['decisions']))"
del maintenance\work_orders_connection_test.md
```

Expected: `'status': 200` and `work_orders_filed`.

The Telegram node in the action router is disabled. To use it, open n8n at
`http://localhost:5680`, add a Telegram credential (bot token from @BotFather), set the
chat ID in the node, enable it and publish again.

## 5. Run the pipeline (Antigravity terminal)

```
.venv\Scripts\python run_pipeline.py
```

When crewAI asks `View trace? [y/N]`, answer **n** (or let it time out): the run stays on
this PC. On this PC (no usable graphics card) a full run took about 92 minutes. The result
is a new folder `runs\<date>_<time>\` with `00_run_summary.md` to `04_maintenance_planner.md`,
`decisions.json` and charts; n8n writes `maintenance\work_orders_<run>.md`.

## 6. Save the run and push

```
mkdir results\real_run_<date>
Copy-Item runs\<run folder>\* results\real_run_<date>\ -Recurse
Copy-Item maintenance\work_orders_<run>.md results\real_run_<date>\
git remote -v                           # must show 065008gif/turbofan-agentic-rul
git add results/real_run_<date>
git commit -m "Real run on the college PC"
git -c credential.guiPrompt=false push origin feat/sensor-agentic-pipeline
```

If asked, choose **Device code**, open `github.com/login/device` signed in as **065008gif**
only, and enter the code.

## 7. KNIME (optional)

The submitted engine is scikit-learn and SciPy, as the brief allowed. The same engine can be
built in KNIME from `docs/KNIME_BUILD_GUIDE.md` and checked with
`python tools/compare_knime.py --dataset FD002`; the Prognostics Analyst uses KNIME's exports
only when that check prints PASS.

## 8. Clean exit (leave the PC as it was)

Ubuntu window (our container, network and volume only):

```
cd /mnt/d/turbofan/turbofan-agentic-rul
docker compose down
docker volume rm turbofan_n8n_data
docker ps -a --filter name=turbofan     # must print only the header line
```

Windows:

1. Close the **turbofan-ollama** window (stops our Ollama).
2. In Antigravity's terminal, sign GitHub out:
   `git credential-manager github logout 065008gif`
3. Delete the large files that are not in GitHub (they can be recreated with steps 2 and 3):
   `Remove-Item -Recurse -Force ollama_models, ollama_app, .venv, .ollama_home, LocalLow, runs -ErrorAction SilentlyContinue`
4. Sign out of GitHub, claude.ai and any other account in the browser.

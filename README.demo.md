# Orbit standalone demo

Reconstructed from [DevCom IIT Bombay’s refactor branch at bf5560b](https://github.com/DevCom-IITB/orbit-resume-builder/tree/bf5560b3018bdf011b7c3f496e3da1d2ecdfebd7) under the included [MIT license](LICENSE). The original section-based résumé editor uses anonymous guest drafts, the upstream Gemini and Sarvam adapters, fictional reference examples, and LaTeX PDF preview and download.

## Start on a Mac

Extract the folder into your projects directory. Install Python 3.12, Node 22 or newer, and full MacTeX. From the extracted Orbit folder, run:

```sh
python3.12 -m venv .venv
.venv/bin/pip install -r server/requirements-demo.txt
(cd client && npm ci && VITE_ORBIT_DEMO=true npm run build)
./run-demo.sh
```

Open http://127.0.0.1:8765/home. The starter includes the configured résumé contact details. Manual editing and PDFs work without an AI key. For live generation, copy `server/.env.demo.example` to `server/.env`, select Gemini or Sarvam and set its demo-only key and model. Restart the app after changing providers.

## Deploy when ready

1. Put the reviewed ZIP contents in a new private repository. Connect only that repository to Render and create a Blueprint using `render.yaml`.
2. Select **Free** for both Docker services. Enter `https://orbit-demo-pdf.onrender.com` as the expected renderer origin for `ORBIT_RENDERER_URL`. Update the web service's value if the actual PDF service URL differs. Render generates a shared renderer token and a separate Django secret.
3. On **orbit-demo-web → Environment**, set `RESUME_LLM_PROVIDER` to `gemini` or `sarvam` and add `GEMINI_API_KEY` and `GEMINI_MODEL`, or `SARVAM_API_KEY` and `SARVAM_MODEL`. Enter the key only in the host's environment settings. Use a dedicated key with provider-side limits. The PDF service never receives it.
4. Once both health checks pass, test a fictional draft from a fresh browser. Confirm AI generation, a corrected input, PDF download, and guest isolation.

The web service limits AI requests per guest and globally in one worker. Render's free services can sleep and their files and in-memory quotas can reset. Download important output before leaving. [Render free tier](https://render.com/docs/free)

## Request limits

The demo uses one-hour fixed windows. Each IP is limited to 600 API requests,
10 new guest sessions, 240 writes and 12 AI generation or refit requests.
Each guest is also limited to 180 writes and 8 AI requests. Global limits
are 120 new guests, 1,000 writes, 40 AI requests and 250 PDF-related requests.

The Render Blueprint enables `ORBIT_RENDER_INGRESS`, which reads the
Cloudflare-provided `CF-Connecting-IP` header. Enable it only behind Render's
trusted public ingress. Direct local requests use the socket address. For
other hosting, configure a trusted ingress and adapt the IP resolver before
enabling proxy headers. Verify the header cannot be spoofed at your ingress.

Counters are in process memory and reset on restart or cache eviction.
The supplied deployment runs one worker on one instance. Multiple instances
need a shared atomic rate-limit store. Set provider-side spending limits too.


## Host on Render

1. Connect this repository in Render under **New → Blueprint** and select the
   branch containing `render.yaml`. Review the two Docker web services.
2. Provide `SARVAM_API_KEY` as a secret for **orbit-demo-web**. The Blueprint
   sets the provider and model. Set a provider-side spending limit.
3. Set `ORBIT_RENDERER_URL` on the web service to the PDF service's actual
   HTTPS origin, for example `https://orbit-demo-pdf.onrender.com`.
   If the web service cannot start before that URL is known, deploy the PDF
   service first, then set the URL and redeploy the web service.
4. Open the web service's `/home` URL. Verify generation, PDF preview and
   download from a fresh browser session.

The Blueprint generates the renderer token and Django secret. Never commit
`server/.env` or `server/.env.rtf`. Free Render services can sleep and lose
local SQLite data on restart or redeploy. Use persistent storage and a shared
rate-limit store for a durable multi-instance deployment. The starter résumé
contains the configured personal contact details and is visible to visitors.

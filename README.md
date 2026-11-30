# Storepal

Storepal is a single-shop prototype for capturing sales and deliveries, tracking stock, and using customer requests to decide what to try selling. FastAPI serves the frontend and owns the SQLite ledger. The browser encodes microphone audio before sending it to the server, so the build needs no FFmpeg installation.

## Run with Docker Compose

From the cloned repository, run:

```text
docker compose up --build
```

Open [Storepal on port 3000](http://localhost:3000/) and fill in the shop setup form. The app starts without a `.env` file or API key. Use the command field to test every demo flow with typed input. Where the browser supports speech recognition, it can also use the microphone without a Wispr key. To enable Wispr Flow, copy `.env.example` to `.env` and set your own key. Stop the container with `docker compose down`. The named volume retains the shop ledger.

## Run locally with Python

For a browser-friendly walkthrough, open [LOCAL-SETUP.html](LOCAL-SETUP.html) directly from the cloned folder.

Install Python 3.11 or later. Run the same command on Windows, macOS, or Linux from the project directory:

```text
python run.py
```

Use `python3 run.py` if your system registers Python as `python3`. On the first run, the launcher creates a project-local virtual environment and installs the Python dependencies. That step requires access to PyPI or a configured package mirror. The checkout includes the compiled frontend, so running it requires no Node.js setup. Use `python run.py --port 8001` if the default port is busy.

Open [Storepal on localhost](http://localhost:8000). Select your language and tap the microphone once. Storepal stops after about two seconds of quiet following speech, or three seconds if you stay quiet. You can still tap to stop early. Storepal uses Wispr Flow if `WISPR_API_KEY` is set, local Whisper if installed, and browser recognition otherwise. Both server recognizers use the selected language explicitly. On a phone, use an HTTPS origin for in-app microphone access. The command field also accepts keyboard dictation.

For keyless recognition on another Windows x64 machine, extract the [whisper.cpp Windows release](https://github.com/ggml-org/whisper.cpp/releases/tag/v1.8.3) into `.storepal-voice` in the project directory. Download the [multilingual model](https://huggingface.co/ggerganov/whisper.cpp/blob/main/ggml-small-q5_1.bin) into the same directory. To use a different installation, set `STOREPAL_WHISPER_CLI` and `STOREPAL_WHISPER_MODEL` to the executable and model paths. The API reports the active recognizer at `/api/voice`.

## Try the demo

1. Type or say *Parle-G ke do packet, cash*. Choose ₹5 when asked which variant.
2. Say *Do ki jagah teen* to test correction, then change it back to two and confirm. The dashboard shows ₹10 cash and eight ₹5 packets left.
3. Say *Five-rupee Parle-G ke do box aaye*, answer *Chaubees*, then confirm to bring stock to 56.
4. Ask *Kya naya rakh sakta hoon?* and inspect the sample ragi biscuit trial. Say *Save that for my next order* to draft a purchase.

For a mixed sale, say or type *two milk and one soap, cash*. Review both items before confirming. To add a product by voice, say *Add product jaggery, price 60 rupees, stock 12, also called gud*. Say *confirm* after the readback, then try *two Lay’s and one gud, UPI*. You can also start with *Add product jaggery* and answer the price and stock questions one at a time. The demo ships with 32 products. The inventory form and **Add another item** remain available for on-screen entry.

## Verify

Node.js is only needed to rebuild the frontend after editing TypeScript. Rebuild the checked-in `web/dist` files whenever you change it.

```powershell
.\.venv\Scripts\python.exe -m unittest -v
npm.cmd ci
npm.cmd run build
```

Repeat the sale using browser recognition and with a configured Wispr key. Test English, Hindi, Bengali, Punjabi, Tamil, Telugu, Kannada, and Malayalam. Try a mixed-language command, background chatter, silence, and blocked microphone permission. Check that the app preserves the draft on errors and updates records only after confirmation. Speech recognition and spoken playback depend on the browser, recognizer, and installed voices. The dashboard and some replies are in English.

This prototype starts with a sample catalogue and supplier pricing. It uses a limited command vocabulary and does not contain production authentication. Reset demo clears transactions and retains added products with their opening quantities. Set `STOREPAL_DEMO=0` to disable the reset endpoint.

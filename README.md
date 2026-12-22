# budget

**English** · [Français](README.fr.md) · [Español](README.es.md)

A self-hosted personal budget tracker: it reads bank statements, classifies transactions, compares each month with
spending limits and shows where to save. The interface and messages are in French.

- Python server (FastAPI, SQLite), installed at home.
- Android app (Kotlin, Jetpack Compose): fingerprint lock, encrypted offline reading, statement upload.

**Current limitation:** only **Société Générale** (France, personal accounts) **PDF** statements are read.
This project is not affiliated with any bank.

## Try it with made-up data

Requires Python 3.12 and the `pdftotext` command (`poppler-utils` package).

```bash
python3 -m venv .venv && .venv/bin/pip install -r requirements.txt
.venv/bin/python demo.py
BUDGET_DONNEES=data-demo .venv/bin/python serveur.py
```

## Use your own statements

```bash
mkdir -p data && cp exemples/budgets.txt data/
cp exemples/regles_perso.txt data/
python3 importer_sg.py releve.pdf   # vérifie les soldes avant d'importer
python3 bilan.py
```

To install it on a server with Tailscale, see [deploy/README.md](deploy/README.md) (in French).

## Android app

With the Android SDK (API 36) and Java 17:

```bash
cd android
echo "sdk.dir=/chemin/vers/Android/Sdk" > local.properties
./gradlew assembleDebug
```

On first launch, enter the server's `https://` address and the token (`data/jeton`).

## Privacy and security

- Data stays on your server, in `data/`, which git ignores. The database is not encrypted.
- The API requires a token and listens locally only; remote access goes through a private network (Tailscale).
- The app talks over HTTPS only, locks itself and encrypts its offline copy.
- Never publish your statements or your `data/` folder.

## Tests

```bash
.venv/bin/python -m unittest
```

## License

MIT, see [LICENSE](LICENSE).

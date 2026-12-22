# budget

[English](README.md) · **Français** · [Español](README.es.md)

Suivi de budget personnel auto-hébergé : il lit des relevés bancaires, classe les opérations,
compare chaque mois à des plafonds et montre où économiser.

- Serveur Python (FastAPI, SQLite), à installer chez soi.
- Application Android (Kotlin, Jetpack Compose) : empreinte, lecture hors ligne chiffrée, envoi de relevés.

**Limite actuelle :** seuls les relevés **PDF de la Société Générale** (particuliers) sont lus.
Ce projet n'est affilié à aucune banque.

## Essayer avec des données inventées

Il faut Python 3.12 et la commande `pdftotext` (paquet `poppler-utils`).

```bash
python3 -m venv .venv && .venv/bin/pip install -r requirements.txt
.venv/bin/python demo.py
BUDGET_DONNEES=data-demo .venv/bin/python serveur.py
```

## Utiliser avec ses relevés

```bash
mkdir -p data && cp exemples/budgets.txt data/
cp exemples/regles_perso.txt data/
python3 importer_sg.py releve.pdf   # vérifie les soldes avant d'importer
python3 bilan.py
```

Installation sur un serveur avec Tailscale : voir [deploy/README.md](deploy/README.md).

## Application Android

Avec le SDK Android (API 36) et Java 17 :

```bash
cd android
echo "sdk.dir=/chemin/vers/Android/Sdk" > local.properties
./gradlew assembleDebug
```

Au premier lancement, saisir l'adresse `https://` du serveur et le jeton (`data/jeton`).

## Confidentialité et sécurité

- Les données restent sur votre serveur, dans `data/`, exclu de git. La base n'est pas chiffrée.
- L'API exige un jeton et n'écoute qu'en local ; l'accès distant passe par un réseau privé (Tailscale).
- L'application ne communique qu'en HTTPS, se verrouille et chiffre sa copie hors ligne.
- Ne publiez jamais vos relevés ni votre dossier `data/`.

## Tests

```bash
.venv/bin/python -m unittest
```

## Licence

MIT, voir [LICENSE](LICENSE).

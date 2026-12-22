# budget

[English](README.md) · [Français](README.fr.md) · **Español**

Seguimiento de presupuesto personal autoalojado: lee extractos bancarios, clasifica las operaciones, compara cada mes
con límites de gasto y muestra dónde ahorrar. La interfaz y los mensajes están en francés.

- Servidor Python (FastAPI, SQLite), instalado en casa.
- Aplicación Android (Kotlin, Jetpack Compose): huella, lectura sin conexión cifrada, envío de extractos.

**Limitación actual:** solo se leen los extractos **PDF de Société Générale** (Francia, particulares).
Este proyecto no está vinculado a ningún banco.

## Probar con datos inventados

Necesita Python 3.12 y el comando `pdftotext` (paquete `poppler-utils`).

```bash
python3 -m venv .venv && .venv/bin/pip install -r requirements.txt
.venv/bin/python demo.py
BUDGET_DONNEES=data-demo .venv/bin/python serveur.py
```

## Usar tus propios extractos

```bash
mkdir -p data && cp exemples/budgets.txt data/
cp exemples/regles_perso.txt data/
python3 importer_sg.py releve.pdf   # vérifie les soldes avant d'importer
python3 bilan.py
```

Instalación en un servidor con Tailscale: ver [deploy/README.md](deploy/README.md) (en francés).

## Aplicación Android

Con el SDK de Android (API 36) y Java 17:

```bash
cd android
echo "sdk.dir=/chemin/vers/Android/Sdk" > local.properties
./gradlew assembleDebug
```

En el primer arranque, introduce la dirección `https://` del servidor y el token (`data/jeton`).

## Privacidad y seguridad

- Los datos se quedan en tu servidor, en `data/`, excluido de git. La base de datos no está cifrada.
- La API exige un token y solo escucha en local; el acceso remoto pasa por una red privada (Tailscale).
- La aplicación solo se comunica por HTTPS, se bloquea y cifra su copia sin conexión.
- No publiques nunca tus extractos ni tu carpeta `data/`.

## Pruebas

```bash
.venv/bin/python -m unittest
```

## Licencia

MIT, ver [LICENSE](LICENSE).

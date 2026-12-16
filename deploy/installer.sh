#!/usr/bin/env bash
# Installe le service budget sur un serveur Debian ou Ubuntu.
# À lancer avec votre utilisateur habituel (pas en root) : bash deploy/installer.sh
# Relançable : data/, budgets.txt et un service existant ne sont pas écrasés.
set -euo pipefail

erreur() {
    printf 'Erreur : %s\n' "$1" >&2
    exit 1
}

[ "$(id -u)" -ne 0 ] || erreur "ne lancez pas ce script en root ni avec sudo (il demandera sudo au besoin)."

projet="$(cd -- "$(dirname -- "${BASH_SOURCE[0]}")/.." && pwd)"
[ -f "$projet/serveur.py" ] && [ -f "$projet/requirements.txt" ] \
    || erreur "serveur.py ou requirements.txt introuvable dans $projet."
# Ces caractères ont un sens particulier dans un fichier systemd.
case "$projet" in
    *[%\$\"\\]*) erreur "le chemin du projet ne doit contenir ni %, ni \$, ni guillemet, ni antislash." ;;
esac
utilisateur="$(id -un)"

echo "== Paquets système =="
manquants=()
for paquet in python3-venv poppler-utils; do
    etat="$(dpkg-query -W -f='${Status}' "$paquet" 2>/dev/null || true)"
    [ "$etat" = "install ok installed" ] || manquants+=("$paquet")
done
if [ "${#manquants[@]}" -gt 0 ]; then
    sudo apt-get update
    sudo apt-get install -y "${manquants[@]}"
else
    echo "Déjà installés."
fi

echo "== Environnement Python =="
# Le test porte sur pip : un .venv resté incomplet est ainsi réparé.
if ! "$projet/.venv/bin/python" -m pip --version >/dev/null 2>&1; then
    python3 -m venv "$projet/.venv"
fi
"$projet/.venv/bin/python" -m pip install -r "$projet/requirements.txt"

echo "== Données =="
mkdir -p "$projet/data"
chmod 700 "$projet/data"
budgets="$projet/data/budgets.txt"
if [ ! -e "$budgets" ]; then
    (
        umask 077
        cat >"$budgets" <<'FIN'
# Un plafond mensuel par ligne : categorie = euros
# Exemple (retirer le # pour l'activer) :
# courses = 250
revenu = 1000
FIN
    )
    echo "data/budgets.txt créé."
else
    echo "data/budgets.txt existe déjà : conservé."
fi

echo "== Service systemd utilisateur =="
# Linger : le service démarre avec la machine et survit à la déconnexion.
sudo loginctl enable-linger "$utilisateur"
XDG_RUNTIME_DIR="${XDG_RUNTIME_DIR:-/run/user/$(id -u)}"
export XDG_RUNTIME_DIR
for _ in 1 2 3 4 5 6 7 8 9 10; do
    systemctl --user show-environment >/dev/null 2>&1 && break
    sleep 1
done
systemctl --user show-environment >/dev/null 2>&1 \
    || erreur "systemd utilisateur injoignable. Reconnectez-vous (SSH) puis relancez le script."

dossier_unites="${XDG_CONFIG_HOME:-$HOME/.config}/systemd/user"
unite="$dossier_unites/budget.service"
mkdir -p "$dossier_unites"

contenu_unite() {
    cat <<FIN
[Unit]
Description=API du budget

[Service]
WorkingDirectory=$projet
# Écoute locale uniquement ; l'accès distant passe par « tailscale serve ».
Environment=BUDGET_HOTE=127.0.0.1
ExecStart="$projet/.venv/bin/python" "$projet/serveur.py"
UMask=0077
Restart=on-failure
RestartSec=5

[Install]
WantedBy=default.target
FIN
}

if [ ! -e "$unite" ]; then
    contenu_unite >"$unite"
    echo "Service créé : $unite"
elif ! contenu_unite | cmp -s - "$unite"; then
    contenu_unite >"$unite.nouveau"
    echo "ATTENTION : $unite diffère de la version attendue, il est conservé."
    echo "Comparez avec $unite.nouveau, remplacez-le si besoin, puis relancez le script."
fi

systemctl --user daemon-reload
systemctl --user enable budget.service
systemctl --user restart budget.service
sleep 3
systemctl --user is-active --quiet budget.service \
    || erreur "le service ne tourne pas. Voir : systemctl --user status budget ; journalctl --user -u budget"
echo "Service actif sur http://127.0.0.1:8420"

cat <<FIN

== Étapes restantes ==
1. Exposer en HTTPS sur le tailnet : sudo tailscale serve --bg 8420
   puis noter l'adresse affichée par : tailscale serve status
2. Lire le jeton à saisir dans l'application : cat "$projet/data/jeton"
3. Dans la console d'administration Tailscale : désactiver l'expiration de clé de ce serveur.
4. Avant toute réinstallation de l'OS : sauvegarder data/ (voir deploy/README.md).
FIN

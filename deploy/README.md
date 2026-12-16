# Déploiement sur le serveur

Cible : un serveur Debian ou Ubuntu à la maison, déjà connecté à Tailscale, avec un accès SSH et `rsync` (`sudo apt install rsync`). Dans les commandes, remplacez `utilisateur@serveur` par votre compte et le nom Tailscale du serveur.

## 1. Copier le projet (depuis la machine de développement)

```bash
cd ~/budget
rsync -av --exclude=.venv --exclude=/android --exclude=__pycache__ --exclude=/data \
    ./ utilisateur@serveur:budget/
```

`data/` contient la base (`budget.db`), les règles personnelles (`corrections.txt`, `regles_perso.txt`) et les plafonds (`budgets.txt`). Pour les emporter **à la première installation**, avant de lancer le script :

```bash
rsync -av --chmod=D700,F600 --exclude=jeton data/ utilisateur@serveur:budget/data/
```

Ne relancez pas cette seconde commande ensuite : elle remplacerait les données du serveur, plus récentes, par celles de la machine de développement. La première, elle, sert aussi aux mises à jour du code (relancez alors le script).

## 2. Installer (sur le serveur)

```bash
cd ~/budget
bash deploy/installer.sh
```

Lancez-le avec votre utilisateur, sans `sudo`. Il peut être relancé sans écraser les données.

État et journaux : `systemctl --user status budget` et `journalctl --user -u budget`.

## 3. Exposer en HTTPS

```bash
sudo tailscale serve --bg 8420
tailscale serve status
```

La seconde commande affiche l'adresse `https://…ts.net` à utiliser dans l'application. MagicDNS et les certificats HTTPS doivent être activés dans la console d'administration (page DNS). L'adresse reste limitée à votre réseau Tailscale : n'utilisez pas `tailscale funnel`, qui la publierait sur Internet. Pour arrêter : `sudo tailscale serve --https=443 off`.

## 4. Jeton de l'application

Il est créé au premier démarrage. Sur le serveur :

```bash
cat ~/budget/data/jeton
```

Saisissez-le dans l'application. Ne le partagez pas.

## 5. Expiration de clé

Dans la [console d'administration Tailscale](https://login.tailscale.com/admin/machines), menu « … » du serveur, choisissez **Disable key expiry**. Sinon le serveur finira par sortir du réseau.

## 6. Avant de réinstaller l'OS

Depuis la machine de développement, arrêtez le service (pour copier une base cohérente) puis sauvegardez `data/` :

```bash
ssh utilisateur@serveur 'systemctl --user stop budget'
rsync -av utilisateur@serveur:budget/data/ ~/sauvegarde-budget/
ssh utilisateur@serveur 'systemctl --user start budget'
```

Vérifiez que `~/sauvegarde-budget/` contient bien `budget.db`. Après la réinstallation : copiez le projet (étape 1), puis la sauvegarde, puis lancez le script.

```bash
rsync -av --chmod=D700,F600 ~/sauvegarde-budget/ utilisateur@serveur:budget/data/
```

Le jeton est inclus, l'application garde donc le même.

**Pensez aussi au reste du serveur** : avant d'effacer quoi que ce soit, faites l'inventaire des autres services et bases (`systemctl list-units --type=service`, `systemctl --user list-units --type=service`, `docker ps -a`, tâches `crontab -l`), exportez les bases avec leur outil (`pg_dump`, `mysqldump`, etc.) et sauvegardez leurs configurations (`/etc`, `/srv`, `/var/lib`, dossiers personnels).

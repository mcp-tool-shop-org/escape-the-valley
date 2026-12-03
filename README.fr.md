<p align="center">
  <a href="README.ja.md">日本語</a> | <a href="README.zh.md">中文</a> | <a href="README.es.md">Español</a> | <a href="README.md">English</a> | <a href="README.hi.md">हिन्दी</a> | <a href="README.it.md">Italiano</a> | <a href="README.pt-BR.md">Português (BR)</a>
</p>

<p align="center">
  <img src="https://raw.githubusercontent.com/mcp-tool-shop-org/brand/main/logos/escape-the-valley/readme.png" width="400" alt="Ledger Trail: Escape the Valley">
</p>

<p align="center">
  <a href="https://github.com/mcp-tool-shop-org/escape-the-valley/actions"><img src="https://github.com/mcp-tool-shop-org/escape-the-valley/workflows/CI/badge.svg" alt="CI"></a>
  <a href="https://pypi.org/project/escape-the-valley/"><img src="https://img.shields.io/pypi/v/escape-the-valley" alt="PyPI"></a>
  <img src="https://img.shields.io/badge/license-MIT-blue" alt="MIT License">
  <a href="https://mcp-tool-shop-org.github.io/escape-the-valley/"><img src="https://img.shields.io/badge/Landing_Page-live-blue" alt="Landing Page"></a>
</p>

<p align="center">
  <em>A survival game where the trail is the teacher and the ledger keeps you honest.</em>
</p>

---

## Qu'est-ce que c'est ?

Escape the Valley est un jeu de survie de type Oregon Trail qui s'exécute dans votre terminal. Menez un groupe de colons à travers une nature sauvage générée de manière procédurale. Gérez la nourriture, l'eau, l'état de la charrette et le moral tout en naviguant à travers des événements, des dangers et des choix difficiles.

Un maître de jeu IA optionnel (alimenté par Ollama) raconte votre voyage avec trois voix narratives distinctes. Un registre de bord optionnel XRPL Testnet suit les changements de vos provisions sous forme de reçus en chaîne, prouvant que vous avez survécu, ou que vous avez essayé.

## Nouveautés

**1.3.5** — L’enregistrement effectué au milieu d’un événement trail ou lors d’une configuration de sac à dos XRPL interrompue reprend désormais là où vous vous étiez arrêté, de manière fluide. L’interface utilisateur en mode texte plein écran corrige le rendu des superpositions, les bordures de mise au point pour les terminaux étroits, les cartes de bifurcation de route et la disposition de la barre inférieure, tandis que `trail status` améliore le retour à la ligne pour les largeurs réduites et la lisibilité sur les terminaux à faible luminosité. Les pages du manuel partagent désormais un thème unifié, clair et sombre, et `npx @mcptoolshop/escape-the-valley` lance le fichier binaire v1.3.5.

**1.3.4** — Les suppressions XRPL Testnet ne transforment plus une ancienne sauvegarde honnête en `FAIL` : `trail ledger proof` signale `INCONCLUSIVE` et identifie le compte manquant lorsque le Testnet a été réinitialisé (tandis que les sauvegardes dont les calculs ou les mémos sont différents continuent de signaler `FAIL`), et `trail ledger reconcile` / `trail ledger wallet` expliquent la réinitialisation au lieu de réessayer aveuglément. Les invites de camp CLI classiques acceptent désormais les noms d'actions et les préfixes non ambigus en plus des nombres (#22), `trail status` affiche l'équipement étendu (#23, #106), l'importation de `escape_the_valley.cli` ne reconfigure plus `stdio` au moment de l'importation (#27, #105), et les binaires de la version Linux sont compilés dans `ubuntu:22.04` avec un `GLIBC <= 2.35` minimal vérifié.

**1.3.3** — Le rechargement d'une sauvegarde à une bifurcation vous replace désormais au camp, là où vous vous étiez arrêté, de sorte qu'une partie rechargée se déroule de la même manière qu'une partie que vous n'auriez jamais interrompue (#41). Chaque décès est désormais signalé avec sa cause, y compris les décès survenus au repos, à la chasse, lors de réparations, en rationnant sévèrement ou à la suite d'une blessure survenue lors d'un événement ; ils sont enregistrés dans le registre de bord, les statistiques et la mémoire du maître de jeu (#42).

**1.3.2** — Le refroidissement par `event_id` (`N=4`) empêche le même squelette d'événement de se répéter lors de tours consécutifs ou presque consécutifs (#21 ; 1.3.1 → 1.3.2 déplace les tirages d'événements après qu'une répétition se serait produite, de sorte qu'une partie sauvegardée dans 1.3.1 se déroule différemment après la mise à niveau vers 1.3.2, car les tirages d'événements sont déplacés. Dans une même version, la même séquence et les mêmes choix donnent la même partie). Le panneau des résultats CLI sans maître de jeu affiche le résumé par défaut une seule fois (#20), les indices de choix suppriment la double ponctuation finale et `1 mile remaining.` utilise une grammaire singulière. Les fichiers `.trail/secrets.json` corrompus sont mis en quarantaine avant d'être réécrits (#31.7). Les sorties `THIRD_PARTY_NOTICES*.txt` et `trail licenses` sont normalisées en LF sur toutes les plateformes, et CI vérifie l'intégrité de la licence fournie par rapport à l'archive python-build-standalone téléchargée (#31.1, #31.2, #31.3, #31.5).

**1.3.1** — Les parties CLI (`trail new` / `trail continue`) émettent désormais des cartes de mémoire et une cause de décès canonique, comme le TUI (`trail stats`, les jours de décès dans le registre de bord et les résumés de la mémoire du maître de jeu fonctionnent dans les deux modes). Le TUI Abandon Cargo signale le chargement réellement abandonné. Les invites de route de bifurcation ne consomment plus un tour d'entretien de la charrette ou de refroidissement de la soupape d'échappement. Les parties rejouées avec la même séquence obtiennent des `run_id` distincts pour les mémos XRPL. Les binaires GitHub Release / `npx` incluent désormais `xrpl-py`. La sortie Windows en mode pipe (`cp1252`) ne plante plus sur les caractères de dessin de boîte Rich (#19).

**1.3.0** — Quatre fins que vous pouvez réellement atteindre, y compris celle d'une personne endurcie. La charrette est une menace, et non le jeu entier. Le début de l'hiver ralentit une année marquée. Les gués du désert restent hors du sable. La chasse indique qui a été blessé. `npx @mcptoolshop/escape-the-valley` lance le binaire v1.3.0 (il était bloqué sur l'artefact v1.1.1 GitHub).

**1.2.1** — La roue PyPI télécharge réellement (Version des métadonnées 2.3). Même produit que 1.2.0.

**1.2.0** — Les binaires GitHub Release sont lancés (bibliothèque d'événements + feuille de style incluses ; les assertions de fumée vérifient `--help` et ≥ 200 événements). `trail ledger proof` audite la sauvegarde chargée. Le TUI affiche la séquence/la doctrine/les rebondissements/le moral ; `c` fait défiler le rythme ; le menu du registre `R` prouve cette sauvegarde. L'affichage HUD est lisible en 80×24 et 120×30.

**1.1.1** — `pip install "escape-the-valley[voice]"` s'installe réellement (le paquet supplémentaire avait épinglé un paquet non publié). Le binaire PyInstaller n'inclut plus le paquet vocal supplémentaire.

**1.1.0** — narration en continu, fins graduées, événements pouvant blesser, preuve de réconciliation sur le registre, artefacts de partie.

Les binaires joints aux v1.1.0 et v1.1.1 GitHub Releases ne se lancent pas (une importation relative dans le point d'entrée figé). Utilisez `pip install escape-the-valley` ou le binaire v1.2.0+ GitHub / le lanceur `npx`.

## Démarrage rapide

```bash
pip install escape-the-valley

# Zero-prerequisite npm launcher (GitHub v1.3.5 binary; v1.1.0 and v1.1.1
# artifacts do not start):
#   npx @mcptoolshop/escape-the-valley tui --seed 42

# Launch the full-screen TUI (recommended)
trail tui --seed 42

# Resume a saved game
trail tui --continue

# Spoken voice (opt-in; needs pip install "escape-the-valley[voice]").
# AI narration is already on by default when Ollama is running;
# pass --gm-off to disable the GM. --voice does not turn the GM on.
trail tui --seed 42 --voice

# With voice pacing control
trail tui --seed 42 --voice --voice-pace slow

# Without AI narration (deterministic mode; same seed and choices give the same run in this version)
trail tui --seed 42 --gm-off

# Use a specific Ollama model
trail tui --seed 42 --model mistral
```

## Comment jouer

À chaque tour, vous choisissez une action dans le camp :

| Action | Ce qu'elle fait |
|--------|-------------|
| **Travel** | Avancez vers la sortie de la vallée. Coûte de la nourriture et de l'eau. Risque de panne et d'événements. |
| **Rest** | Soignez le groupe, rétablissez le moral. Coûte des provisions, mais n'offre aucun progrès. |
| **Hunt** | Dépensez des munitions pour tenter d'obtenir de la nourriture. Mieux dans les forêts et les plaines. |
| **Repair** | Dépensez une pièce de rechange pour réparer la charrette. Essentiel pour la survie. |

Les **événements** interrompent le voyage avec des choix (A/B/C). Les choix prudents sont plus sûrs, mais coûtent du temps. Les choix audacieux sont plus rapides, mais risqués. Il n'y a pas de réponse toujours correcte.

**La charrette est essentielle.** Si elle tombe en panne sans pièces de rechange, la partie est terminée. Maintenez-la à plus de la moitié de sa capacité et effectuez des périodes d'entretien (repos puis réparation) pour une résistance temporaire aux pannes.

Le **rythme** contrôle la vitesse par rapport à la sécurité. Le rythme régulier est le mode par défaut. Un rythme rapide permet de parcourir plus de terrain, mais consomme plus de provisions et use plus rapidement les charrettes.

Les **soupapes d'échappement** (rationnement sévère, réparation désespérée, abandon du chargement) existent pour les situations d'urgence. Elles ont des effets secondaires et des temps de refroidissement ; ce sont des solutions de dernier recours, et non des stratégies.

Pour obtenir des conseils plus approfondis, consultez le [Guide de survie](https://mcp-tool-shop-org.github.io/escape-the-valley/handbook/survival-guide/).

## Profils du maître de jeu

Le narrateur IA façonne le ton, et non la mécanique. Les trois profils jouent au même jeu.

- **Chronicler** — Réaliste, pragmatique, épuré. Peu de folklore. Raconte ce qui s’est passé.
- **Fireside** — Narrateur de récits au coin du feu, sérieux. Moments subtils et étranges. Le mode par défaut.
- **Lantern-Bearer** — Étrange et liminal, mais toujours ancré dans les conséquences. Le plus bizarre.

Configuration avec `--gm-profile` : `trail tui --gm-profile lantern`

## Fournitures

Le jeu suit 12 types de ressources répartis en deux catégories :

**Consommables :** nourriture, eau, bois de chauffage, médicaments, sel, munitions, huile de lanterne, tissu

**Équipement :** pièces, corde, outils, bottes

Les 5 fournitures de base (nourriture, eau, médicaments, munitions, pièces) sont les plus importantes. Les fournitures supplémentaires, comme le bois de chauffage, le sel, l’huile de lanterne et le tissu, ajoutent de la profondeur : le bois de chauffage alimente les camps de nuit, le sel empêche la détérioration des aliments, l’huile de lanterne permet de voyager plus en sécurité la nuit, et le tissu répare l’équipement et la couverture du chariot.

## Ledger Backpack (facultatif)

Le Ledger Backpack suit vos 5 fournitures de base (nourriture, eau, médicaments, munitions, pièces) sous forme de jetons sur le XRPL Testnet. Chaque point de contrôle de la ville enregistre un reçu de règlement sur la chaîne. À la fin de votre partie, votre trail inclut les ID de transaction que n’importe qui peut consulter sur le Testnet, jusqu’à ce qu’il soit effacé la prochaine fois : le Testnet est réinitialisé de temps en temps, ce qui supprime tous les comptes. Après une réinitialisation, `trail ledger proof` sur une ancienne sauvegarde indique INCONCLUSIVE et nomme le compte manquant ; la réinitialisation seule ne permet jamais de signaler FAIL ([manuel](https://mcp-tool-shop-org.github.io/escape-the-valley/handbook/xrpl-ledger/#when-the-testnet-is-reset)).

Entièrement facultatif. Le jeu se joue de la même manière, même si cette option est désactivée (mode par défaut). Activez-la à partir du menu L dans l’interface TUI ou via la ligne de commande :

```bash
trail ledger enable
trail ledger status
trail ledger reconcile  # retry failed settlements
trail ledger proof      # PASS / FAIL / INCONCLUSIVE on this save
```

Dans l’interface TUI, **L** ouvre le menu du registre ; avec le sac à dos activé, **R** valide cette sauvegarde (mêmes résultats). Cela ne permet pas de se reposer.

Inclus dans le `npx` / GitHub, version binaire ; pour les installations `pip`, exécutez `pip install "escape-the-valley[xrpl]"` (ou `pip install -e ".[xrpl]"`) pour la dépendance `xrpl-py`.

## Commandes

| Commande | Description |
|---------|-------------|
| `trail tui` | Lance l’interface utilisateur Textual en plein écran |
| `trail new` | Démarre une nouvelle partie (mode CLI classique) |
| `trail play` | Continue une partie sauvegardée (mode CLI classique) |
| `trail status` | Affiche le groupe, le chariot et les fournitures |
| `trail journal` | Affiche les dernières entrées du journal |
| `trail self-check` | Vérifie l’état de l’environnement du jeu |
| `trail version` | Affiche la version |
| `trail licenses` | Affiche la licence et les mentions légales des tiers (ou `trail --licenses`) |
| `trail ledger status` | Affiche l’état du sac à dos |
| `trail ledger enable` | Active le sac à dos XRPL |
| `trail ledger disable` | Désactive le sac à dos XRPL |
| `trail ledger settle` | Règle manuellement un point de contrôle |
| `trail ledger reconcile` | Réessaie les règlements ayant échoué |
| `trail ledger proof` | Valide la sauvegarde chargée (PASS/FAIL/INCONCLUSIVE) |
| `trail ledger wallet` | Affiche les détails du portefeuille |
| `trail stats` | Affiche les statistiques de la partie et les cartes mémoire (prend en charge `--json`, `--gm`) |
| `trail postcard` | Imprime la carte postale de fin de partie (prend en charge `--save`) |
| `trail parcel send <addr> <supply> <amount>` | Envoie des fournitures à un autre voyageur |
| `trail parcel list` | Affiche les colis reçus |
| `trail parcel accept <id>` | Accepte un colis en attente |
| `trail parcel sent` | Affiche les colis que vous avez envoyés |
| `trail wallet share` | Affiche l’adresse de votre portefeuille pour les échanges |

## Alertes

Par défaut, le jeu affiche des alertes détaillées pour aider les nouveaux joueurs à repérer rapidement les dangers. Les joueurs expérimentés peuvent passer en mode minimal, qui n’affiche que les alertes de danger imminent (menaces critiques de dernière minute) :

```bash
trail tui --callouts minimal
trail new --callouts minimal
```

## Dépannage

**Si quelque chose ne va pas, exécutez d’abord `trail self-check`.** Il indique si Ollama est accessible, si votre sauvegarde se charge et quel modèle est installé. Problèmes courants et solutions :

| Symptôme | Cause | Solution |
|---------|-------|-----|
| **Generic / no narration** | Ollama ne fonctionne pas (le GM est facultatif et revient à une configuration par défaut, sans jamais endommager le jeu) | Démarrez Ollama (`ollama serve`), ou jouez de manière déterministe avec `--gm-off`. Exécutez `trail self-check` pour confirmer. |
| **Registre en attente / règlement échoué** | XRPL Testnet est un réseau de test public et est parfois instable | `trail ledger reconcile` réessaie les règlements ayant échoué ; exécutez-le à nouveau lorsque le réseau se rétablira. Les fournitures sont correctes localement, de toute façon. |
| **« Non présent sur le XRPL Testnet »** | Le Testnet a été réinitialisé, ce qui supprime tous les comptes. | Il n’y a rien de mal avec votre sauvegarde, et les fournitures sont correctes localement. La validation lit INCONCLUSIVE, et la réconciliation ne peut pas régler les anciens comptes. |
| **Save won't resume** | Lancé à partir d’un répertoire de travail différent, ou `.trail/run.json` a été tronqué en cours d’écriture | Vérifiez que vous vous trouvez dans le dossier où vous avez démarré la partie (les sauvegardes se trouvent dans `.trail/run.json`). Si la sauvegarde est corrompue, le moteur met en quarantaine `.trail/run.json.corrupt-<timestamp>` avant de la refuser ; restaurez-la à partir de la sauvegarde ou démarrez une nouvelle partie à partir d’une graine. |

Le premier tour narré charge le modèle et peut prendre 10 à 30 secondes ; c’est normal, ce n’est pas un blocage. Détails complets : [Manuel de dépannage](https://mcp-tool-shop-org.github.io/escape-the-valley/handbook/troubleshooting/).

## Configuration requise

- **PyPI (`pip install escape-the-valley`) :** Python 3.11+ (plus des extras `[xrpl]` ou `[voice]` facultatifs)
- **Lanceur autonome / npm (`npx @mcptoolshop/escape-the-valley`) :** Node.js 18+ (télécharge la version binaire GitHub précompilée avec `xrpl-py` inclus ; aucune installation Python n’est nécessaire, tandis que `--voice` nécessite une installation `pip`)
- **Ollama** (facultatif, narration IA locale)

## Sécurité

Pas de télémétrie. Pas de comptes. La narration du GM est activée par défaut (HTTP vers Ollama local) ; passez `--gm-off` pour la désactiver. XRPL est désactivé jusqu’à `trail ledger enable` (uniquement Testnet). La voix est activée par l’utilisateur (`--voice`). Consultez [SECURITY.md](SECURITY.md) pour le modèle de menace complet.

## Licence

MIT : exécutez `trail licenses` (ou `trail --licenses`) pour afficher la licence du jeu et les mentions légales des dépendances tierces (également jointes à chaque GitHub, un fichier par plateforme : `THIRD_PARTY_NOTICES-<os>-<arch>.txt`).

Créé par <a href="https://mcp-tool-shop.github.io/">MCP Tool Shop</a>

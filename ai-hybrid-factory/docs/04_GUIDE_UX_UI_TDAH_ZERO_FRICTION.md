# Chapitre 4 — Guide Technique UX/UI : Conception TDAH-Friendly & Zéro Friction pour Sites et Applications Web

> **Chapitre 4 sur 10** · [← Chapitre 3 (`03_CULTURE_COPIER_ET_FAIRE_MIEUX.md`)](./03_CULTURE_COPIER_ET_FAIRE_MIEUX.md) · [Chapitre 5 (`05_ARCHITECTURE.md`) →](./05_ARCHITECTURE.md) · [Message Initial IA](./00_MESSAGE_INITIAL_IA.md)

**Objet :** Référentiel complet d'ergonomie cognitive, d'architecture d'information et de design d'interaction pour concevoir ou refondre tout type de site web (CMS, SaaS, back-office, plateforme e-commerce, outil de création, portail métier).  
**Finalité :** Réduire au minimum la friction de compréhension (savoir quoi faire) et la friction d'exécution (le faire vite et sans erreur), afin qu'un utilisateur néophyte ou neuroatypique (TDAH) puisse accomplir des tâches complexes avec aisance, sans jamais brider la puissance attendue par les utilisateurs experts.  
**Rôle Anti-Akira dans l'usine autonome :** Au fil des heures de développement itératif (« effet boule biologique Akira ») et d'emprunts à divers dépôts concurrents aux philosophies parfois opposées, ce référentiel sert de **système immunitaire UX/UI et de contrat qualité automatique** ([`visual_qa_probe.py`](../scripts/visual_qa_probe.py), [`browseros_visual_probe.js`](../scripts/browseros_visual_probe.js), [`gpu_planner.py`](../scripts/gpu_planner.py), [`improvement_loop.py`](../scripts/improvement_loop.py)). Aucune fonctionnalité ne peut s'empiler sans s'intégrer harmonieusement dans cette architecture cognitive.

---

## 1. Fondements UX & Ergonomie Cognitive

Concevoir une interface *TDAH-friendly* ne signifie pas infantiliser le produit ni sacrifier ses fonctionnalités avancées. C'est appliquer rigoureusement les sciences cognitives pour **réduire la charge mentale inutile, soutenir les fonctions exécutives (planification, priorisation, passage à l'action) et externaliser la mémoire de travail**.

Par effet de levier (*Curb-Cut Effect* ou effet bateau de trottoir), tout dispositif pensé pour lever les obstacles d'un cerveau sensible à la surcharge attentionnelle rend l'interface nettement plus rapide, claire et rentable pour 100 % des utilisateurs, y compris en situation de fatigue, de stress ou d'usage mobile.

### 1.1 Maîtriser les 3 types de charge cognitive

Toute interface impose un coût mental à l'utilisateur, réparti en trois composantes :

* **Charge intrinsèque (Incompressible) :** La complexité naturelle du domaine métier (ex. : configurer des règles de facturation, bâtir une base de données, paramétrer un workflow).
* **Charge extrinsèque (À éliminer) :** L'effort gaspillé à décoder l'interface elle-même (jargon obscur, boutons mal placés, formulaires interminables, incohérences visuelles, recherche de l'étape suivante).
* **Charge pertinente (À encourager) :** L'effort constructif que l'utilisateur consacre à apprendre le fonctionnement du produit et à construire son modèle mental.

**Règle d'or UX :** Le rôle du design est de ramener la charge extrinsèque proche de zéro afin de libérer toute l'énergie mentale pour la tâche réelle de l'utilisateur.

### 1.2 Les 4 mécanismes de friction à neutraliser

| Mécanisme cognitif | Manifestation sur un site web | Conséquence utilisateur | Réponse UX systématique |
| :--- | :--- | :--- | :--- |
| **Paralysie décisionnelle** (*Loi de Hick*) | Trop d'options, de menus ou de boutons de même poids visuel affichés simultanément. | Hésitation prolongée, fatigue mentale, abandon avant d'agir. | Limiter à **3 à 5 choix** visibles par groupe, hiérarchiser une seule action primaire, proposer des valeurs par défaut intelligentes. |
| **Saturation de la mémoire de travail** (*Loi de Miller*) | Devoir retenir un identifiant, un nom de champ ou une règle vue sur un autre écran pour remplir le formulaire actuel. | Erreurs de saisie, allers-retours incessants entre onglets, décrochage. | **Reconnaissance plutôt que rappel** : tout choix existant doit être sélectionnable (listes, autocomplétion, aperçus contextuels). |
| **Paralysie exécutive** (Démarrage difficile) | Écran vide sans point d'entrée clair ou tâche géante présentée en un seul bloc. | Procrastination immédiate, sentiment d'être dépassé (« par où je commence ? »). | Découper en **micro-étapes chronologiques**, fournir des modèles prêts à l'emploi (*templates*) et guider le tout premier clic. |
| **Cécité attentionnelle & anxiété d'erreur** | Pop-ups intempestifs, animations parasites, messages d'erreur culpabilisants, actions irréversibles. | Perte du fil conducteur, peur de « casser » le système, blocage émotionnel. | Confort sensoriel calme, sauvegarde automatique, droit à l'erreur absolu (`Annuler / Rétablir`), avertissements bienveillants. |

### 1.3 Lois UX fondamentales appliquées au quotidien

1. **Loi de Jakob (Familiarité) :** Les utilisateurs passent l'essentiel de leur temps sur d'autres sites. Réutilisez les conventions établies (emplacement de la recherche, icônes universelles, logique de sauvegarde) plutôt que d'inventer des mécaniques exotiques.
2. **Loi de Tesler (Conservation de la complexité) :** Chaque application possède une complexité incompressible. Celle-ci doit être absorbée par le système (automatisation, inférence de types, valeurs par défaut) plutôt que transférée sur les épaules de l'utilisateur.
3. **Loi de Fitts (Cibles faciles) :** Les actions fréquentes ou primaires doivent disposer d'une zone cliquable généreuse (minimum $44 \times 44\text{ px}$ sur tactile) et être placées à proximité naturelle du point d'attention.
4. **Affordance et Signifiants (Don Norman) :** Ce qui est cliquable doit *visuellement* ressembler à un élément cliquable (relief subtil, curseur, contraste, état au survol). Ne jamais forcer l'utilisateur à deviner où cliquer.
5. **Seuil de Doherty ($< 400\text{ ms}$) :** La productivité et la concentration restent intactes lorsque le système répond en moins de $400\text{ ms}$. Au-delà, l'attention décroche : il faut impérativement afficher un retour visuel immédiat (*Optimistic UI*, barre de progression ou *skeleton screen*).
6. **Effet Zeigarnik (Élan de complétion) :** Le cerveau humain mémorise mieux et souhaite achever les tâches entamées dont la progression est visible. Une barre d'avancement honnête ou une liste de 3 à 5 étapes cochables crée un moteur naturel d'engagement.

---

## 2. Architecture d'Information & Groupement Fractal (« Grouper les groupes »)

L'erreur la plus courante dans les interfaces riches (CMS, tableaux de bord, formulaires de réglage) est le **« mur de champs »** : une longue liste verticale d'éléments placés au même niveau hiérarchique. Pour un utilisateur TDAH, cet affichage indifférencié provoque une saturation visuelle instantanée.

La solution repose sur le **Chunking hiérarchique** (découpage en unités de sens) et la **Loi de proximité (Gestalt)** : chaque élément appartient à un groupe, et les groupes cohérents sont eux-mêmes réunis dans un super-groupe.

### 2.1 Structure visuelle stricte en 3 niveaux

```text
[ NIVEAU 1 : SUPER-GROUPE (Section d'intention majeure) ]
|   Titre orienté objectif + phrase d'intention (1 ligne max)
|
+-- [ NIVEAU 2 : GROUPE (Carte visuelle délimitée) ]
|   |   Titre court du sous-ensemble (ex: "Identité et repères")
|   |
|   +-- [ NIVEAU 3 : Contrôle atomique ] (ex: Nom du projet)
|   +-- [ NIVEAU 3 : Contrôle atomique ] (ex: Catégorie via liste)
|   +-- [ NIVEAU 3 : Contrôle atomique ] (ex: Icône ou visuel)
|
+-- [ NIVEAU 2 : GROUPE (Carte visuelle délimitée) ]
    |   Titre court du sous-ensemble (ex: "Visibilité et partage")
    |
    +-- [ NIVEAU 3 : Contrôle atomique ] (ex: Interrupteur Public / Privé)
    +-- [ NIVEAU 3 : Contrôle atomique ] (ex: Qui peut consulter ?)
```

### 2.2 Règles de mise en page et de scannabilité

* **Proportionalité des espacements :** L'espace vide est un outil de structuration, pas du vide perdu.
  * Entre deux **Super-groupes** : grand espace (ex. : $40\text{ px}$ à $56\text{ px}$).
  * Entre deux **Cartes / Groupes** : espace moyen (ex. : $20\text{ px}$ à $24\text{ px}$).
  * Entre deux **Champs internes** d'une même carte : petit espace (ex. : $12\text{ px}$ à $16\text{ px}$).
  * Entre un **Libellé et son champ** : espace très court ($4\text{ px}$ à $6\text{ px}$) pour souder visuellement le couple.
* **Séparation fond / surface :** Placer les cartes sur un fond légèrement nuancé (ex. : cartes `#FFFFFF` avec bordure discrète `#E2E8F0` et coins arrondis sur un arrière-plan `#F8FAFC`). Le regard découpe ainsi la page en îlots digestes avant même de lire un seul mot.
* **Alignement vertical en colonne unique pour les formulaires :** Éviter les formulaires sur 2 ou 3 colonnes qui obligent l'œil à faire des zigzags (sauf paires naturelles indissociables comme *Code postal + Ville* ou *Date de début + Date de fin*).
* **Largeur de lecture maîtrisée :** Limiter les blocs de texte et formulaires à une largeur lisible ($60$ à $75$ caractères par ligne, environ $640\text{ px}$ à $760\text{ px}$ max) pour réduire la fatigue oculaire.

### 2.3 Divulgation Progressive (*Progressive Disclosure*) en 3 strates

Pour concilier **accessibilité immédiate pour un néophyte** et **flexibilité maximale pour un utilisateur avancé**, chaque écran organise ses réglages selon leur fréquence d'usage :

1. **Strate 1 — Essentiel (Visible par défaut) :** Les 20 % d'actions et réglages qui couvrent 80 % des cas d'usage. Un débutant peut tout réussir sans jamais quitter cette strate.
2. **Strate 2 — Personnalisation (Accessible en 1 clic) :** Options utiles mais secondaires, rangées dans des accordéons dépliables clairement intitulés (ex. : *« Personnaliser l'apparence »*, *« Règles de notification »*) ou des tiroirs latéraux.
3. **Strate 3 — Expert / Avancé (Masqué derrière un interrupteur explicite) :** Paramètres pointus, intégrations, règles complexes, identifiants techniques. Rien n'est supprimé ; tout reste disponible à la demande sans polluer la vue standard.

### 2.4 Matrice UX de choix des contrôles (Privilégier la sélection à la saisie)

Saisir du texte au clavier coûte beaucoup plus d'efforts cognitifs et génère plus d'erreurs que de cliquer sur une option reconnue.

| Nature du choix utilisateur | Composant à privilégier | À éviter |
| :--- | :--- | :--- |
| État binaire (Actif / Inactif) | **Interrupteur (Toggle)** avec description de l'effet immédiat | Liste déroulante « Oui / Non » |
| $2$ à $4$ choix mutuellement exclusifs | **Boutons segmentés** ou **Cartes cliquables** (icône + titre + 1 ligne) | Menu déroulant qui cache les options |
| $5$ à $15$ choix connus | **Liste déroulante avec filtre instantané** | Longue liste de boutons radio non groupés |
| Plus de $15$ choix ou valeurs dynamiques | **Champ à autocomplétion (Combobox)** regroupé par catégories | Champ texte libre sans suggestion |
| Choix multiples ($2$ à $8$ options) | **Puces sélectionnables (Chips)** ou cases à cocher empilées | Sélecteur natif multi-lignes (`Ctrl + Clic`) |
| Valeur numérique bornée | **Curseur (Slider) + champ numérique synchronisé** ou boutons `- / +` | Champ texte non contrôlé |

---

## 3. Structuration Temporelle des Workflows & Navigation Guidée

Sur de nombreux sites et outils web, les menus reflètent l'architecture interne de la base de données (ex. : *Tables*, *Scripts*, *Assets*, *Users*, *Settings*). Un utilisateur qui découvre l'outil ne sait donc pas **par où commencer** ni **dans quel ordre enchaîner ses actions**.

### 3.1 Le principe d'ordonnancement chronologique

L'architecture de navigation doit suivre la **ligne temporelle naturelle du projet ou de la mission utilisateur** : du plus structurel / amont (ce qui doit exister en premier) au plus concret / aval (l'usage quotidien et la diffusion).

```text
[ AMONT : Fondations ] --> [ LOGIQUE : Règles ] --> [ FORME : Expérience ] --> [ QUOTIDIEN : Contenu ] --> [ AVAL : Diffusion ]
```

#### Exemple d'adaptation universelle selon le type de site

| Étape temporelle | CMS / Créateur de site | Outil SaaS / Gestion métier | Plateforme E-commerce (Admin) |
| :--- | :--- | :--- | :--- |
| **1. Structure (Amont)** | Types de contenus & champs | Espaces, équipes & référentiels | Catalogue, catégories & variantes |
| **2. Logique & Règles** | Vues dynamiques, filtres, automatisations | Workflows, statuts, règles d'attribution | Prix, promotions, livraison, taxes |
| **3. Expérience & Design** | Pages, blocs visuels, thème, menus | Modèles d'emails, formulaires clients | Vitrine, fiche produit, tunnel d'achat |
| **4. Données (Opérations)** | Saisie des articles/fiches, médias | Suivi des dossiers, tâches quotidiennes | Commandes, stocks, clients, SAV |
| **5. Diffusion & Pilotage** | Domaine, accès, SEO, mise en ligne | Rapports, facturation, intégrations | Campagnes, analytics, réglages boutique |

### 3.2 Anatomie d'une navigation persistante « Boussole » (Menu du bas ou barre latérale)

Une barre de navigation principale — particulièrement un **menu du bas (Dock temporel)** sur mobile/tablette ou une **barre structurée** sur ordinateur — doit répondre instantanément à trois questions : *Où suis-je ? D'où je viens ? Quelle est l'étape logique suivante ?*

```text
+------------------------------------------------------------------------------------+
|  [ 1. Structure ]  -->  [ 2. Logique ]  -->  [ 3. Design ]   |  [ 4. Contenu ]  [ 5. Publier ]  |
|    (Fondations)           (Règles)          (Apparence)      |  (Quotidien)     (Mise en ligne) |
+------------------------------------------------------------------------------------+
                Zone "Construire / Configurer"                      Zone "Utiliser / Diffuser"
```

**Spécifications UX de la barre de navigation :**

1. **Séparation Conception vs Exploitation :** Distinguer visuellement (par un léger séparateur et un regroupement spatial) les étapes de construction ponctuelle des étapes de gestion quotidienne.
2. **Icône + Libellé texte obligatoire :** Ne jamais afficher d'icônes seules sans étiquette visible. Les icônes sans texte augmentent drastiquement le temps de décodage et l'erreur de clic.
3. **Maximum 5 entrées principales :** Au-delà de 5 éléments dans la barre principale, regrouper les réglages secondaires dans un espace dédié ou un tiroir organisé par catégories.
4. **Guidage doux sans blocage rigide :**
   * Afficher un discret repère d'avancement sur les projets neufs (`À configurer`, `En cours`, `Prêt`).
   * **Ne jamais verrouiller arbitrairement** une étape : si l'utilisateur clique sur l'étape 4 (*Contenu*) avant l'étape 1 (*Structure*), afficher un écran d'accueil contextuel bienveillant qui explique ce qui manque et propose un bouton direct pour le créer ou charger un modèle.
5. **État actif immanquable :** Combiner plusieurs signaux (fond coloré en pilule, icône pleine, texte en gras, contraste renforcé) afin que la position actuelle soit lisible même pour les personnes daltoniennes.
6. **Préservation du contexte lors des sous-tâches :** Pour éditer un détail sans faire perdre le fil de la page courante, privilégier un **tiroir latéral (*Slide-over Drawer*)** ou une édition en ligne (*inline*), plutôt qu'un rechargement complet vers une nouvelle URL profonde. Compléter par un **fil d'Ariane cliquable** dès qu'il existe plus de 2 niveaux de profondeur.

---

## 4. UX Writing, Vulgarisation & Clarté Sémantique

Le langage d'interface (*UX Writing*) fait partie intégrante du design : un bouton mal nommé ou un terme technique obscur crée autant de friction qu'un bug visuel.

### 4.1 Aligner l'interface sur le modèle mental de l'utilisateur

Les développeurs pensent en *architecture technique* (modèle d'implémentation) ; les utilisateurs pensent en *objectifs concrets* (modèle mental). L'interface doit toujours parler la langue des objectifs de l'utilisateur.

| Jargon technique (Modèle système) | Formulation vulgarisée (Modèle utilisateur) | Micro-aide orientée bénéfice (Exemple) |
| :--- | :--- | :--- |
| *Schema / Model / Table* | **Type de fiche** / **Modèle de contenu** | *Définit les informations à collecter (ex. : un produit, un client).* |
| *Field / Attribute / Column* | **Information** / **Champ** | *Un élément précis de la fiche (titre, date, prix, photo).* |
| *Foreign Key / Relation* | **Lien vers une autre fiche** | *Connecte cet élément à un autre (ex. : relier un article à son auteur).* |
| *Query / View / Endpoint* | **Liste intelligente** / **Vue dynamique** | *Sélectionne, filtre et trie automatiquement vos éléments.* |
| *CRUD / Records / Entries* | **Mes contenus** / **Fiches enregistrées** | *Ajoutez, modifiez ou consultez vos données au quotidien.* |
| *Slug / Route / Path* | **Adresse web (URL)** | *Le lien que vos visiteurs utiliseront pour ouvrir cette page.* |
| *RBAC / ACL / Permissions* | **Accès et autorisations** | *Choisissez qui peut voir, modifier ou supprimer cet élément.* |
| *Webhook / Trigger / Cron* | **Automatisation** (*Quand X $\rightarrow$ Faire Y*) | *Déclenche une action automatique lorsqu'un événement survient.* |
| *Cache / Build / Deploy* | **Mettre à jour le site public** | *Applique vos derniers changements pour tous les visiteurs.* |
| *Null / Undefined / Error 500* | **Information manquante / Problème temporaire** | *Expliquer ce qui s'est passé et proposer une action immédiate.* |

### 4.2 Règles opérationnelles de rédaction d'interface

* **Boutons orientés résultat :** Bannir les libellés génériques (`Valider`, `OK`, `Soumettre`, `Continuer`). Préférer la formule **Verbe d'action + Objet** : `Créer le modèle`, `Ajouter ce filtre`, `Enregistrer le brouillon`, `Publier maintenant`.
* **Labels permanents :** Ne jamais utiliser le texte indicatif interne d'un champ (*placeholder*) comme seul libellé. Dès que l'utilisateur clique pour taper, le *placeholder* disparaît et sollicite inutilement sa mémoire de travail. Le label reste toujours visible au-dessus du champ ; le *placeholder* sert uniquement d'exemple concret (ex. : `Ex. : Boutique de Colmar`).
* **Aide contextuelle en 2 temps :** Pour tout réglage non évident, proposer une courte ligne d'aide visible sous le champ (10 mots max) ou un discret bouton `?` affichant : **1 phrase d'explication simple + 1 exemple concret**.
* **Passerelle pour les utilisateurs experts :** Proposer une préférence utilisateur discrète (`Afficher les repères techniques : slugs, IDs, noms API`) afin que les profils techniques accèdent à leurs repères habituels sans alourdir l'interface des débutants.

---

## 5. Conception d'Interactions Complexes sans Code (Workflows Visuels par Briques)

Dès qu'un site web permet à l'utilisateur de créer des filtres avancés, des vues dynamiques, des règles métier, des calculs ou des automatisations, imposer l'écriture de code, de formules textuelles ou de syntaxe stricte exclut immédiatement la majorité des utilisateurs.

La meilleure approche UX consiste à transformer toute logique algorithmique en un **assemblage visuel de briques enclenchables** qui se lit de haut en bas comme une phrase en français courant.

### 5.1 Anatomie d'un pipeline de briques lisible

```text
+-----------------------------------------------------------------------------+
| 1. POINT DE DÉPART (Source)                                                 |
|    Prendre les éléments de  [ v Catalogue produits ]                        |
+--------------------------------------+--------------------------------------+
                                       |
                                       v
+-----------------------------------------------------------------------------+
| 2. CONDITION (Filtre)                                                       |
|    Garder si  [ v Statut ]  [ v est égal à ]  [ En stock ]                  |
|    ET         [ v Prix ]    [ v est inférieur à ]  [ 50 EUR ]               |
|    [ + Ajouter une règle ]   [ Grouper (ET / OU) ]                          |
+--------------------------------------+--------------------------------------+
                                       |
                                       v
+-----------------------------------------------------------------------------+
| 3. ORGANISATION (Tri / Calcul / Limite)                                     |
|    Trier par  [ v Popularité ]  [ v Du plus élevé au plus bas ]             |
|    Limiter à  [ 12 ]  résultats                                             |
+--------------------------------------+--------------------------------------+
                                       |
                                       v
+-----------------------------------------------------------------------------+
| 4. SORTIE (Affichage ou Action)                                             |
|    Afficher en :  (o) Cartes   ( ) Liste   ( ) Tableau                      |
|    Champs visibles : [ x Photo ] [ x Titre ] [ x Prix ] [ + Ajouter ]       |
+-----------------------------------------------------------------------------+
                       [ + Ajouter une brique d'étape ]
```

### 5.2 Les 6 principes techniques d'un constructeur visuel zéro-friction

1. **Interface guidée par les types (*Type-Safe UI*) :**
   * L'interface rend **impossible** la création d'une règle absurde.
   * Le choix du champ adapte automatiquement la liste des opérateurs et le type d'entrée :
     * Champ **Date** $\rightarrow$ opérateurs *est avant le*, *dans les 7 derniers jours*, sélecteur de calendrier.
     * Champ **Nombre** $\rightarrow$ opérateurs *supérieur à*, *compris entre*, saisie numérique.
     * Champ **Lien / Relation** $\rightarrow$ autocomplétion des fiches existantes ou variables contextuelles (`Utilisateur connecté`, `Élément actuel`).
2. **Code couleur sémantique et icônes de rôle :**
   * Attribuer une famille visuelle cohérente à chaque catégorie de brique (ex. : Bleu = Source/Déclencheur, Ambre = Condition/Filtre, Violet = Transformation/Calcul, Vert = Sortie/Action). Le cerveau reconnaît instantanément la structure de l'algorithme sans tout relire.
3. **Pastilles dynamiques (*Pills / Tokens*) plutôt que syntaxe brute :**
   * Ne jamais demander à l'utilisateur de taper `{{user.city}}` ou `$item.price * 1.2`.
   * Proposer un bouton `{+}` ou le raccourci `/` qui ouvre un menu autocomplété des variables disponibles, insérées sous forme de **pastilles colorées cliquables** (ex. : `[ Ville de l'utilisateur ]`).
4. **Aperçu en direct et compteurs intermédiaires (*Live Feedback*) :**
   * Afficher le résultat réel (ou des données d'exemple) en temps réel à côté du constructeur.
   * Placer un **compteur de passage** à droite de chaque brique (ex. : `240 éléments` $\rightarrow$ après filtre : `32 éléments` $\rightarrow$ après limite : `12 éléments`). Si un filtre tombe à `0 élément`, l'utilisateur identifie instantanément la brique responsable et corrige immédiatement.
5. **Flexibilité complète pour les cas complexes :**
   * Permettre l'imbrication visuelle de groupes logiques (`ET` / `OU`) avec un léger retrait et une barre verticale colorée.
   * Proposer des **modèles prêts à l'emploi (*Presets*)** en un clic (*« Les plus récents »*, *« Mes éléments »*, *« Recherche filtrable »*) que l'utilisateur peut ensuite modifier librement.
6. **Manipulation accessible et réversible :**
   * Toute brique peut être réordonnée au glisser-déposer (*Drag & Drop*) **ET** via des boutons `Monter / Descendre` (indispensables sur mobile et au clavier).
   * Chaque brique dispose d'un interrupteur `Activer / Désactiver temporairement` (idéal pour tester sans supprimer) et d'un bouton `Dupliquer`.

---

## 6. États d'Interface, Boucles de Feedback & Sécurité Psychologique

Une expérience utilisateur exceptionnelle se juge rarement sur l'écran « parfait » rempli de données idéales, mais sur la qualité des **états intermédiaires, des erreurs et des transitions**.

### 6.1 Concevoir systématiquement les 5 états de chaque écran

Pour chaque vue ou composant majeur d'un site web, les équipes produit doivent maquetter explicitement ces 5 états :

1. **État vide (*Empty State*) :** Jamais une page blanche muette ou un tableau vide avec écrit « Aucune donnée ». Expliquer en 1 phrase à quoi sert cet espace, montrer une illustration ou un aperçu léger, et proposer **un bouton d'action principal clair** (+ optionnellement un bouton *« Charger un exemple »*).
2. **État de chargement (*Loading State*) :** Utiliser des squelettes de mise en page (*Skeleton screens*) qui reproduisent la forme exacte du contenu attendu afin d'éviter les sauts de mise en page (*Layout Shift*) qui cassent le fil visuel. Pour les opérations longues ($> 2\text{ s}$), indiquer ce qui se passe concrètement (*« Préparation de votre aperçu... »*).
3. **État partiel (En cours de construction) :** Accompagner l'utilisateur qui n'a créé qu'un ou deux éléments en mettant en valeur son avancement et en suggérant discrètement la prochaine étape utile.
4. **État idéal (Plein usage) :** L'écran optimisé pour la lecture rapide, la recherche instantanée et les actions fréquentes, sans surcharge.
5. **État d'erreur (Récupération bienveillante) :**
   * Valider les champs au bon moment (**validation à la sortie du champ** ou *reward early, punish late* : ne pas afficher d'erreur rouge pendant que l'utilisateur est encore en train de taper).
   * Structurer chaque message d'erreur en 3 parties : **Ce qui bloque** (en langage simple) + **Où** (mise en évidence visuelle précise) + **Comment réparer** (idéalement un bouton de correction en 1 clic).
   * **Ne jamais effacer** un formulaire déjà saisi suite à une erreur réseau ou de validation.

### 6.2 Droit à l'erreur absolu & Prévention des effets domino

L'angoisse de « faire une bêtise irréversible » est l'un des plus puissants freins à l'exploration sur un outil web.

* **Sauvegarde automatique par défaut :** Enregistrer les modifications en continu avec un indicateur discret et rassurant (`Enregistré` / `Enregistrement...`). Réserver les boutons `Enregistrer` explicites aux changements ayant un impact public ou critique, en les distinguant clairement du brouillon (`Brouillon enregistré` vs `Publier les changements`).
* **Annulation visible (`Annuler / Rétablir`) :** Ne pas compter uniquement sur les raccourcis `Ctrl+Z` / `Ctrl+Y`. Rendre l'action `Annuler` cliquable dans la barre d'outils et dans les bandeaux de confirmation temporaires (*Toast* : *« Élément supprimé — [Annuler] »* affiché pendant au moins 6 à 8 secondes).
* **Corbeille & Historique de versions :** Toute suppression majeure place d'abord l'élément en corbeille récupérable (ex. : 30 jours) plutôt qu'une destruction définitive immédiate.
* **Analyse d'impact avant modification destructrice :** Avant de supprimer ou renommer un élément utilisé ailleurs (catégorie, champ, vue, règle), afficher un résumé clair : *« Cet élément est actuellement utilisé dans 3 pages. Voulez-vous le remplacer automatiquement ou le détacher ? »*.

### 6.3 Confort sensoriel & Accessibilité cognitive (Normes WCAG / COGA)

* **Palette apaisée et contrastes maîtrisés :** Éviter les fonds blanc pur `#FFFFFF` combinés au noir absolu `#000000` (effet de halo fatigant sur écran). Préférer un fond très légèrement cassé (`#F8FAFC` ou `#F9FAFB`) et un texte gris anthracite profond (`#1E293B`), tout en respectant strictement un ratio de contraste minimum de $4.5:1$ (niveau WCAG AA) pour le texte courant.
* **Typographie optimisée pour la lecture rapide :** Police sans-serif géométrique ou humaniste très lisible (caractères distincts entre `I`, `l` et `1`), taille minimale de $16\text{ px}$ pour le corps de texte, interlignage aéré ($1.5$ à $1.6$), alignement à gauche (jamais de texte justifié qui crée des rivières blanches perturbant la lecture).
* **Zéro distraction parasite :** Pas de carrousels automatiques, pas de textes défilants, pas de pastilles rouges clignotantes non urgentes, pas de pop-ups qui interrompent une action en cours. Respecter systématiquement la préférence système `prefers-reduced-motion`.
* **Hiérarchie des alertes :** Réserver le rouge exclusivement aux erreurs bloquantes ou actions destructrices ; utiliser l'ambre pour les avertissements préventifs, le bleu pour l'information neutre et le vert pour les confirmations réussies.

### 6.4 Vaincre le syndrome de la page blanche (Onboarding fluide)

* **Démarrage guidé optionnel (3 questions max) :** Au premier lancement, proposer de choisir un objectif ou un modèle pré-rempli modifiable, tout en laissant un lien discret *« Partir d'une page blanche »* pour les habitués.
* **Données d'exemple en 1 clic :** Permettre de peupler temporairement une structure ou un tableau de bord avec 3 à 5 fausses données réalistes (supprimables en un clic) pour voir immédiatement à quoi ressemblera le résultat final.
* **Mode Bac à sable / Aperçu visiteur :** Offrir en permanence un bouton clairement identifié (`Aperçu`) permettant de basculer sans risque entre l'espace de gestion et le rendu réel vu par l'utilisateur final, accompagné d'un bandeau visuel indiquant sans ambiguïté le mode actif.

---

## 7. Antipatterns UX Majeurs & Solutions Correctives

Cette table recense les défauts d'expérience les plus destructeurs observés sur les sites web modernes et leur correctif standard (y compris lors de l'ajout continu de fonctionnalités inspirées de concurrents).

| Antipattern UX fréquent | Pourquoi il génère de la friction | Solution UX à implémenter |
| :--- | :--- | :--- |
| **Le mur de paramètres indifférenciés** | Surcharge visuelle immédiate, impossibilité de scanner la page. | Appliquer le **groupement fractal** (Super-groupes $>$ Cartes $>$ 3 à 5 champs max) + tiroirs `Options avancées`. |
| **La navigation organisée comme la base de données** | L'utilisateur ne comprend pas l'ordre dans lequel bâtir ou gérer son projet. | Réorganiser en **ligne temporelle chronologique** (Amont $\rightarrow$ Aval) avec séparation Conception / Exploitation. |
| **Les boutons sans hiérarchie** (4 boutons bleus côte à côte) | Hésitation constante (*Loi de Hick*), clics accidentels. | **1 seul bouton primaire** plein par zone ; actions secondaires en contour/texte ; actions destructrices isolées. |
| **La saisie libre à l'aveugle** (taper un nom de champ, un slug ou du code) | Surcharge mémoire de travail, fautes de frappe, frustration néophyte. | Remplacer par des **listes, boutons segmentés, autocomplétion** et un **constructeur de briques *Type-Safe***. |
| **Les modales empilées** (fenêtre dans une fenêtre) | Perte totale de contexte spatial, sentiment d'enfermement. | Utiliser des **tiroirs latéraux** ou des étapes dédiées ; ne jamais ouvrir plus d'une couche par-dessus la page. |
| **Le plafond de verre de la « sur-simplification »** | En voulant aider les débutants, l'outil bloque les besoins avancés. | Conserver toute la puissance en **Strate 2 et Strate 3** (divulgation progressive, briques combinables, mode expert optionnel). |
| **La rupture de flux lors des validations** | Perte des données saisies ou message générique « Erreur de formulaire » en haut de page. | Validation contextuelle bienveillante sous le champ concerné, conservation des saisies et scroll doux vers l'anomalie. |
| **Les notifications anxiogènes ou bavardes** | Coupent la concentration, créent une fatigue d'alerte (*alert fatigue*). | Regrouper les informations secondaires dans un centre calme ; réserver les toasts aux confirmations d'actions initiées par l'utilisateur. |
| **L'empilement « Boule Akira » de fonctionnalités concurrentes ou opposées** | Chaque concurrent inspirant ajoute son propre menu, son propre jargon ou un mode contradictoire à côté de l'existant. | Appliquer la **convergence architecturale** ([Chapitre 3 §4](./03_CULTURE_COPIER_ET_FAIRE_MIEUX.md)) : unifier via un seul point d'entrée, boutons segmentés ou Strate 2/3 sans jamais dupliquer de parcours. |

---

## 8. Protocole d'Audit, Méthodologie & Grille de Validation UX

Ce protocole s'applique aussi bien à la création d'un nouveau site qu'à la refonte progressive et à chaque cycle autonome de l'usine `ai-hybrid-factory`.

### 8.1 Démarche opérationnelle en 4 phases

#### Phase 1 : Cartographie des frictions & Inventaire sémantique
- [ ] Parcourir l'intégralité des pages et de la documentation avec le regard d'un nouvel arrivant (*Cognitive Walkthrough*).
- [ ] Recenser chaque terme technique, abréviation ou libellé ambigu et établir le glossaire vulgarisé du produit.
- [ ] Lister toutes les zones où l'utilisateur doit saisir du code, de la syntaxe libre ou mémoriser une donnée d'un autre écran.
- [ ] Repérer les écrans dépassant 5 champs non groupés ou présentant plus d'une action primaire concurrente.

#### Phase 2 : Refonte de la chronologie & de la navigation
- [ ] Reclasser toutes les fonctionnalités selon la **ligne temporelle métier** (du plus amont au plus aval).
- [ ] Redessiner la navigation principale (menu du bas ou barre latérale) : $\le 5$ entrées, icône + libellé, séparation Conception / Exploitation, état actif fort.
- [ ] Concevoir les **5 états d'interface** (surtout l'état vide guidé et l'état d'erreur) pour chaque vue clé.

#### Phase 3 : Normalisation visuelle & Interactions zéro-code
- [ ] Restructurer chaque page selon le **groupement fractal en 3 niveaux** et les règles d'espacement proportionnel.
- [ ] Remplacer les champs texte évitables par des sélecteurs adaptés (boutons segmentés, toggles, autocomplétion).
- [ ] Déplacer les paramètres experts dans des sections repliées (`Options avancées`) afin d'alléger la Strate 1.
- [ ] Déployer le constructeur de briques visuelles (*Type-Safe*, pastilles dynamiques, aperçu temps réel, modèles prêts à l'emploi) sur toutes les zones logiques ou de filtrage.
- [ ] Activer la sauvegarde automatique, le `Annuler / Rétablir` visible et la détection d'impact avant suppression.

#### Phase 4 : Tests utilisateurs & Mesure continue
- [ ] Réaliser des tests en conditions réelles avec au moins **5 testeurs** (mélange de néophytes complets, d'utilisateurs TDAH ou peu familiers du numérique, et d'utilisateurs avancés) en observant où ils hésitent sans les aider.
- [ ] Suivre 4 métriques UX clés avant et après refonte :
  * **Time-to-First-Value (TTFV) :** Temps nécessaire à un débutant pour obtenir son premier résultat concret.
  * **Taux de complétion sans assistance :** Part des utilisateurs terminant un parcours complet sans consulter la documentation.
  * **Taux d'erreur & retours arrière (*Rage clicks / Backtracking*) :** Indicateurs directs de friction de compréhension.
  * **Score de charge perçue (SEQ — *Single Ease Question*) :** Question unique en fin de tâche (*« À quel point cette tâche a-t-elle été facile ? »* sur $7$).

### 8.2 Checklist finale d'acceptation (Les 10 tests de validation UX + Contrôles Automatisés)

Avant la mise en production ou validation d'un sprint autonome, vérifier ces 10 critères (appuyés automatiquement par `visual_qa_probe.py`, `browseros_visual_probe.js` et `gpu_planner.py`) :

1. **Test des 5 secondes :** En regardant l'écran 5 secondes, un inconnu comprend-il à quoi il sert et identifie-t-il l'unique bouton principal ? *(Contrôle auto : hiérarchie `<h1>`, unicité CTA primaire, pas de boutons génériques `OK`/`Valider`/`Soumettre`)*.
2. **Test du Groupement Fractal :** Chaque élément est-il dans une carte logique (max 3 à 5 champs non subdivisés) et chaque groupe clairement séparé des autres ? *(Contrôle auto : détection de « mur de champs » `> 8` contrôles sans `<fieldset>`/`<section>`/cartes)*.
3. **Test de la Mémoire Zéro :** L'utilisateur dispose-t-il de listes, boutons et autocomplétions pour toutes les valeurs connues du système, sans rien devoir retenir d'un écran précédent ? *(Contrôle auto : détection des champs reposant uniquement sur `placeholder` sans `<label>` permanent)*.
4. **Test de la Vulgarisation :** Aucun jargon technique bloquant n'apparaît en Strate 1 ; les boutons décrivent le résultat exact de l'action. *(Contrôle QA : libellés Verbe + Objet sans jargon technique nu)*.
5. **Test de la Chronologie :** L'ordre des onglets et des étapes suit-il le sens naturel du projet (du plus structurel au plus quotidien) ? *(Contrôle auto : `nav` $\le 5$ entrées principales, toutes pourvues d'un libellé texte visible + icône)*.
6. **Test Zéro-Code :** Les configurations complexes (filtres, vues, règles) sont-elles entièrement réalisables par assemblage de briques visuelles guidées et impossibles à casser ?
7. **Test du Feedback Immédiat :** Chaque clic produit-il un retour visuel en moins de $400\text{ ms}$ et un aperçu concret du résultat ? *(Contrôle auto BrowserOS : émission `factory:action-status` + absence de `aria-busy` bloqué + cibles tactiles $\ge 44\times 44\text{ px}$)*.
8. **Test de Sécurité & Réversibilité :** L'utilisateur peut-il annuler une erreur facilement, est-il prévenu de l'impact avant une suppression, et ses saisies sont-elles sauvegardées automatiquement ?
9. **Test de l'État Vide :** Un projet qui démarre de zéro propose-t-il un point de départ clair, rassurant et un exemple mobilisable en un clic ? *(Contrôle auto : détection des rendus vides sans guidance)*.
10. **Test de Non-Plafonnement & Cohérence Anti-Akira :** Un utilisateur avancé retrouve-t-il toute la flexibilité nécessaire en Strate 2/3 **sans** casser la lisibilité de la Strate 1, et deux fonctionnalités opposées cohabitent-elles via un sélecteur unifié sans duplication ni rupture visuelle/WCAG (contrastes $\ge 4.5:1$, police $\ge 16\text{ px}$ / sans `justify`, `prefers-reduced-motion`) ?

### Preuve de validation navigateur

La sonde `visual_qa_probe.py` confirme des statuts HTTP, des ressources et des éléments présents dans le HTML initial; elle ne valide ni l'apparence à l'écran ni les interactions. Au cycle 44, `/`, `/login` et `/studio` répondaient toutes en HTTP 200, mais les six constats `<title>`/`<h1>` restaient ouverts malgré l'approbation du sprint. Après le cycle 46, la copie locale corrigée a passé un export statique et la sonde a relevé 0 défaut sur ces trois routes; ce résultat ne vaut ni intégration GPU ni audit BrowserOS. Ne fermer un défaut visuel/interactif qu'après preuve correspondante et capture BrowserOS lorsque le MCP est connecté.

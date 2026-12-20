# Conventions

Règles communes à tout le projet, côté données comme côté code. Elles
renvoient aux règles d'`AGENTS.md` et aux décisions détaillées dans
`decisions/`.

## Unités SI

- Toutes les grandeurs internes et tous les échanges (API, JSON, fichiers)
  sont en unités SI : K, Pa, J/kg, J/(kg K), kg/m3, W, kg/s, m3/s, m2, m/s.
- Les noms de champs portent leur unité en suffixe (`T_evap_K`, `Q_evap_W`,
  `eta_is` sans suffixe car sans dimension).
- Les conversions d'affichage (°C, kPa, kW…) vivent uniquement dans
  `frontend/src/units.ts` (voir `decisions/007-conversions-units-ts.md`).
- `1` désigne un nombre sans dimension ; `-` un champ qui n'est pas une
  grandeur physique (identifiant, texte, drapeau).

## Points d'état

- Numérotés de façon contiguë de 1 à N, dans l'ordre de boucle documenté par
  la docstring du module du cycle (`decisions/004-points-d-etat-contigus.md`).
- Chaque point porte un rôle stable (`evap_outlet`, `comp1_discharge`,
  `nozzle_exit`, …) : les identifiants et les rôles font partie du contrat
  JSON (voir `contract.md`).
- Le rôle est `""` (vide côté physique, `null` côté sérialisation) quand il
  n'est pas défini ; les rôles internes (sortie de tuyère, section de
  mélange) n'apparaissent pas sur les arêtes du graphe.

## Statuts et raisons

- Un calcul abouti renvoie `status = "ok"` ; sinon `not_converged`,
  `infeasible` ou `out_of_domain`, toujours avec une `reason`.
- Un statut non-ok est une réponse normale (HTTP 200 côté API), pas une
  erreur ; aucun nombre n'est affiché à sa place, ni côté backend ni côté
  interface.
- Les erreurs de programme (mauvais type de paramètre) lèvent
  `TypeError`/`ValueError` ; les erreurs de requête HTTP sont enveloppées
  `{error: {code, message, field}}`.

## Avertissements

`Result.warnings` liste les messages non bloquants (par exemple HEM supposé
pour l'éjecteur, surchauffe inhabituelle). Un avertissement ne change jamais
le statut.

## Base du COP

`cop_basis` vaut `electric` (compresseur), `thermal` (éjecteur de vapeur) ou
`hybrid` (éjecteur + compresseur). Des COPs de bases différentes ne sont
jamais classés entre eux : la comparaison passe par les critères communs
(`decisions/005-cop-basis.md`).

## Paramètres illustratifs

- Une valeur non issue de la littérature (rendement de fixture, T0,
  facteur d'énergie primaire, vitesse en périphérie, coefficient de travail)
  est un paramètre requis, jamais un défaut inventé.
- Les valeurs fournies par l'API sont marquées `illustrative: true` avec
  `source: null` ; les fixtures de tests portent
  `# TODO: verify source`.
- Aucune valeur de littérature n'est inventée ni citée sans source vérifiée.

## Langues

- Documentation sous `docs/`, docstrings et commentaires de code : en
  français (règle 16 du projet).
- Identifiants, clés de contrat, statuts, rôles et messages d'erreur de
  l'API : en anglais.
- Tout ce qui sort du dépôt (messages de commit, noms de branches, titres
  et corps de PR/issues, notes de version, textes Jira/Slack) : en anglais,
  quelle que soit la langue de la conversation.
- Les textes OpenAPI (titres et descriptions de champs) sont cités tels
  quels en anglais dans `reference/api.md` : c'est le contrat public.

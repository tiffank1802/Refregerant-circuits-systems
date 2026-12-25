# Validation

État honnête de la validation du projet. **Aucun test ne compare le code à des
données expérimentales ou numériques publiées** : les statuts ci-dessous
distinguent ce qui est vérifié par invariant ou par calcul à la main de ce qui
n'est pas validé. « Vérifié par invariant » signifie que le test contrôle une
cohérence interne (bilan, définition, structure), pas qu'un modèle physique
est exact.

Statuts autorisés : « vérifié par invariant », « vérifié par calcul à la main
(tables de vapeur) », « non validé ».

| Item | Type de contrôle | Référence | Tolérance | Statut | Fichier de test |
|---|---|---|---|---|---|
| Bilan d'énergie du cycle simple (`Q_cond = Q_evap + W`) | invariant | conservation de l'énergie (AGENTS règle 8) | 1e-6 relatif | vérifié par invariant | `tests/test_simple_stage.py::test_energy_balance_closes` |
| Détente isenthalpique (`h4 = h3`) | invariant | détendeur adiabatique | 1e-9 relatif | vérifié par invariant | `tests/test_simple_stage.py::test_expansion_is_isenthalpic` |
| `COP = Q_evap/W` et COP sous le COP de Carnot | invariant | définition du COP | 1e-9 relatif | vérifié par invariant | `tests/test_simple_stage.py::test_cop_definition_and_below_carnot` |
| Débit volumique aspiré `m/ρ1` et rapport de pression | invariant | définition | 1e-9 relatif | vérifié par invariant | `tests/test_simple_stage.py::test_pressure_ratio_and_suction_volume_flow` |
| Points d'état contigus et rôles cohérents sur les arêtes | invariant | contrat (AGENTS règle 11) | exact | vérifié par invariant | `tests/test_contract_graphs.py::test_graph_invariants` |
| Conservation de masse aux nœuds réfrigérants du graphe | invariant | bilan de masse | 1e-9 relatif | vérifié par invariant | `tests/test_contract_graphs.py::test_mass_conservation_at_refrigerant_nodes` |
| Comptage nœuds/arêtes par topologie | invariant | `graphs.py` (docstring de module) | exact | vérifié par invariant | `tests/test_contract_graphs.py::test_node_and_edge_counts` |
| Chaque topologie du registre a un constructeur de graphe | invariant | registre `TOPOLOGIES` | exact | vérifié par invariant | `tests/test_contract_graphs.py::test_every_topology_has_a_graph_builder` |
| Unités des champs du contrat documentées et accordées | invariant | `contract.md` | exact | vérifié par invariant | `tests/test_contract_units.py::test_doc_units_match_schema` |
| Suffixes des noms de champs == unités déclarées | invariant | convention de nommage | exact | vérifié par invariant | `tests/test_contract_units.py::test_units_agree_with_name_suffixes` |
| Champs par étage du contrat (listes, débits, puissances) | invariant | `contract.md` | exact | vérifié par invariant | `tests/test_stage_fields.py::test_stage_fields_contract` |
| Équivalence deux étages / cascade N = 2 | invariant | équivalence des topologies | 1e-9 relatif | vérifié par invariant | `tests/test_stage_fields.py::test_two_stage_flash_matches_n_stage_flash_cascade` |
| Golden du cycle simple (cas de référence 5/45 °C, 1 kW) | invariant (auto-référence) | golden commité | 1e-6 relatif | vérifié par invariant | `tests/test_golden.py::test_golden_simple_stage_reference_case` |
| Titre saturé exactement 1 / 0, titre monophasique `None` | invariant | convention du backend documentée | exact | vérifié par invariant | `tests/test_props.py::test_saturated_vapour_quality_is_exactly_one` |
| Garde du point triple (`out_of_domain`) | invariant | garde explicite des cycles | exact | vérifié par invariant | `tests/test_simple_stage.py::test_below_triple_point_is_out_of_domain` |
| Erreurs de programme (`TypeError`, `ValueError`) | invariant | politique de validation | exact | vérifié par invariant | `tests/test_simple_stage.py::test_programmer_errors_raise` |
| Pressions de saturation au point de référence | calcul à la main (tables de vapeur) | tables de vapeur d'eau | 10 % relatif | vérifié par calcul à la main (tables de vapeur) | `tests/test_props.py::test_sanity_values_at_reference_point` |
| Critères du cycle simple calculés à la main | calcul à la main (tables de vapeur) | formules de `criteria/core.py` | 2e-3 relatif | vérifié par calcul à la main (tables de vapeur) | `tests/test_criteria.py::test_hand_calculated_simple_stage_values` |
| Exergie du jet de vapeur calculée à la main | calcul à la main (tables de vapeur) | formules de `criteria/core.py` | 2e-3 relatif | vérifié par calcul à la main (tables de vapeur) | `tests/test_criteria.py::test_hand_calculated_steam_jet_exergy` |
| Modèle d'éjecteur HEM contre données publiées | aucune comparaison | ROADMAP F2 ; `ejector_model.md` §8 | — | non validé | aucune |
| Efficacités compresseur (fixtures constantes) | aucune validation | fixtures `# TODO: verify source` | — | non validé | `tests/test_simple_stage.py` |
| Modèle de nombre de roues (`psi`, `u_tip` imposés) | arithmétique seulement | `criteres.md` | — | non validé | `tests/test_criteria.py::test_hand_calculated_simple_stage_values` |
| Paramètres exergie / énergie primaire (illustratifs) | aucune validation | `decisions/012-parametres-illustratifs.md` | — | non validé | `tests/test_criteria.py::test_hand_calculated_steam_jet_exergy` |
| Conventions free-cooling et T0 | convention seulement | borne optimiste documentée | — | non validé | `tests/test_sweeps.py::test_free_cooling_logic` |
| Dimensionnement éjecteur (aires des sections) | invariants seulement | `ejector_model.md` (E13)–(E16) | — | non validé | `tests/test_ejector.py::test_section_areas_positive_and_scale_linearly` |
| Comportement hors design et transitoire | aucun modèle | — | — | non validé | aucune |
| Équivalence ancien chemin / modèles par défaut (`compressor_model=0`, `ejector_model=0`) | invariant | préservation M0 sur grille déterministe | 1e-12 relatif | vérifié par invariant | `tests/test_model_equivalence.py::test_cycle_equivalence_seeded_grid` |
| Modèle compresseur sélectionnable `constant_isentropic_efficiency` | aucune comparaison publiée | `docs/modeles/compresseur_eta_is_constant.md` | — | non validé | `tests/test_component_models.py` |
| Modèle éjecteur sélectionnable `hem_constant_pressure` | aucune comparaison publiée | `docs/modeles/ejecteur_hem_pression_constante.md` | — | non validé | `tests/test_component_models.py` |
| Bilan d'énergie et de masse du cycle ouvert `open_base` | invariant | conservation de l'énergie (AGENTS règle 8) | 1e-6 relatif | vérifié par invariant | `tests/test_open_base.py::test_open_base_energy_and_mass_balances_close` |
| Cycle ouvert `open_base` contre cibles SERENADE (fig. 7) | comparaison rapportée (OCR, pompes illustratives) | Rapport ADEME/APRED SERENADE 2019 (fig. 7) | — | non validé | `tests/test_open_base.py::test_open_base_serenade_targets_reported` |
| Bilan d'énergie et de masse du cycle ouvert `open_ejector_evap` | invariant | conservation de l'énergie (AGENTS règle 8) | 1e-6 relatif | vérifié par invariant | `tests/test_open_ejector_evap.py::test_open_ejector_evap_balances_and_lift` |
| Cycle ouvert `open_ejector_evap` (éjecteur côté évaporateur, SERENADE fig. 10) | aucune comparaison expérimentale | Rapport ADEME/APRED SERENADE 2019 (fig. 10, p. 19–20) | — | non validé | `tests/test_open_ejector_evap.py` |
| Bilan d'énergie et de masse du cycle ouvert `open_ejector_evap_two_stage` | invariant | conservation de l'énergie (AGENTS règle 8) | 1e-6 relatif | vérifié par invariant | `tests/test_open_ejector_evap_two_stage.py::test_open_ejector_evap_two_stage_balances_and_gain` |
| Cycle ouvert `open_ejector_evap_two_stage` (éjecteur + bi-étagé intercooler, SERENADE fig. 12) | aucune comparaison expérimentale | Rapport ADEME/APRED SERENADE 2019 (fig. 12, p. 19–20) | — | non validé | `tests/test_open_ejector_evap_two_stage.py` |
| Cycle ouvert `open_ejector_evap_cond` (éjecteurs évap + cond, SERENADE fig. 11) | aucune comparaison expérimentale | Rapport ADEME/APRED SERENADE 2019 (fig. 11, p. 19) | — | non validé | `tests/test_contract_graphs.py` |
| Cycle ouvert `open_ejector_expansion` (éjecteur détendeur, SERENADE fig. 13) | aucune comparaison expérimentale | Rapport ADEME/APRED SERENADE 2019 (fig. 13, p. 19) | — | non validé | `tests/test_contract_graphs.py` |
| Test de seuils C1 (0,65 / 0,30 / 6,07 à rapport 1,3) en V2 (TESPy) | non reproduit en V2 avec liquide moteur saturé à 35 °C ; source non vérifiée, non un critère d'acceptation tant qu'elle n'est pas retrouvée | [c1_precompression_tespy.md](modeles/cycles/c1_precompression_tespy.md) ; `RECOMMANDATION_TESPY.md` (texte d'origine inchangé) | — | non validé | `tests/test_tespy_c1_v2.py` |

## Lecture des cartes de sélection

Les cartes sont calculées avec des paramètres illustratifs et ne sont pas
validées contre des données publiées. Quatre pièges de lecture :

1. **Gagnant par défaut sous contraintes** : quand les contraintes ne laissent
   qu'une variante faisable, elle gagne sans être meilleure qu'une autre.
2. **Bord de l'ensemble des variantes** : la meilleure variante électrique
   peut se trouver au bord (par exemple le plus grand N testé) ; un
   « gagnant » au bord signifie « au moins aussi bon », pas l'optimum global.
3. **Chaleur gratuite** (`pe_heat = 0`) : le COP primaire des variantes à
   chaleur est dominé par la puissance de pompe ; la décision se lit dans le
   tableau du seuil de rentabilité (`balayages.md`), pas dans le classement.
4. **Bornes optimistes** : `free_cooling_possible` et les conventions sur T0
   sont des bornes optimistes, pas des prédictions d'installation.

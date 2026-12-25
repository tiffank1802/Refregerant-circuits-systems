"""Cycles reconstruits en réseaux TESPy (spike P1, non enregistrés dans TOPOLOGIES).

Ce sous-paquet est volontairement isolé : il prouve que le pipeline de
calcul TESPy (Network, connexions, solveur) reproduit les cycles du
solveur maison avant toute intégration au registre, à l'API ou au
frontend (phases initiales de docs/RECOMMANDATION_TESPY.md).

Rôle :
    Point d'entrée du paquet des cycles TESPy en cours de spike.

Entrées (unités) :
    Aucune entrée directe ; voir les fonctions de chaque module.

Sorties (unités) :
    Aucune sortie directe ; voir les fonctions de chaque module.

Équations :
    Sans objet à ce niveau (voir chaque module de cycle).

Hypothèses :
    TESPy est le seul moteur de calcul : les propriétés sont calculées
    par TESPy (qui utilise CoolProp en interne) ; aucun import direct
    de CoolProp n'est fait dans ce paquet.

Limites :
    Spike : le cycle de référence simple, le cycle C1 en pré-compression
    avec retour par détente (V1) et le cycle C1 en pré-compression avec
    retour par repompage vers le condenseur (V2) sont présents. Le cycle
    simple est servi aux appelants par l'enveloppe
    ``cycles/simple_stage_tespy.py`` enregistrée dans TOPOLOGIES, et
    ``ejector_expansion`` par l'enveloppe
    ``cycles/ejector_expansion_tespy.py`` adossée au réseau V1, et
    ``two_stage_intercooler`` par l'enveloppe
    ``cycles/two_stage_intercooler_tespy.py`` adossée au réseau
    ``two_stage_intercooler_ref`` et ``n_stage_intercooler`` par
    l'enveloppe ``cycles/n_stage_intercooler_tespy.py`` adossée au
    réseau ``n_stage_intercooler_ref`` (traitement commun des
    échangeurs fermés : ``intercooler_common``) et
    ``two_stage_flash_tank`` par l'enveloppe
    ``cycles/two_stage_flash_tespy.py`` adossée au réseau
    ``two_stage_flash_ref`` (bouteille ``Merge`` +
    ``EquilibriumSeparator``, gardes du même module commun) et
    ``n_stage_flash_cascade`` par l'enveloppe
    ``cycles/n_stage_flash_tespy.py`` adossée au réseau
    ``n_stage_flash_ref`` (cascade de bouteilles, mêmes gardes) et
    ``steam_jet_single`` par l'enveloppe
    ``cycles/steam_jet_tespy.py`` adossée au réseau
    ``steam_jet_ref`` (éjecteur HEM, infaisabilité prouvée aux bornes
    par évaluations directes du modèle) et ``ejector_boost`` par
    l'enveloppe ``cycles/ejector_boost_tespy.py`` adossée au réseau
    ``ejector_boost_ref`` (compresseur à eta_s, pression intermédiaire
    imposée en sortie d'éjecteur, absence de racine et entrée
    compresseur humide prouvées aux bornes, aucun comptage de racine
    synthétisé) ;
    les fonctions de ce sous-paquet restent des constructions
    internes.

Statuts :
    Sans objet à ce niveau (voir chaque fonction de cycle).

Références :
    docs/RECOMMANDATION_TESPY.md (directive de migration complète).
"""

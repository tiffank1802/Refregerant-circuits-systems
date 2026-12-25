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
    retour par repompage vers le condenseur (V2) sont présents ; aucun
    enregistrement dans TOPOLOGIES tant que la phase du registre n'est
    pas validée.

Statuts :
    Sans objet à ce niveau (voir chaque fonction de cycle).

Références :
    docs/RECOMMANDATION_TESPY.md (directive de migration complète).
"""

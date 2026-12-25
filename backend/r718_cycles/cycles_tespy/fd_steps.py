"""Pas de différence finie commun à tous les réseaux TESPy du dépôt.

Rôle :
    Exposer le helper unique que tout constructeur de réseau TESPy du
    dépôt appelle avant la première résolution : ``set_mass_flow_fd_step``
    force le pas de différences finies ``m.d`` de chaque connexion à
    ``1e-7``. Le pas TESPy par défaut (``1e-4``) est de l'ordre de
    grandeur des débits secondaires eux-mêmes aux faibles charges : la
    Jacobienne et l'échelle du résidu du modèle éjecteur sont alors
    surestimées, le solveur accepte un résidu brut bien trop lâche et
    l'erreur sur w stagne loin de la cible (constaté lors du diagnostic
    d'inversion, mesures TESPy 0.12.4).

Entrées (unités) :
    network (Network TESPy) : réseau déjà assemblé, connexions ajoutées ;
    d (1, défaut 1e-7) : valeur absolue écrite dans ``m.d``, en kg/s.

Sorties (unités) :
    Aucune sortie : les conteneurs ``m`` des connexions sont mutés sur
    place, aucun nombre n'est renvoyé.

Équations :
    Sans objet : réglage numérique pur, aucune équation du réseau ni
    du composant n'est modifiée.

Hypothèses :
    Les réseaux du dépôt sont configurés en unités SI par défaut
    (mass_flow en kg/s), donc ``d`` est un pas absolu en kg/s et la
    règle TESPy ``tol = max(|m| * d, d)`` le réduit au-delà de
    ``|m| = 1`` kg/s.

Limites :
    Le réglage ne porte que sur les débits massiques ; les différences
    finies des pressions et enthalpies gardent le pas TESPy par défaut.
    Un état de départ dont le débit est plus petit que ``d`` peut encore
    lever ``EjectorModelDomainError`` lors de la sonde ``m - d`` : les
    départs concernés sont consignés tels quels dans les tests d'inversion.

Statuts :
    Sans objet : le helper ne résout rien ; il n'échoue que si une
    connexion du réseau n'expose pas l'attribut ``m``.

Références :
    Diagnostic d'inversion du composant éjecteur TESPy (bornes du pas
    FD, échelles de résidu et critères d'acceptation mesurés sur
    TESPy 0.12.4).
"""

from __future__ import annotations

from tespy.networks import Network

# Pas de différence finie des débits massiques imposé par le helper.
MASS_FLOW_FD_STEP = 1e-7


def set_mass_flow_fd_step(network: Network, d: float = MASS_FLOW_FD_STEP) -> None:
    """Écrit le pas de différences finies ``m.d`` sur toutes les connexions.

    Rôle :
        Appliquer le réglage commun du paquet ``cycles_tespy`` à un
        réseau déjà assemblé : chaque connexion voit son conteneur
        ``m`` recevoir le pas ``d`` avant la première résolution, de
        sorte que toutes les constructions de réseau du dépôt partagent
        le même pas de Jacobienne pour les débits.

    Entrées (unités) :
        network (Network TESPy) : réseau dont ``network.conns`` est
        renseigné (connexions déjà ajoutées) ;
        d (1, défaut ``MASS_FLOW_FD_STEP`` = 1e-7) : pas absolu en
        kg/s écrit dans ``m.d``.

    Sorties (unités) :
        Aucune sortie : mutation sur place des conteneurs ``m``.

    Équations :
        Sans objet : aucun résidu n'est évalué ni modifié.

    Hypothèses :
        Toutes les connexions du réseau exposent un conteneur ``m`` de
        type paramètre de connexion TESPy (cas de tout réseau ajouté
        avec ``add_conns``).

    Limites :
        Ne s'applique pas aux pas de pression ni d'enthalpie ; ne
        change pas les valeurs initiales ni les tolérances du solveur.

    Statuts :
        Sans objet : la fonction ne renvoie ni statut ni nombre.

    Références :
        ``r718_cycles.cycles_tespy.fd_steps`` (module) ; diagnostic
        d'inversion mesuré sur TESPy 0.12.4.
    """
    for connection in network.conns["object"]:
        connection.m.d = d

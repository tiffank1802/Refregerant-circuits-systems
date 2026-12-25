"""Spécification commune des sorties d'échangeur fermé des réseaux TESPy.

Rôle :
    Exposer l'unique traitement que tout réseau TESPy du dépôt à
    échangeur intermédiaire fermé applique à la sortie d'un échangeur :
    dans la bande de saturation de la maison (``|T_out - Tsat(P_int)|``
    inférieure ou égale à la tolérance maison ``SATURATION_TOL_K`` du
    cycle deux-étages), la sortie est imposée en vapeur saturée
    (``x=1``, pression venue de l'amont par ``pr=1``) plutôt qu'en
    température ; hors bande, elle est imposée en température.

Entrées (unités) :
    ``t_out_K`` (K) consigne de température de sortie d'échangeur ;
    ``p_int_Pa`` (Pa) pression intermédiaire de l'échangeur ;
    ``tol_K`` (K) demi-largeur de la bande, fournie par l'appelant
    (tolérance maison) ; ``backend`` (backend de propriétés, défaut
    ``DEFAULT_BACKEND``) pour ``Tsat(P_int)`` ; ``outlet`` (connexion
    TESPy de sortie d'échangeur) pour la variante d'imposition.

Sorties (unités) :
    ``intercooler_outlet_saturated`` : booléen, vrai si la consigne
    tombe dans la bande de saturation ; ``set_intercooler_outlet_spec``
    : écrit la spécification sur la connexion (``x=1`` dans la bande,
    sinon ``T``) et renvoie le même booléen.

Équations :
    Bande : ``abs(t_out_K - Tsat(p_int_Pa)) <= tol_K``. Hors bande :
    spécification TESPy en température ``T = t_out_K`` sur la connexion
    de sortie. Dans la bande : spécification TESPy ``x = 1`` seule, la
    pression étant héritée de l'amont (``pr=1`` sur l'échangeur).

Hypothèses :
    L'état construit par la maison dans la bande est la vapeur saturée
    à ``(P_int, x=1)`` (voir ``cycles/two_stage_intercooler.py`` et
    ``cycles/n_stage_intercooler.py``, qui partagent la tolérance) ;
    l'imposition réseau doit décrire le même état. La tolérance est un
    paramètre explicite de l'appelant : ce module ne définit aucune
    tolérance physique propre.

Limites :
    Comportement TESPy mesuré (TESPy 0.12.4, réseau deux-étages,
    5/45 °C, ``P_int`` géométrique) : à ``T_out`` exactement égale à
    ``Tsat(P_int)``, la spécification en température fait échouer la
    résolution (« bad input for other ») ; juste sous ``Tsat`` dans la
    bande, elle converge vers un état d'aspiration de liquide (écart
    de COP mesuré supérieur à 100 %) là où la maison construit une
    vapeur saturée. La branche ``x=1`` résout dans les deux cas et
    reproduit la maison à la précision du solveur (mesuré ~1e-15 sur
    le COP dans toute la bande). Hors bande, la spécification en
    température est inchangée.

Statuts :
    Sans objet : le helper ne résout rien et ne renvoie pas de statut ;
    il peut lever l'erreur du backend si ``p_int_Pa`` est hors domaine
    (les enveloppes appellent sous leur garde de domaine habituelle).

Références :
    ``cycles/two_stage_intercooler.py`` (tolérance et branche maison) ;
    ``cycles/n_stage_intercooler.py`` (même tolérance par étage) ;
    ``cycles_tespy/two_stage_intercooler_ref.py`` (première mesure du
    comportement en température à saturation exacte).

Garde d'aspiration — après chaque résolution TESPy, l'appelant
vérifie que chaque aspiration de compresseur est de la vapeur
(``liquid_compressor_inlet``) : le solveur peut converger vers une
branche d'aspiration de liquide (mesuré : ``x`` ≈ 0 à l'aspiration du
second compresseur et COP presque doublé, 9,08 contre 4,40, pour une
consigne en température 5e-7 K sous ``Tsat(P_int)`` sans bande de
saturation ; les aspirations vapeur convergent à ``x = 1`` exactement,
saturées comme surchauffées). Une aspiration non vapeur rejette la
solution entière, sans nombre.

Garde de phase des bouteilles flash — même principe aux sorties
attendues en phase d'une bouteille de détente
(``unexpected_flash_outlet``) : sortie liquide à ``x`` ≈ 0 (mesuré
0, ±1e-17 près, sur toute la grille de construction du cycle à
bouteille flash, bords de pression intermédiaire compris) et sortie
vapeur à ``x = 1`` (mesuré 1 ± 1e-16). Toute sortie hors de sa phase
attendue rejette la solution entière, sans nombre.
"""

from __future__ import annotations

from tespy.connections import Connection

from r718_cycles.cycles_tespy.simple_stage_ref import TespyStatePoint
from r718_cycles.props import DEFAULT_BACKEND, PropertyBackend

# Marge sous x=1 sous laquelle une aspiration est déclarée liquide :
# les aspirations vapeur convergent à x=1 exactement (mesuré), la
# branche liquide fautive à x≈0 ; la marge est sans effet entre les deux.
VAPOUR_X_TOLERANCE = 1e-6

# Marge au-dessus de x=0 au-delà de laquelle une sortie liquide
# attendue est déclarée hors phase : les sorties liquides convergent
# à x=0 (mesuré, ±1e-17 près) sur les réseaux du dépôt.
LIQUID_X_TOLERANCE = 1e-6


def intercooler_outlet_saturated(
    t_out_K: float,
    p_int_Pa: float,
    tol_K: float,
    *,
    backend: PropertyBackend = DEFAULT_BACKEND,
) -> bool:
    """Dit si une consigne de sortie d'échangeur tombe en saturation.

    Rôle :
        Tester l'appartenance de la consigne ``t_out_K`` à la bande de
        saturation autour de ``Tsat(p_int_Pa)``, de demi-largeur
        ``tol_K`` : c'est la branche limite que la maison construit en
        vapeur saturée ``(P_int, x=1)``.

    Entrées (unités) :
        ``t_out_K`` (K) ; ``p_int_Pa`` (Pa) ; ``tol_K`` (K) ;
        ``backend`` optionnel (défaut ``DEFAULT_BACKEND``).

    Sorties (unités) :
        booléen (sans dimension) : vrai ssi
        ``abs(t_out_K - Tsat(p_int_Pa)) <= tol_K``.

    Équations :
        Évaluation directe de l'inégalité ci-dessus, ``Tsat`` par le
        backend de propriétés.

    Hypothèses :
        Même tolérance que la maison, fournie par l'appelant ; aucun
        état n'est construit ici.

    Limites :
        Voir le module : la bande existe parce que la spécification
        TESPy en température y échoue ou y décrirait un liquide
        aspiré (mesuré).

    Statuts :
        Sans objet : booléen seul ; erreur du backend propagée si
        ``p_int_Pa`` est hors domaine.

    Références :
        ``cycles/two_stage_intercooler.py`` (branche maison) ; mesures
        consignées dans la docstring du module.
    """
    return abs(t_out_K - backend.saturation_temperature(p_int_Pa)) <= tol_K


def set_intercooler_outlet_spec(
    outlet: Connection,
    *,
    t_out_K: float,
    p_int_Pa: float,
    tol_K: float,
    backend: PropertyBackend = DEFAULT_BACKEND,
) -> bool:
    """Impose la spécification d'une sortie d'échangeur sur le réseau.

    Rôle :
        Écrire sur la connexion de sortie d'échangeur la spécification
        du réseau : ``x=1`` (vapeur saturée, pression héritée de
        l'amont par ``pr=1``) si la consigne tombe dans la bande de
        saturation, sinon ``T=t_out_K``.

    Entrées (unités) :
        ``outlet`` (connexion TESPy) ; ``t_out_K`` (K) ; ``p_int_Pa``
        (Pa) ; ``tol_K`` (K) ; ``backend`` optionnel.

    Sorties (unités) :
        booléen (sans dimension) : vrai si la branche saturée a été
        imposée, faux si la température a été imposée.

    Équations :
        Test de bande de ``intercooler_outlet_saturated`` puis
        ``outlet.set_attr(x=1.0)`` ou ``outlet.set_attr(T=t_out_K)``.

    Hypothèses :
        L'échangeur amont porte ``pr=1``, de sorte que la branche
        saturée hérite bien de ``p_int_Pa`` ; la pression de la
        connexion n'est pas réimposée ici.

    Limites :
        Voir le module : hors bande, une consigne sous ``Tsat`` décrirait
        un liquide aspiré côté réseau comme côté maison rejette
        (infeasible) ; dans la bande, seule la branche ``x=1`` décrit
        l'état maison.

    Statuts :
        Sans objet : booléen seul ; erreur du backend propagée si
        ``p_int_Pa`` est hors domaine.

    Références :
        ``cycles_tespy/two_stage_intercooler_ref.py`` (branche limite
        mesurée la première) ; ``cycles/two_stage_intercooler.py``.
    """
    if intercooler_outlet_saturated(t_out_K, p_int_Pa, tol_K, backend=backend):
        outlet.set_attr(x=1.0)
        return True
    outlet.set_attr(T=t_out_K)
    return False


def liquid_compressor_inlet(
    points: tuple[TespyStatePoint, ...],
    inlet_roles: frozenset[str],
) -> TespyStatePoint | None:
    """Repère une aspiration de compresseur qui n'est pas de la vapeur.

    Rôle :
        Garde post-résolution commune aux réseaux à échangeur fermé :
        parmi les points d'état dont le rôle est une aspiration de
        compresseur, signaler le premier dont le titre sort du domaine
        vapeur. Le solveur TESPy peut converger vers une branche
        d'aspiration de liquide sans lever d'erreur (mesuré) ; une
        telle solution doit être rejetée sans nombre plutôt que
        convertie.

    Entrées (unités) :
        ``points`` (points d'état TESPy résolus) ; ``inlet_roles``
        (rôles des aspirations : ``evap_outlet`` et chaque
        ``intercooler{k}_outlet``).

    Sorties (unités) :
        Le point fautif (``TespyStatePoint``) si une aspiration a
        ``x`` indéterminé ou inférieur à ``1 - VAPOUR_X_TOLERANCE`` ;
        ``None`` si toutes les aspirations sont de la vapeur.

    Équations :
        Test ``x < 1 - VAPOUR_X_TOLERANCE`` sur chaque aspiration
        (``x`` sans dimension). Les aspirations vapeur convergent à
        ``x = 1`` exactement, saturées comme surchauffées (mesuré,
        TESPy 0.12.4) ; la branche fautive mesurée est à ``x`` ≈ 0.

    Hypothèses :
        Le titre TESPy d'une aspiration surchauffée vaut 1 (et non
        ``> 1``) : le critère vapeur est donc ``x`` au voisinage de 1
        par le bas, jamais au-dessus.

    Limites :
        La garde ne distingue pas les branches fautives à aspiration
        restée vapeur (autres erreurs de convergence) ; elle ne couvre
        que l'aspiration de liquide, seul mode fautif mesuré sur ces
        réseaux. Elle ne remplace ni la bande de saturation (qui
        évite la branche fautive en specifiant la vapeur saturée) ni
        les bornes de faisabilité des enveloppes.

    Statuts :
        Sans objet : le point fautif ou ``None`` ; l'appelant traduit
        en statut ``not_converged`` sans nombre.

    Références :
        Mesures consignées dans la docstring du module (branche
        liquide à ``Tsat - 5e-7 K`` sans bande, réseau deux-étages).
    """
    for point in points:
        if point.role not in inlet_roles:
            continue
        if point.x is None or point.x < 1.0 - VAPOUR_X_TOLERANCE:
            return point
    return None


def unexpected_flash_outlet(
    points: tuple[TespyStatePoint, ...],
    *,
    liquid_roles: frozenset[str],
    vapour_roles: frozenset[str],
) -> TespyStatePoint | None:
    """Repère une sortie de bouteille flash hors de sa phase attendue.

    Rôle :
        Garde post-résolution des réseaux à bouteille flash : parmi
        les points d'état dont le rôle est une sortie de bouteille,
        signaler le premier dont le titre sort de la phase attendue —
        liquide saturé (``x`` ≈ 0) pour une sortie basse, vapeur
        saturée (``x`` ≈ 1) pour une sortie haute. Le solveur impose
        les états des sorties du séparateur, mais une convergence sur
        une branche à débit nul ou à phases inversées doit être
        rejetée sans nombre plutôt que convertie.

    Entrées (unités) :
        ``points`` (points d'état TESPy résolus) ; ``liquid_roles``
        (rôles des sorties liquides attendues) ; ``vapour_roles``
        (rôles des sorties vapeur attendues).

    Sorties (unités) :
        Le point fautif (``TespyStatePoint``) si une sortie liquide a
        ``x`` indéterminé ou supérieur à ``LIQUID_X_TOLERANCE``, ou si
        une sortie vapeur a ``x`` indéterminé ou inférieur à
        ``1 - VAPOUR_X_TOLERANCE`` ; ``None`` si toutes les sorties
        sont dans leur phase attendue.

    Équations :
        Tests directs sur ``x`` (sans dimension) de chaque sortie
        listée. Mesuré sur le réseau à bouteille du dépôt (TESPy
        0.12.4, balayage des bords de pression intermédiaire) :
        sortie liquide à ``x`` = 0 (±1e-17), sortie vapeur à ``x`` =
        1 (±1e-16).

    Hypothèses :
        Les rôles fournis par l'appelant décrivent bien les sorties
        de la bouteille modélisée ; le point d'entrée de la bouteille
        (mélange quelconque) n'est jamais testé ici.

    Limites :
        La garde ne couvre que la phase des sorties listées, pas les
        autres modes de convergence fautive (débits nuls sur une
        branche : ils restent visibles dans les débits rapportés et
        traités par les contrôles d'enveloppe).

    Statuts :
        Sans objet : le point fautif ou ``None`` ; l'appelant traduit
        en statut ``not_converged`` sans nombre.

    Références :
        Mesures consignées dans la docstring du module (réseau à
        bouteille flash, ``Merge`` + ``EquilibriumSeparator`` TESPy).
    """
    for point in points:
        if point.role in liquid_roles and (
            point.x is None or point.x > LIQUID_X_TOLERANCE
        ):
            return point
        if point.role in vapour_roles and (
            point.x is None or point.x < 1.0 - VAPOUR_X_TOLERANCE
        ):
            return point
    return None

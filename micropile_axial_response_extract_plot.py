from micropile_axial_response_nonlinear_solver import SolveurNonLineaire
from micropile_axial_response_tools import (
    _coeff_qs_palier_1_2,
    _tolerance_division,
    _float_positif,
    chemin_sortie_utilisateur,
)
from micropile_axial_response_mesh import MaillageMicropieu
from micropile_axial_response_units import SystemeUnites, kN_m_mm_cm2
from matplotlib.ticker import AutoMinorLocator
from pathlib import Path
import matplotlib.pyplot as plt
import numpy as np


class Courbe:
    """
    Représente une courbe 2D prête à être tracée.

    x et y doivent être deux listes non vides de même longueur.
    """

    x: list[float]
    y: list[float]
    x_label: str
    y_label: str
    titre: str

    def __init__(self, x: list[float], y: list[float], x_label: str, y_label: str, titre: str) -> None:
        # Contrôle minimal
        if not x or not y:
            raise ValueError("Liste(s) x et/ou y vide(s)")
        if len(x) != len(y):
            raise ValueError("Longeur des listes x et y différentes")
        self.x = x
        self.y = y
        self.x_label = x_label
        self.y_label = y_label
        self.titre = titre


def courbe_N_s(res_nl: SolveurNonLineaire, unites: SystemeUnites = kN_m_mm_cm2) -> Courbe:
    """
    Construit la courbe effort normal en tête / déplacement axial en tête.

    Les valeurs sont extraites pour tous les états convergés de la solution non linéaire
    et converties dans le système d'unités utilisateur.
    """
    res_nl.verifier_execution_calcul()
    x = []
    y = []
    for etat in res_nl.solution_non_lineaire:
        if not etat.convergence:
            raise ValueError("Un ou plusieurs états n'ont pas convergés")
        x.append(etat.s_tete / unites.facteur_deplacement_vers_solveur)
        y.append(etat.n_tete / unites.facteur_force_vers_solveur)
    courbe = Courbe(
        x,
        y,
        f"s ({unites.unite_deplacement})",
        f"N ({unites.unite_force})",
        "Effort normal en tête fonction du déplacement axial en tête",
    )
    return courbe


def courbe_K_N(res_nl: SolveurNonLineaire, unites: SystemeUnites = kN_m_mm_cm2) -> Courbe:
    """
    Construit la courbe de raideur axiale en tête en fonction de l'effort normal en tête.

    La raideur est calculée par K = N / s. Si le déplacement en tête est trop proche de zéro,
    la valeur est fixée à NaN.
    """
    res_nl.verifier_execution_calcul()
    tolerance_division = _float_positif(_tolerance_division(), name="tolerance_division")
    x = []
    y = []
    for etat in res_nl.solution_non_lineaire:
        if not etat.convergence:
            raise ValueError("Un ou plusieurs états n'ont pas convergés")
        x.append(etat.n_tete / unites.facteur_force_vers_solveur)
        if abs(etat.s_tete) > tolerance_division:
            raideur = etat.n_tete / etat.s_tete
        else:
            raideur = np.nan
        y.append(raideur / unites.facteur_raideur_axiale_vers_solveur)
    courbe = Courbe(
        x,
        y,
        f"N ({unites.unite_force})",
        f"K ({unites.unite_raideur_axiale})",
        "Raideur axiale",
    )
    return courbe


def courbe_z_eq_N(res_nl: SolveurNonLineaire, unites: SystemeUnites = kN_m_mm_cm2) -> Courbe:
    """
    Voir la défintion de la fonction z_eq_K()

    Cette fonction calcule z_eq pour que la raideur en tête de micropieu
    soit égale à celle résultant du calcul non linéaire
    (pour K_app = inf uniquement)
    """
    res_nl.verifier_execution_calcul()
    tolerance_division = _float_positif(_tolerance_division(), name="tolerance_division")
    x = []
    y = []
    for etat in res_nl.solution_non_lineaire:
        if not etat.convergence:
            raise ValueError("Un ou plusieurs états n'ont pas convergés")
        x.append(etat.n_tete / unites.facteur_force_vers_solveur)
        if abs(etat.s_tete) > tolerance_division:
            raideur = etat.n_tete / etat.s_tete
            z, k = res_nl.maillage.mp.z_eq_K(raideur, tolerance=1e-6)
            if k == np.inf:
                z_eq = z
            else:
                z_eq = np.nan
        else:
            z_eq = np.nan
        y.append(z_eq / unites.facteur_longueur_vers_solveur)
    courbe = Courbe(
        x,
        y,
        f"N ({unites.unite_force})",
        f"z_eq ({unites.unite_longueur})",
        "Profondeur appui rigide équivalent",
    )
    return courbe


def rechercher_etat(res_nl: SolveurNonLineaire, N: float, tolerance: float = 0.05) -> int:
    """
    Recherche l'état dont l'effort normal en tête est le plus proche de N.

    N est défini dans les unités solveur.
    Une exception est levée si aucun état n'est trouvé à une distance relative acceptable.
    """
    res_nl.verifier_execution_calcul()
    N = _float_positif(N, name="N")
    tolerance = _float_positif(tolerance, name="tolerance")
    if tolerance > 0.25:
        raise ValueError("Tolérance trop importante (<=0.25)")
    if N > res_nl.n_limite_max:
        raise ValueError("N doit être <= N lim")
    i = -1
    delta_N = np.inf
    for j, etat in enumerate(res_nl.solution_non_lineaire):
        if not etat.convergence:
            raise ValueError("Un ou plusieurs états n'ont pas convergés")
        if abs(N - etat.n_tete) < delta_N:
            i = j
            delta_N = abs(N - etat.n_tete)
    if i == -1:
        raise ValueError("Erreur dans la recherche de N")
    if delta_N / N > tolerance:
        raise ValueError("Pas d'état à proximité, augmenter le nombre d'incréments")
    return i


def resultats_etat(
    res_nl: SolveurNonLineaire, alpha_N: float, unites: SystemeUnites = kN_m_mm_cm2
) -> tuple[float, float, float, float, float]:
    """
    Recherche l'état dont l'effort normal en tête est le plus proche de alpha_N*N_lim.
    Pour cet état, retourne (N, s, K, z_eq, K_app)

    * N, s et K: effort normal en tête, tassement en tête et raideur en tête
    * z_eq et K_app: position de l'appui de raideur K_app permettant de retrouver K
    Voir fonction z_eq_K() dans micropile_axial_response_data.py

    Les résultats sont retournés en unités utilisateur.
    """
    res_nl.verifier_execution_calcul()
    alpha_N = _float_positif(alpha_N, name="alpha_N")
    if alpha_N > 1:
        raise ValueError(f"alpha_N (= {alpha_N:.2f}) doit être <=1")
    N_cible = alpha_N * res_nl.n_limite_max  # en unités solveur
    id = rechercher_etat(res_nl, N_cible)
    N = res_nl.solution_non_lineaire[id].n_tete
    s = _float_positif(res_nl.solution_non_lineaire[id].s_tete, name="s")
    K = N / s
    z_eq, K_app = res_nl.maillage.mp.z_eq_K(K)
    N = N / unites.facteur_force_vers_solveur
    s = s / unites.facteur_deplacement_vers_solveur
    K = K / unites.facteur_raideur_axiale_vers_solveur
    z_eq = z_eq / unites.facteur_longueur_vers_solveur
    K_app = K_app / unites.facteur_raideur_axiale_vers_solveur
    return N, s, K, z_eq, K_app


def courbe_N_z(res_nl: SolveurNonLineaire, id_etat: int, unites: SystemeUnites = kN_m_mm_cm2) -> Courbe:
    """
    Valeurs au noeuds
    """
    res_nl.verifier_execution_calcul()
    if type(id_etat) is not int or id_etat < 0 or id_etat >= len(res_nl.solution_non_lineaire):
        raise ValueError("id_etat hors bornes")
    etat = res_nl.solution_non_lineaire[id_etat]
    if not etat.convergence:
        raise ValueError("L'état n'a pas convergé")
    x = []
    y = []
    for element in etat.resultats_etat_nl:
        x.append(element.z0 / unites.facteur_longueur_vers_solveur)
        x.append(element.z1 / unites.facteur_longueur_vers_solveur)
        y.append(element.N0 / unites.facteur_force_vers_solveur)
        y.append(element.N1 / unites.facteur_force_vers_solveur)
    courbe = Courbe(
        x, y, f"z ({unites.unite_longueur})", f"N ({unites.unite_force})", "Effort normal fonction de la profondeur"
    )
    return courbe


def courbe_eps_z(res_nl: SolveurNonLineaire, id_etat: int, unites: SystemeUnites = kN_m_mm_cm2) -> Courbe:
    """
    Valeurs au noeuds
    """
    res_nl.verifier_execution_calcul()
    if type(id_etat) is not int or id_etat < 0 or id_etat >= len(res_nl.solution_non_lineaire):
        raise ValueError("id_etat hors bornes")
    etat = res_nl.solution_non_lineaire[id_etat]
    if not etat.convergence:
        raise ValueError("L'état n'a pas convergé")
    x = []
    y = []
    for element in etat.resultats_etat_nl:
        x.append(element.z0 / unites.facteur_longueur_vers_solveur)
        x.append(element.z1 / unites.facteur_longueur_vers_solveur)
        y.append(element.eps0 / unites.facteur_deformation_vers_solveur)
        y.append(element.eps1 / unites.facteur_deformation_vers_solveur)
    courbe = Courbe(
        x,
        y,
        f"z ({unites.unite_longueur})",
        f"ε ({unites.unite_deformation})",
        "Déformation axiale fonction de la profondeur",
    )
    return courbe


def courbe_sigma_z(res_nl: SolveurNonLineaire, id_etat: int, unites: SystemeUnites = kN_m_mm_cm2) -> Courbe:
    """
    Valeurs au noeuds
    """
    res_nl.verifier_execution_calcul()
    if type(id_etat) is not int or id_etat < 0 or id_etat >= len(res_nl.solution_non_lineaire):
        raise ValueError("id_etat hors bornes")
    etat = res_nl.solution_non_lineaire[id_etat]
    if not etat.convergence:
        raise ValueError("L'état n'a pas convergé")
    x = []
    y = []
    for i, element in enumerate(etat.resultats_etat_nl):
        x.append(element.z0 / unites.facteur_longueur_vers_solveur)
        x.append(element.z1 / unites.facteur_longueur_vers_solveur)
        y.append(element.eps0 * res_nl.maillage.elements[i].module_e / unites.facteur_contrainte_normale_vers_solveur)
        y.append(element.eps1 * res_nl.maillage.elements[i].module_e / unites.facteur_contrainte_normale_vers_solveur)
    courbe = Courbe(
        x,
        y,
        f"z ({unites.unite_longueur})",
        f"σ ({unites.unite_contrainte_normale})",
        "Contrainte normale (N/S) fonction de la profondeur",
    )
    return courbe


def courbe_s_z(res_nl: SolveurNonLineaire, id_etat: int, unites: SystemeUnites = kN_m_mm_cm2) -> Courbe:
    """
    Valeurs au noeuds
    """
    res_nl.verifier_execution_calcul()
    if type(id_etat) is not int or id_etat < 0 or id_etat >= len(res_nl.solution_non_lineaire):
        raise ValueError("id_etat hors bornes")
    etat = res_nl.solution_non_lineaire[id_etat]
    if not etat.convergence:
        raise ValueError("L'état n'a pas convergé")
    x = []
    y = []
    for element in etat.resultats_etat_nl:
        x.append(element.z0 / unites.facteur_longueur_vers_solveur)
        x.append(element.z1 / unites.facteur_longueur_vers_solveur)
        y.append(element.s0 / unites.facteur_deplacement_vers_solveur)
        y.append(element.s1 / unites.facteur_deplacement_vers_solveur)
    courbe = Courbe(
        x,
        y,
        f"z ({unites.unite_longueur})",
        f"s ({unites.unite_deplacement})",
        "Déplacement vertical fonction de la profondeur",
    )
    return courbe


def courbe_tau_z(res_nl: SolveurNonLineaire, id_etat: int, unites: SystemeUnites = kN_m_mm_cm2) -> Courbe:
    """
    Valeurs aux éléments
    """
    res_nl.verifier_execution_calcul()
    if type(id_etat) is not int or id_etat < 0 or id_etat >= len(res_nl.solution_non_lineaire):
        raise ValueError("id_etat hors bornes")
    etat = res_nl.solution_non_lineaire[id_etat]
    if not etat.convergence:
        raise ValueError("L'état n'a pas convergé")
    x = []
    y = []
    for element in etat.resultats_etat_nl:
        x.append(element.z0 / unites.facteur_longueur_vers_solveur)
        x.append(element.z1 / unites.facteur_longueur_vers_solveur)
        tau_element = (element.tau0 + element.tau1) / 2
        y.append(tau_element / unites.facteur_contrainte_cisaillement_vers_solveur)
        y.append(tau_element / unites.facteur_contrainte_cisaillement_vers_solveur)
    courbe = Courbe(
        x,
        y,
        f"z ({unites.unite_longueur})",
        f"τ ({unites.unite_contrainte_cisaillement})",
        "Contrainte de cisaillement micropieu / sol fonction de la profondeur",
    )
    return courbe


def courbe_palier_tau_z(maillage: MaillageMicropieu, palier: int, unites: SystemeUnites = kN_m_mm_cm2) -> Courbe:
    """
    Construit la courbe des paliers de cisaillement tau(z).

    """
    maillage.verifier_finalisation_maillage()
    x = []
    y = []
    if palier == 1:
        coeff = _coeff_qs_palier_1_2()
    elif palier == 2:
        coeff = 1.0
    else:
        raise ValueError("Palier = 1 (entre domaines 1 et 2) ou 2 (entre domaines 2 et 3)")
    for element in maillage.elements:
        x.append(element.z0 / unites.facteur_longueur_vers_solveur)
        x.append(element.z1 / unites.facteur_longueur_vers_solveur)
        y.append(coeff * element.frottement_qs / unites.facteur_contrainte_cisaillement_vers_solveur)
        y.append(coeff * element.frottement_qs / unites.facteur_contrainte_cisaillement_vers_solveur)
    courbe = Courbe(
        x, y, f"z ({unites.unite_longueur})", f"τ ({unites.unite_contrainte_cisaillement})", f"Palier {palier}"
    )
    return courbe


def tracer_courbe(
    courbes: list[Courbe],
    dossier_courbes: Path,
    seuils: list[Courbe] | None = None,
    convention_geotechnique: bool = False,
    name: str = "courbe",
    figsize: tuple = (6, 4),
) -> None:
    """
    Trace une ou plusieurs courbes avec matplotlib et enregistre le résultat au format PNG.

    Les courbes doivent avoir des axes compatibles. Des seuils peuvent être ajoutés en
    pointillés. Le tracé peut être réalisé suivant la convention géotechnique.
    """
    # vérifications minimales - concordance unités non testée
    if not courbes:
        raise ValueError("Pas de courbe à tracer")
    courbe_0 = courbes[0]
    for courbe in courbes:
        if type(courbe) is not Courbe:
            raise ValueError("Chaque élément de la liste doit être un objet Courbe")
        if courbe.x_label != courbe_0.x_label or courbe.y_label != courbe_0.y_label:
            raise ValueError("Les courbes doivent avoir les mêmes labels d'axes")
    if seuils:
        seuil_0 = seuils[0]
        for seuil in seuils:
            if type(seuil) is not Courbe:
                raise ValueError("Chaque élément de la liste doit être un objet Courbe")
            if (
                seuil.x_label != seuil_0.x_label
                or seuil.y_label != seuil_0.y_label
                or seuil.x_label != courbe_0.x_label
                or seuil.y_label != courbe_0.y_label
            ):
                raise ValueError("Les courbes doivent avoir les mêmes labels d'axes")
    dossier_courbes = chemin_sortie_utilisateur(dossier_courbes)
    dossier_courbes.mkdir(exist_ok=True)
    fig, axe = plt.subplots(figsize=figsize)
    if convention_geotechnique:
        for courbe in courbes:
            axe.plot(courbe.y, courbe.x, label=courbe.titre, linestyle="-", color="black", linewidth=2)
        if seuils:
            for seuil in seuils:
                axe.plot(seuil.y, seuil.x, label=seuil.titre, linestyle=":", color="red", linewidth=2)
        axe.set_xlabel(courbe_0.y_label)
        axe.set_ylabel(courbe_0.x_label)
        axe.invert_yaxis()
    else:
        for courbe in courbes:
            axe.plot(courbe.x, courbe.y, label=courbe.titre, linestyle="-", color="black", linewidth=2)
        if seuils:
            for seuil in seuils:
                axe.plot(seuil.x, seuil.y, label=seuil.titre, linestyle=":", color="red", linewidth=2)
        axe.set_xlabel(courbe_0.x_label)
        axe.set_ylabel(courbe_0.y_label)
    axe.grid(True)
    axe.xaxis.set_minor_locator(AutoMinorLocator())
    axe.yaxis.set_minor_locator(AutoMinorLocator())
    axe.grid(which="minor", linestyle=":", linewidth=0.5)
    fig.savefig(dossier_courbes / f"{name}.png", dpi=300, bbox_inches="tight", pad_inches=0.02)
    plt.close(fig)


fonctions_globales = [courbe_N_s, courbe_K_N, courbe_z_eq_N]
fonctions_etats = [courbe_N_z, courbe_eps_z, courbe_sigma_z, courbe_s_z, courbe_tau_z]
fonction_etat_speciale = [courbe_tau_z]

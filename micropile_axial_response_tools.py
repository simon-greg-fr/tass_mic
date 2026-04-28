"""
Données script, outils génériques et métier
"""

import math
import sys
import shutil
from typing import Any
from micropile_axial_response_units import SystemeUnites, kN_m_mm_cm2
from dataclasses import dataclass
from pathlib import Path

"""
Données script
"""


@dataclass(frozen=True)
class DonneesScript:
    nom: str
    nom_abrege: str
    version: str
    date_version: str


donnees_script = DonneesScript(
    nom="TASS MIC",
    nom_abrege="TASS_MIC",
    version="1.0",
    date_version="28-04-26",
)


def _marge_rapport() -> float:
    """
    Marges horizontales et verticales du rapport pdf
    """
    return 35


# chemin_ressource : dans le dossier du script
def chemin_ressource(*parts) -> Path:
    if getattr(sys, "frozen", False):  # mode exe PyInstaller (onedir)
        base = Path(getattr(sys, "_MEIPASS", Path(sys.executable).parent))
    else:
        base = Path(__file__).resolve().parent  # mode dev
    return base.joinpath(*parts)


# chemin_sortie_utilisateur: dans le dossier document
def chemin_sortie_utilisateur(*parts) -> Path:
    base = Path.home() / "Documents" / f"{donnees_script.nom_abrege}_{donnees_script.version}"
    doc = base.joinpath("doc")
    chemin = base.joinpath(*parts)
    chemin.parent.mkdir(parents=True, exist_ok=True)
    base.mkdir(exist_ok=True)
    doc.mkdir(exist_ok=True)
    return chemin


def copier_doc_vers_utilisateur():
    source = chemin_ressource("doc")
    destination = chemin_sortie_utilisateur("doc")

    if not source.exists():
        raise FileNotFoundError("Dossier doc source introuvable")

    for fichier in source.iterdir():
        dest_file = destination / fichier.name
        if not dest_file.exists():
            shutil.copy2(fichier, dest_file)


"""
Paramétrage calcul non linéaire
"""


def _nombre_increments() -> int:
    return 300


def _nombre_maximal_iterations() -> int:
    return 10


"""
Outils génériques
"""


def _float_positif(x: Any, name: str, strictement: bool = True) -> float:
    """
    Vérifie qu'un paramètre est un nombre fini >0 ou >=0

    :param x: paramètre à tester
    :type x: Any
    :param name: nom du paramètre
    :type name: str
    :param strictement: True si >0 (défaut), False si >=0
    :type strictement: bool
    :return:
    :rtype: float
    """
    try:
        res = float(x)
    except (TypeError, ValueError) as e:
        raise TypeError(f"{name} doit être un nombre") from e
    if not math.isfinite(res):
        raise ValueError(f"{name} doit être un nombre fini")
    if strictement:
        if res <= 0:
            raise ValueError(f"{name} doit être un nombre strictement positif")
    else:
        if res < 0:
            raise ValueError(f"{name} doit être un nombre positif")
    return res


def _float_finite(x: Any, name: str) -> float:
    """
    Vérifie qu'un paramètre est un nombre fini

    :param x: paramètre à tester
    :type x: Any
    :param name: nom du paramètre
    :type name: str
    :return:
    :rtype: float
    """
    try:
        res = float(x)
    except (TypeError, ValueError) as e:
        raise TypeError(f"{name} doit être un nombre") from e
    if not math.isfinite(res):
        raise ValueError(f"{name} doit être un nombre fini")
    return res


def aire_tube(
    diametre_ext: float,
    epaisseur: float,
    corrosion_ext: float = 0,
    corrosion_int: float = 0,
    unites: SystemeUnites = kN_m_mm_cm2,
) -> float:
    """
    Calcul l'aire d'un tube circulaire avec réduction de l'épaisseur par corrosion sur les deux faces

    Entrées en unités utilisateur de dimension de section (ex: mm).
    Résultat renvoyé en unité utilisateur d’aire de section (ex: cm²).
    La conversion vers les unités solveur est faite ensuite dans ArmaMic.

    :param diametre_ext:
    :type diametre_ext: float
    :param epaisseur:
    :type epaisseur: float
    :param corrosion_ext:
    :type corrosion_ext: float, par défaut = 0
    :param corrosion_int:
    :type corrosion_int: float, par défaut = 0
    """
    diametre_ext = _float_positif(diametre_ext, name="diametre_ext") * unites.facteur_dimension_section_vers_solveur
    epaisseur = _float_positif(epaisseur, name="epaisseur") * unites.facteur_dimension_section_vers_solveur
    corrosion_ext = (
        _float_positif(corrosion_ext, name="corrosion_ext", strictement=False)
        * unites.facteur_dimension_section_vers_solveur
    )
    corrosion_int = (
        _float_positif(corrosion_int, name="corrosion_int", strictement=False)
        * unites.facteur_dimension_section_vers_solveur
    )
    if corrosion_ext + corrosion_int >= epaisseur:
        raise ValueError("corrosion_ext + corrosion_int doit être < epaisseur")
    if corrosion_ext >= diametre_ext / 2:
        raise ValueError("corrosion_ext doit être < diametre_ext/2")
    if epaisseur > diametre_ext / 2 + corrosion_int:
        raise ValueError("epaisseur doit être <= diametre_ext/2 + corrosion_int")
    aire = (
        math.pi
        / 4
        * ((diametre_ext - 2 * corrosion_ext) ** 2 - (diametre_ext - 2 * epaisseur + 2 * corrosion_int) ** 2)
    ) / unites.facteur_aire_section_vers_solveur
    return aire


def _tolerance_division() -> float:
    """
    <= tolerance_division() signifie = 0
    """
    return 1e-12


"""
Définition de la relation tau(s) - méthode de Frank et Zhao

k = coeff_k_domaine * coeff_k_sollicitation * k_tau 

coeff_k_domaine         : 1 (domaine 1), 0.2 (domaine 2), 0 domaine 3
coeff_k_sollicitation   : 1 (statique), 1 (sismique min), 3 (sismique max)
"""


def _k_tau(sol_fin: bool, module_pressio: float, diametre: float) -> float:
    if type(sol_fin) is not bool:
        raise ValueError("sol_fin doit être un bool")
    module_pressio = _float_positif(module_pressio, name="module_pressio", strictement=False)
    diametre = _float_positif(diametre, name="diametre")
    if sol_fin:  # sol fin
        ktau = 2.0 * module_pressio / diametre
    else:  # sol granulaire
        ktau = 0.8 * module_pressio / diametre
    return ktau


def _coeff_qs_palier_1_2() -> float:
    """
    Palier entre domaines 1 et 2 à :
    coeff_qs_palier_1_2()*qs
    """
    return 0.5


def _tau_domaine(tau: float, qs: float) -> int:
    """
    Domaine en fonction de tau

    abs(tau) <= abs(qs/2)           -> domaine 1
    abs(qs/2) < abs(tau) < abs(qs)  -> domaine 2
    abs(qs) <= abs(tau)             -> domaine 3
    """
    tau = abs(_float_finite(tau, name="tau"))
    qs = abs(_float_finite(qs, name="qs"))
    if tau <= qs * _coeff_qs_palier_1_2():
        domaine = 1
    elif tau < qs:
        domaine = 2
    else:
        domaine = 3
    return domaine


def _tau_s_coeff_k_domaine(domaine: int, palier: float = 1e-6) -> float:
    if domaine == 1:  # domaine élastique
        k = 1.0
    elif domaine == 2:
        k = 0.2
    elif domaine == 3:  # palier horizontal
        k = _float_positif(palier, name="palier")
    else:
        raise ValueError("domaine invalide (1, 2 ou 3)")
    return k


def _coeff_k_sollicitation(type_sollicitation: str) -> float:
    """
    type_sollicitation: str = "statique" ou "sismique_min" ou "sismique_max"
    """
    if type_sollicitation == "statique":
        return 1.0
    elif type_sollicitation == "sismique_min":
        return 1.0
    elif type_sollicitation == "sismique_max":
        return 3.0
    else:
        raise ValueError("type_sollicitation = statique, sismique_min ou sismique_max")


def _coeff_n_max() -> float:
    """
    Limite de validité de la méthode: N_limite = _coeff_n_max * N_max
    """
    return 0.70

import math
from micropile_axial_response_tools import _float_positif
from micropile_axial_response_units import SystemeUnites, kN_m_mm_cm2
import numpy as np


class ArmaMic:
    """
    Décrit l'armature d'un micropieu

    Attributs:
    * Module d'élasticité du tube
    * Aire de la section de l'armatures
    * Système d'unités
    """

    module_elasticite: float
    aire_section: float
    unites: SystemeUnites

    def __init__(self, module_elasticite: float, aire_section: float, unites: SystemeUnites = kN_m_mm_cm2) -> None:
        self.unites = unites
        self.module_elasticite = (
            _float_positif(module_elasticite, name="module_elasticite") * self.unites.facteur_module_vers_solveur
        )
        self.aire_section = (
            _float_positif(aire_section, name="aire_section") * self.unites.facteur_aire_section_vers_solveur
        )


class Sol:
    """
    Décrit un sol

    Attributs:
    * Type de sol:
        * sol fin: true
        * sol granulaire: false
    * Module pressiométrique EM
    * Frottement axial limite par unité de surface qs
    * Système d'unités
    """

    type_sol: bool
    module_pressio: float
    frottement_qs: float
    unites: SystemeUnites

    def __init__(
        self, type_sol: bool, module_pressio: float, frottement_qs: float, unites: SystemeUnites = kN_m_mm_cm2
    ) -> None:
        self.unites = unites
        self.module_pressio = (
            _float_positif(module_pressio, name="module_pressio", strictement=False)
            * self.unites.facteur_module_vers_solveur
        )
        self.frottement_qs = (
            _float_positif(frottement_qs, name="frottement_qs", strictement=False)
            * self.unites.facteur_contrainte_cisaillement_vers_solveur
        )
        if type(type_sol) is not bool:
            raise ValueError("Type_sol doit être un booléen (True/False)")
        self.type_sol = type_sol


class MicroPieu:
    """
    Décrit un micropieu

    Attributs après finalisation :
    * Tronçons d'armatures: len([0, z1, z2, ...])=N
    * Caractéristiques des armatures: len([ArmaMic1, ArmaMic2, ...])=N-1
    * Tronçons de sol: len([0, z1', z2', ...])=N'
    * Caractéristiques des sols: len([CoucheSol1, CoucheSol2, ...])=N'-1
    * Longueur du micropieu
    * Diamètre du micropieu (dans le cas général: périmètre de frottement / pi)
    * Périmètre du micropieu (pi*diamètre)
    * Paramètre micropieu_finalise: True si micropieu finalisé, False sinon
    * Paramètre longueur minimale de tronçon
    * Système d'unités
    """

    z_troncon_armature: list[float]
    troncon_armature: list[ArmaMic]
    z_troncon_sol: list[float]
    troncon_sol: list[Sol]
    longueur_micropieu: float
    diametre_micropieu: float
    perimetre_micropieu: float
    micropieu_finalise: bool
    longueur_minimale_troncon: float
    unites: SystemeUnites

    def __init__(
        self,
        longueur_micropieu: float,
        diametre_micropieu: float,
        longueur_minimale_troncon: float = 0.50,
        unites: SystemeUnites = kN_m_mm_cm2,
    ) -> None:
        self.unites = unites
        self.longueur_micropieu = (
            _float_positif(longueur_micropieu, name="longueur_micropieu") * self.unites.facteur_longueur_vers_solveur
        )
        self.diametre_micropieu = (
            _float_positif(diametre_micropieu, name="diametre_micropieu")
            * self.unites.facteur_dimension_section_vers_solveur
        )
        self.perimetre_micropieu = math.pi * self.diametre_micropieu
        self.longueur_minimale_troncon = (
            _float_positif(longueur_minimale_troncon, name="longueur_minimale_troncon")
            * self.unites.facteur_longueur_vers_solveur
        )
        self.z_troncon_armature = [0.0]
        self.troncon_armature = []
        self.z_troncon_sol = [0.0]
        self.troncon_sol = []
        self.micropieu_finalise = False

    def ajouter_armature(self, armature: ArmaMic, zdebut: float) -> None:
        """
        Ajoute une armature de zdebut à l'extrémité du micropieu
        Nécessite après définition de tous les tronçons d'utiliser finaliser_armatures()

        :param armature: caractéristiques de l'armature
        :type armature: ArmaMic
        :param zdebut: z haut armature
        :type zdebut: float, =0 pour le premier tronçon
        """

        if type(armature) is not ArmaMic:
            raise ValueError("Tronçon non défini")
        if self.z_troncon_armature[-1] >= self.longueur_micropieu:
            raise ValueError("Armature finalisée: ajout impossible")
        zdebut = (
            _float_positif(zdebut, name="zdebut armature", strictement=False)
            * self.unites.facteur_longueur_vers_solveur
        )

        if zdebut == 0.0:
            if self.troncon_armature:
                raise ValueError("Le premier tronçon d'armature (Z=0) existe déjà")
            self.troncon_armature.append(armature)
            return

        if zdebut > 0.0 and not self.troncon_armature:
            raise ValueError("Le premier tronçon d'armature doit commencer à 0")

        if 0.0 < zdebut < self.longueur_micropieu and zdebut > max(self.z_troncon_armature):
            if zdebut - max(self.z_troncon_armature) < self.longueur_minimale_troncon:
                raise ValueError(
                    f"Longueur minimale de tronçon d'armature:{self.longueur_minimale_troncon: .2f} non respectée"
                )
            self.z_troncon_armature.append(zdebut)
            self.troncon_armature.append(armature)
            return

        raise ValueError("Mauvaise définition de z_début du tronçon d'armature")

    def finaliser_armature(self) -> None:
        """
        * Vérifie la cohérence de troncon_armature et z_troncon_armature
        * Vérifie que la finalisation n'a pas déjà été effectuée
        * Finalise en rajoutant longueur_micropieu à z_troncon_armature

        """
        if not self.troncon_armature:
            raise ValueError("Aucune armature définie")
        if len(self.z_troncon_armature) != len(self.troncon_armature):
            raise ValueError("Incohérence entre z tronçons armature et caractéristiques des tronçons armature")
        if self.z_troncon_armature[-1] >= self.longueur_micropieu:
            raise ValueError("Bornes armatures déjà finalisées")
        self.z_troncon_armature.append(self.longueur_micropieu)

    def ajouter_sol(self, couche: Sol, zdebut: float) -> None:
        """
        Ajoute un tronçon de sol de zdebut à l'extrémité du micropieu.
        Nécessite après définition de tous les tronçons d'utiliser finaliser_sol()

        :param couche: caractéristiques du tronçon de sol
        :type couche: Sol
        :param zdebut: z haut tronçon sol
        :type zdebut: float, =0 pour le premier tronçon
        """

        if type(couche) is not Sol:
            raise ValueError("Tronçon de sol non défini")
        if self.z_troncon_sol[-1] >= self.longueur_micropieu:
            raise ValueError("Sol finalisé: ajout impossible")

        zdebut = (
            _float_positif(zdebut, name="zdebut sol", strictement=False) * self.unites.facteur_longueur_vers_solveur
        )

        if zdebut == 0.0:
            if self.troncon_sol:
                raise ValueError("Le premier tronçon de sol (Z=0) existe déjà")
            self.troncon_sol.append(couche)
            return

        if zdebut > 0.0 and not self.troncon_sol:
            raise ValueError("Le premier tronçon de sol doit commencer à 0")

        if 0.0 < zdebut < self.longueur_micropieu and zdebut > max(self.z_troncon_sol):
            if zdebut - max(self.z_troncon_sol) < self.longueur_minimale_troncon:
                raise ValueError(
                    f"Longueur minimale de tronçon de sol:{self.longueur_minimale_troncon: .2f} non respectée"
                )
            self.z_troncon_sol.append(zdebut)
            self.troncon_sol.append(couche)
            return

        raise ValueError("Mauvaise définition de z_début du tronçon de sol")

    def finaliser_sol(self) -> None:
        """
        * Vérifie la cohérence de troncon_sol et z_troncon_sol
        * Vérifie que la finalisation n'a pas déjà été effectuée
        * Finalise en rajoutant longueur_micropieu à z_troncon_sol

        """
        if not self.troncon_sol:
            raise ValueError("Aucun sol défini")
        if self.z_troncon_sol[-1] >= self.longueur_micropieu:
            raise ValueError("Bornes sols déjà finalisées")
        if len(self.z_troncon_sol) != len(self.troncon_sol):
            raise ValueError("Incohérence entre z tronçons sol et caractéristiques des tronçons sol")
        self.z_troncon_sol.append(self.longueur_micropieu)

    def finaliser_micropieu(self) -> None:
        """
        Fait micropieu_finalise = True si le micropieu est finalisé

        :param self: MicroPieu
        """
        if self.z_troncon_armature[-1] >= self.longueur_micropieu and self.z_troncon_sol[-1] >= self.longueur_micropieu:
            self.micropieu_finalise = True

    def verifier_finalisation_micropieu(self) -> None:
        """
        Lève une exception si le micropieu n'est pas finalisé

        :param self: MicroPieu
        """
        if not self.micropieu_finalise:
            raise ValueError("Micropieu non finalisé")

    @property
    def n_max(self) -> float:
        self.verifier_finalisation_micropieu()
        n_max = 0.0
        for i, sol in enumerate(self.troncon_sol):
            longueur = self.z_troncon_sol[i + 1] - self.z_troncon_sol[i]
            n_max += longueur * sol.frottement_qs * self.perimetre_micropieu
        return n_max

    def raideur_axiale_fictive_z(self, z: float) -> float:
        """
        Calcule la raideur axiale du micropieu supposé parfaitement appuyé en z et sans frottement sur sa longueur
        K = 1 / somme(L_i / (E_i * S_i))
        """
        self.verifier_finalisation_micropieu()
        if not (0 < z <= self.longueur_micropieu):
            raise ValueError("z doit être >0 et <= longueur micropieu")
        souplesse = 0.0
        z_courant = 0.0
        for i, arm in enumerate(self.troncon_armature):
            longueur = self.z_troncon_armature[i + 1] - self.z_troncon_armature[i]
            if z < z_courant + longueur:
                longueur = z - z_courant
            souplesse += longueur / (arm.module_elasticite * arm.aire_section)
            z_courant += longueur
            if z <= z_courant:
                return _float_positif(1 / souplesse, name="K")
        raise RuntimeError("Incohérence: z n'a pas été trouvé sur les tronçons")

    @property
    def raideur_axiale_fictive_L(self) -> float:
        return self.raideur_axiale_fictive_z(self.longueur_micropieu)

    def z_eq_K(self, K_cible: float, tolerance: float = 1e-2) -> tuple[float, float]:
        """
        On se place dans le cas où le micropieu est modélisé par une barre de longueur longueur_micropieu
        (ou une série de barres),
        - appuyée pontcuellement suivant son axe à une profondeur z_eq avec une raideur K_app
        - sans prise en compte de frottement sur la barre (N constant entre 0 et z_eq et nul au-delà)

        Cette fonction calcule (z_eq, K_app) pour que la raideur en tête de micropieu
        selon ces hypothèses soit égale à K_cible

        - si K_cible >= raideur_axiale_fictive_L
        z_eq <= longueur_micropieu, K = infini

        - sinon
        z_eq = longueur_micropieu et K != inf
        """
        K_cible = _float_positif(K_cible, name="K_cible")
        K_min = self.raideur_axiale_fictive_L

        if K_cible > K_min * (1 + tolerance):
            # Appui rigide sur la longueur du micropieu
            K = np.inf
            for i, arm in enumerate(self.troncon_armature):
                z_debut_troncon = self.z_troncon_armature[i]
                z_fin_troncon = self.z_troncon_armature[i + 1]
                K_fin_troncon = self.raideur_axiale_fictive_z(z_fin_troncon)
                S_debut_troncon = 0 if z_debut_troncon == 0 else 1 / self.raideur_axiale_fictive_z(z_debut_troncon)
                S_cible = 1 / K_cible

                if K_cible >= K_fin_troncon:
                    # z_eq sur tronçon actuel
                    z_eq = (S_cible - S_debut_troncon) * arm.module_elasticite * arm.aire_section + z_debut_troncon

        elif K_min * (1 + tolerance) >= K_cible >= K_min * (1 - tolerance):
            # Appui rigide en pied de micropieu
            z_eq = self.longueur_micropieu
            K = np.inf

        else:
            # Appui élastique en pied de micropieu
            z_eq = self.longueur_micropieu
            K = K_cible / (1 - K_cible / K_min)

        return z_eq, K

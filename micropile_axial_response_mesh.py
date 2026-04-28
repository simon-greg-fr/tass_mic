from micropile_axial_response_data import MicroPieu, ArmaMic, Sol
from micropile_axial_response_tools import _float_positif, _k_tau
from micropile_axial_response_units import SystemeUnites
from math import ceil


class ElementMaillage:
    """
    Décrit un élément de maillage

    """

    z0: float
    z1: float
    longueur_element: float
    k_tau: float  # valeur par unité de surface
    raideur_k_tau: float  # valeur pour l'élément
    rigidite_es: float
    module_e: float
    frottement_qs: float  # valeur par unité de surface
    frottement_fs: float  # valeur pour l'élément

    def __init__(
        self,
        z0: float,
        z1: float,
        k_tau: float,
        raideur_k_tau: float,
        rigidite_es: float,
        module_e: float,
        frottement_qs: float,
        frottement_fs: float,
    ) -> None:
        self.z0 = _float_positif(z0, name="z0", strictement=False)
        self.z1 = _float_positif(z1, name="z1")
        longueur_element = z1 - z0
        self.longueur_element = _float_positif(longueur_element, name="longueur_element")
        self.k_tau = _float_positif(k_tau, name="k_tau", strictement=False)
        self.raideur_k_tau = _float_positif(raideur_k_tau, name="raideur_k_tau", strictement=False)
        self.rigidite_es = _float_positif(rigidite_es, name="rigidite_es")
        self.module_e = _float_positif(module_e, name="module_e")
        self.frottement_qs = _float_positif(frottement_qs, name="frottement_qs")
        self.frottement_fs = _float_positif(frottement_fs, name="frottement_fs")


class MaillageMicropieu:
    """
    Décrit un maillage, constitué d'une liste d'ElementMaillage

    Attributs :
    * MicroPieu
    * Pas souhaité pour le maillage
    * Pas minimal relatif du maillage
    * Longueur minimale des tronçons après fusion sol / armature
    * Liste d'ElementMaillage
    * Paramètre maillage_finalise: True si maillage finalisé, False sinon
    * Tolérance sur les z
    * Système d'unités (hérité de MicroPieu)
    """

    mp: MicroPieu
    pas_souhaite: float
    alpha_b: float
    longueur_minimale_troncon_fusionne: float
    elements: list[ElementMaillage]
    maillage_finalise: bool
    tolerance: float
    unites: SystemeUnites

    def __init__(
        self,
        micropieu: MicroPieu,
        pas_souhaite: float = 0.25,
        alpha_b: float = 0.5,
        longueur_minimale_troncon_fusionne: float | None = None,
        tolerance: float = 1e-6,
    ) -> None:
        if type(micropieu) is not MicroPieu:
            raise ValueError("Micropieu invalide")
        micropieu.verifier_finalisation_micropieu()
        self.unites = micropieu.unites
        tolerance = _float_positif(tolerance, name="tolerance") * self.unites.facteur_longueur_vers_solveur
        # Vérification minimale :
        if (
            len(micropieu.z_troncon_armature) != len(micropieu.troncon_armature) + 1
            or len(micropieu.z_troncon_sol) != len(micropieu.troncon_sol) + 1
            or abs(micropieu.z_troncon_armature[-1] - micropieu.longueur_micropieu) > tolerance
            or abs(micropieu.z_troncon_sol[-1] - micropieu.longueur_micropieu) > tolerance
        ):
            raise ValueError("Micropieu invalide (définition armature / sol incorrecte)")
        self.mp = micropieu
        self.pas_souhaite = (
            _float_positif(pas_souhaite, name="pas_souhaite") * self.unites.facteur_longueur_vers_solveur
        )
        alpha_b = _float_positif(alpha_b, name="alpha_b")
        if alpha_b > 1:
            raise ValueError("alpha_b doit être <=1")
        if longueur_minimale_troncon_fusionne is None:
            self.longueur_minimale_troncon_fusionne = self.mp.longueur_minimale_troncon
        else:
            self.longueur_minimale_troncon_fusionne = (
                _float_positif(
                    longueur_minimale_troncon_fusionne,
                    name="longueur_minimale_troncon_fusionne",
                )
                * self.unites.facteur_longueur_vers_solveur
            )
        self.alpha_b = alpha_b
        self.tolerance = tolerance
        self.elements = []
        self.maillage_finalise = False

    def _fusionner_armature_sol(self) -> list[tuple[float, float, ArmaMic, Sol]]:
        """
        Fusionne les tronçons d'armature et de sol. Sur chaque nouveau troncon, les caractéristiques armature et sol sont constantes.

        :return: pour chaque nouveau troncon (zdébut, zfin, armature, sol)
        :rtype: list[tuple[float, float, ArmaMic, Sol]]
        """
        z_union = sorted(set().union(self.mp.z_troncon_armature, self.mp.z_troncon_sol))
        troncon_armature_sol: list[tuple[float, float, ArmaMic, Sol]] = []
        j = 0
        k = 0
        for i in range(len(z_union) - 1):
            z0 = z_union[i]
            z1 = z_union[i + 1]
            while (
                j <= len(self.mp.troncon_armature) - 1
                and self.mp.z_troncon_armature[j + 1]
                < z1  # len(z_troncon_armature) = len(troncon_armature) + 1 par construction
            ):
                j += 1
            arma = self.mp.troncon_armature[j]
            while (
                k <= len(self.mp.troncon_sol) - 1
                and self.mp.z_troncon_sol[k + 1] < z1  # len(z_troncon_sol) = len(troncon_sol) + 1 par construction
            ):
                k += 1
            sol = self.mp.troncon_sol[k]
            troncon_armature_sol.append((z0, z1, arma, sol))
        for i in range(len(troncon_armature_sol)):
            longueur = troncon_armature_sol[i][1] - troncon_armature_sol[i][0]
            if longueur < self.longueur_minimale_troncon_fusionne:
                raise ValueError(
                    f"Il existe un ou des tronçons fusionnés (sols + armatures) de longueur inférieure à {self.longueur_minimale_troncon_fusionne}m"
                )
        return troncon_armature_sol

    def _calculer_k_tau(self, sol: Sol) -> float:
        """
        Calcule k tau pour un sol "sol"
        """
        k = _k_tau(sol.type_sol, sol.module_pressio, self.mp.diametre_micropieu)
        return k

    def _calculer_k_tau_discret(self, sol: Sol, longueur: float) -> float:
        """
        Calcule raideur k tau pour un élément de longueur "longueur" dans un sol "sol"
        """
        k_discret = (
            _k_tau(sol.type_sol, sol.module_pressio, self.mp.diametre_micropieu)
            * self.mp.perimetre_micropieu
            * longueur
        )
        return k_discret

    def construire(self) -> None:
        """
        Construit le maillage et le stocke dans elements: list[ElementMaillage]

        :param self: MaillageMicropieu
        """
        self.elements = []
        self.maillage_finalise = False
        troncon_armature_sol = self._fusionner_armature_sol()
        longueur_maximale_element = min(self.pas_souhaite, self.alpha_b * self.mp.diametre_micropieu)
        for i in range(len(troncon_armature_sol)):
            longueur_troncon = troncon_armature_sol[i][1] - troncon_armature_sol[i][0]
            nombre_elements = ceil(longueur_troncon / longueur_maximale_element)
            longueur_element = longueur_troncon / nombre_elements
            k_tau = self._calculer_k_tau(troncon_armature_sol[i][3])
            raideur_k_tau = self._calculer_k_tau_discret(troncon_armature_sol[i][3], longueur_element)
            rigidite_es = troncon_armature_sol[i][2].module_elasticite * troncon_armature_sol[i][2].aire_section
            module_e = troncon_armature_sol[i][2].module_elasticite
            frottement_qs = troncon_armature_sol[i][3].frottement_qs
            frottement_fs = frottement_qs * longueur_element * self.mp.perimetre_micropieu

            for j in range(nombre_elements):
                z0 = troncon_armature_sol[i][0] + j * longueur_element
                z1 = troncon_armature_sol[i][0] + (j + 1) * longueur_element
                self.elements.append(
                    ElementMaillage(z0, z1, k_tau, raideur_k_tau, rigidite_es, module_e, frottement_qs, frottement_fs)
                )

        # Vérification minimale
        delta_z = max(abs(self.elements[i + 1].z0 - self.elements[i].z1) for i in range(len(self.elements) - 1))
        if self.elements[0].z0 != 0 or self.elements[-1].z1 != self.mp.longueur_micropieu or delta_z > self.tolerance:
            raise ValueError("Erreur de construction du maillage")

        self.maillage_finalise = True

    def verifier_finalisation_maillage(self) -> None:
        """
        Lève une exception si le maillage n'a pas été généré

        :param self: MaillageMicropieu
        """
        if not self.maillage_finalise:
            raise ValueError("Maillage absent")

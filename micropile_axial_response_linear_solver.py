from micropile_axial_response_mesh import MaillageMicropieu
from micropile_axial_response_tools import _float_positif, _float_finite, _tolerance_division
from numpy.typing import NDArray
import numpy as np


class ResultatElement:
    """
    Décrit les résultats sur un élément (0: origine, 1: extrémité)

    * N:      effort normal                                         >0 en compression
    * s:      déplacement axial                                     >0 vers le bas
    * eps:    déformation axiale                                    >0 pour un rétrécissement (compression)
    * tau:    contrainte de cisaillement     sol sur micropieu      >0 vers le haut
    """

    z0: float
    z1: float
    N0: float
    N1: float
    s0: float
    s1: float
    eps0: float
    eps1: float
    tau0: float
    tau1: float

    def __init__(
        self,
        z0: float,
        z1: float,
        N0: float,
        N1: float,
        s0: float,
        s1: float,
        eps0: float,
        eps1: float,
        tau0: float,
        tau1: float,
    ) -> None:
        self.z0 = _float_positif(z0, name="z0", strictement=False)
        self.z1 = _float_positif(z1, name="z1", strictement=True)
        self.N0 = _float_finite(N0, name="N0")
        self.N1 = _float_finite(N1, name="N1")
        self.s0 = _float_finite(s0, name="s0")
        self.s1 = _float_finite(s1, name="s1")
        self.eps0 = _float_finite(eps0, name="eps0")
        self.eps1 = _float_finite(eps1, name="eps1")
        self.tau0 = _float_finite(tau0, name="tau0")
        self.tau1 = _float_finite(tau1, name="tau1")


def meme_element(res1: ResultatElement, res2: ResultatElement) -> None:
    """
    Compare deux ResultatElement et lève un exception s'ils correspondent pas au même élément
    """
    if type(res1) is not ResultatElement or type(res2) is not ResultatElement:
        raise ValueError("Les éléments comparés doivent être des ResultatElement")
    if res1.z0 != res2.z0 or res1.z1 != res2.z1:
        raise ValueError("Les éléments comparés doivent être identiques")


class SolveurLineaire:
    """
    Décrit un calcul linéaire
    Renvoie les résultats dans une liste de ResultatElement
    """

    maillage: MaillageMicropieu
    coeff_k_sollicitation: float
    coeff_k_domaine: list[float]
    tolerance_division: float

    def __init__(
        self,
        maillage: MaillageMicropieu,
        coeff_k_sollicitation: float,
        coeff_k_domaine: list[float],
    ) -> None:
        maillage.verifier_finalisation_maillage()
        self.maillage = maillage
        self.coeff_k_sollicitation = _float_positif(coeff_k_sollicitation, name="coeff_k_sollicitation")
        if len(coeff_k_domaine) != len(self.maillage.elements):
            raise ValueError("Longueur coeff_k_domaine incohérente avec maillage.elements")
        self.coeff_k_domaine = []
        for i in range(len(coeff_k_domaine)):
            self.coeff_k_domaine.append(_float_positif(coeff_k_domaine[i], name="coeff_k_domaine", strictement=False))
        self.tolerance_division = _float_positif(_tolerance_division(), name="tolerance_division")

    def _calculer_K(self, i_element: int) -> float:
        raideur = (
            self.maillage.elements[i_element].raideur_k_tau
            * self.coeff_k_sollicitation
            * self.coeff_k_domaine[i_element]
        )
        return raideur

    def _calculer_tau(self, deplacement: float, i_element: int) -> float:
        tau = (
            deplacement
            * self._calculer_K(i_element)
            / (self.maillage.mp.perimetre_micropieu * self.maillage.elements[i_element].longueur_element)
        )
        return tau

    def _calculer_matrice_transfert_element(self, i_element: int) -> NDArray:
        """
        Calcule la matrice tranfert de l'élément i_element

        [[N1], [s1]] = T i_element * [[N0], [s0]]
        """
        K = self._calculer_K(i_element)
        L = self.maillage.elements[i_element].longueur_element
        ES = self.maillage.elements[i_element].rigidite_es
        # Matrice de transfert de l'élément: T_barre(L/2) * T_appui * T_barre(L/2)
        T_barre = np.array([[1, 0], [-L / (2 * ES), 1]], dtype=float)
        T_appui = np.array([[1, -K], [0, 1]], dtype=float)
        return T_barre @ T_appui @ T_barre

    def _calculer_matrice_transfert_micropieu(self) -> NDArray:
        """
        Calcule la matrice transfert du micropieu

        [[N(z=L)], [s(z=L)]] = T * [[N(z=0)], [s(z=0)]]
        """

        T = np.eye(2, dtype=float)
        for i in range(len(self.maillage.elements)):
            T = self._calculer_matrice_transfert_element(i) @ T
        return T

    def _calculer_vecteur_suivant(self, n_origine: float, s_origine: float, i_element: int) -> tuple[float, float]:
        """
        Calcule (n, s) en extrémité d'un élément connaissant (n, s) à son origine
        """
        vecteur_origine = np.array([n_origine, s_origine], dtype=float)
        vecteur_suivant = self._calculer_matrice_transfert_element(i_element) @ vecteur_origine
        n_extremite, s_extremite = vecteur_suivant
        return n_extremite, s_extremite

    def _calculer_proche_en_proche(self, effort_en_tete: float, deplacement_en_tete: float) -> list[ResultatElement]:
        """
        Calcule de proche en proche depuis l'origine - complète resultat_lineaire
        """
        resultat_lineaire: list[ResultatElement] = []

        effort_en_tete = _float_finite(effort_en_tete, name="effort_en_tete")
        deplacement_en_tete = _float_finite(deplacement_en_tete, name="deplacement_en_tete")
        n0, s0 = effort_en_tete, deplacement_en_tete

        for i in range(len(self.maillage.elements)):
            z0 = self.maillage.elements[i].z0
            eps0 = n0 / self.maillage.elements[i].rigidite_es
            tau0 = self._calculer_tau(deplacement=s0, i_element=i)

            n1, s1 = self._calculer_vecteur_suivant(n_origine=n0, s_origine=s0, i_element=i)
            z1 = self.maillage.elements[i].z1
            eps1 = n1 / self.maillage.elements[i].rigidite_es
            tau1 = self._calculer_tau(deplacement=s1, i_element=i)

            resultat_element = ResultatElement(z0, z1, n0, n1, s0, s1, eps0, eps1, tau0, tau1)
            resultat_lineaire.append(resultat_element)
            n0, s0 = n1, s1
        return resultat_lineaire

    def resoudre_deplacement_impose(self, deplacement_en_tete: float) -> list[ResultatElement]:
        deplacement_en_tete = _float_finite(deplacement_en_tete, name="deplacement_en_tete")

        (a, b), (_, _) = self._calculer_matrice_transfert_micropieu()
        # NL=0 -> a*N0+b*s0=0 -> N0=(-b/a)*so si a!=0
        if abs(a) < self.tolerance_division:
            raise ValueError("Système linéaire non stable")
        effort_en_tete = -(b / a) * deplacement_en_tete
        return self._calculer_proche_en_proche(effort_en_tete, deplacement_en_tete)

    def resoudre_effort_impose(self, effort_en_tete: float) -> list[ResultatElement]:
        effort_en_tete = _float_finite(effort_en_tete, name="effort_en_tete")
        (a, b), (_, _) = self._calculer_matrice_transfert_micropieu()
        # NL=0 -> a*N0+b*s0=0 -> s0=(-a/b)*No si b!=0
        if abs(b) < self.tolerance_division:
            raise ValueError("Système linéaire non stable")
        deplacement_en_tete = -(a / b) * effort_en_tete
        return self._calculer_proche_en_proche(effort_en_tete, deplacement_en_tete)

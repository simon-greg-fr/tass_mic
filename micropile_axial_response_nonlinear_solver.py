from micropile_axial_response_mesh import MaillageMicropieu
from micropile_axial_response_linear_solver import ResultatElement, SolveurLineaire, meme_element
from micropile_axial_response_tools import _float_positif, _tau_s_coeff_k_domaine, _coeff_n_max, _tau_domaine

"""
Brique de calcul non linéaire
-----------------------------

Méthode incrémentale: état i = ( état i-1 + incrément i )_stabilisé

Incrément:
* caractérisé par un incrément de déplacement en tête: ds
* calcul linéaire, mais itération sur les domaines jusqu'à stabilisation (pour un état donné)

Historique de chargement: liste des états

"""


class Etat:
    """
    Décrit un état:
    * N(z=0), s(z=0) résultant du calcul non linéaire
    * résultats par élément
    * domaine de la loi tau(s): 1, 2 ou 3 par élément
    * convergence / non convergence
    * nombre d'itérations (dernier incrément)
    """

    n_tete: float
    s_tete: float
    resultats_etat_nl: list[ResultatElement]
    domaine_loi_tau_s: list[int]
    convergence: bool
    nombre_iterations: int

    def __init__(
        self,
        resultats_etat_nl: list[ResultatElement],
        domaine_loi_tau_s: list[int],
        convergence: bool,
        nombre_iterations: int,
    ) -> None:
        if len(resultats_etat_nl) != len(domaine_loi_tau_s):
            raise ValueError("Listes resultat et domaine_k incohérentes")
        self.resultats_etat_nl = []
        self.domaine_loi_tau_s = []
        for i, res in enumerate(resultats_etat_nl):
            if type(res) is not ResultatElement:
                raise ValueError("Resultat invalide")
            self.resultats_etat_nl.append(res)
            if domaine_loi_tau_s[i] not in (1, 2, 3):
                raise ValueError("Domaine invalide")
            self.domaine_loi_tau_s.append(domaine_loi_tau_s[i])
        if type(convergence) is not bool:
            raise ValueError("convergence doit être un bool")
        if type(nombre_iterations) is not int or nombre_iterations < 0:
            raise ValueError("nombre_iterations doit être un entier positif")
        self.n_tete = self.resultats_etat_nl[0].N0
        self.s_tete = self.resultats_etat_nl[0].s0
        self.convergence = convergence
        self.nombre_iterations = nombre_iterations


def _calculer_coeff_k_domaine(domaine_loi_tau_s: list[int]) -> list[float]:
    coeff_k_domaine = []
    for domaine in domaine_loi_tau_s:
        coeff_k_domaine.append(_tau_s_coeff_k_domaine(domaine))
    return coeff_k_domaine


def _cumuler_resultats(resultats_1: list[ResultatElement], resultats_2: list[ResultatElement]) -> list[ResultatElement]:
    """
    Additionne les résultats de deux list[ResultatElement] comparables
    """
    if len(resultats_1) != len(resultats_2):
        raise ValueError("Résultats non cumulables")
    resultats_cumules = []
    for i in range(len(resultats_1)):
        meme_element(resultats_1[i], resultats_2[i])
        res = ResultatElement(
            resultats_1[i].z0,
            resultats_1[i].z1,
            resultats_1[i].N0 + resultats_2[i].N0,
            resultats_1[i].N1 + resultats_2[i].N1,
            resultats_1[i].s0 + resultats_2[i].s0,
            resultats_1[i].s1 + resultats_2[i].s1,
            resultats_1[i].eps0 + resultats_2[i].eps0,
            resultats_1[i].eps1 + resultats_2[i].eps1,
            resultats_1[i].tau0 + resultats_2[i].tau0,
            resultats_1[i].tau1 + resultats_2[i].tau1,
        )
        resultats_cumules.append(res)
    return resultats_cumules


def _tau_domaine_ajuste(
    domaine_old: int, tau: float, qs: float, tolerance: float = 0.0, descendre: bool = False
) -> int:
    tolerance = _float_positif(tolerance, name="tolerance", strictement=False)
    tolerance = max(0, min(tolerance, 0.03))  # min: 0, max: 3%
    domaine_new = _tau_domaine(tau, qs)
    domaine_new_inf = _tau_domaine(tau * (1 - tolerance), qs)
    domaine_new_sup = _tau_domaine(tau * (1 + tolerance), qs)
    if domaine_new > domaine_old:
        if domaine_new_inf > domaine_old:
            return domaine_new
    if descendre:
        if domaine_new < domaine_old:
            if domaine_new_sup < domaine_old:
                return domaine_new
    return domaine_old


class SolveurNonLineaire:
    maillage: MaillageMicropieu
    coeff_k_sollicitation: float
    nombre_increments: int
    nombre_maximal_increments: int
    nombre_maximal_iterations: int
    solution_non_lineaire: list[Etat]
    n_limite_max: float
    calcul_execute: bool

    def __init__(
        self,
        maillage: MaillageMicropieu,
        coeff_k_sollicitation: float,
        nombre_increments: int = 300,
        nombre_maximal_increments: int = 20000,
        nombre_maximal_iterations: int = 10,
    ) -> None:
        if type(maillage) is not MaillageMicropieu:
            raise ValueError("Maillage invalide")
        maillage.verifier_finalisation_maillage()
        self.maillage = maillage
        self.coeff_k_sollicitation = _float_positif(coeff_k_sollicitation, name="coeff_k_sollicitation")
        if type(nombre_increments) is not int or nombre_increments < 100:
            raise ValueError("nombre_increments doit être un entier >= 100")
        self.nombre_increments = nombre_increments
        if type(nombre_maximal_increments) is not int or nombre_maximal_increments < 500:
            raise ValueError("nombre_maximal_increments doit être un entier >= 500")
        self.nombre_maximal_increments = nombre_maximal_increments
        if type(nombre_maximal_iterations) is not int or nombre_maximal_iterations < 3:
            raise ValueError("nombre_maximal_iterations doit être un entier >= 3")
        self.nombre_maximal_iterations = nombre_maximal_iterations
        self.solution_non_lineaire = []
        self.n_limite_max = _coeff_n_max() * self.maillage.mp.n_max
        self.calcul_execute = False

    def _increment_deplacement(self) -> float:
        """
        Fixe l'incrément déplacement (ds > 0)
        Le calcul non linéaire est:
        - piloté en déplacement
        - mené jusqu'à un effort maximal self.n_limite_max
        Il n'est pas possible de déterminer a priori ds pour atteindre self.n_limite_max avec nombre_increments incréments
        -> ds est calculé en supposant le comportement purement linéaire
        -> au final on obtient au moins nombre_increments incréments
        """
        coeff_k_domaine = [_tau_s_coeff_k_domaine(1)] * len(self.maillage.elements)
        calcul_elastique = SolveurLineaire(self.maillage, self.coeff_k_sollicitation, coeff_k_domaine)
        calcul_n_limite = calcul_elastique.resoudre_effort_impose(self.n_limite_max)
        s_n_limite = calcul_n_limite[0].s0
        ds = _float_positif(s_n_limite / self.nombre_increments, name="ds")
        return ds

    def _construire_etat_0(self) -> None:
        domaine_loi_tau_s = [1] * len(self.maillage.elements)
        coeff_k_domaine = _calculer_coeff_k_domaine(domaine_loi_tau_s)
        calcul_0 = SolveurLineaire(self.maillage, self.coeff_k_sollicitation, coeff_k_domaine)
        resultats_0 = calcul_0.resoudre_deplacement_impose(0.0)
        etat_0 = Etat(resultats_0, domaine_loi_tau_s, True, 0)
        self.solution_non_lineaire.append(etat_0)

    def _calculer_etat_suivant(self, ds: float) -> None:
        """
        Calcule et stocke l'état non linéaire suivant pour un incrément de déplacement imposé `ds`.

        Principe :
        1. récupère le dernier état convergé stocké dans `self.solution_non_lineaire` ;
        2. calcule un incrément linéaire en conservant provisoirement les domaines de cet état ;
        3. cumule cet incrément avec l'état précédent pour obtenir un état provisoire ;
        4. recalcule les domaines de la loi tau(s) élément par élément à partir de `tau_moyen` ;
        5. si au moins un domaine change, recalcule l'incrément avec les nouveaux domaines ;
        6. répète jusqu'à stabilisation des domaines ou atteinte du nombre maximal d'itérations ;
        7. construit puis ajoute l'état obtenu à `self.solution_non_lineaire`.

        Remarques :
        - la méthode ne retourne rien : elle ajoute directement l'état calculé à l'historique ;
        - la convergence est ici définie par l'absence de changement de domaine entre deux itérations ;
        - en cas d'atteinte du nombre maximal d'itérations sans stabilisation, l'état est ajouté
        avec `convergence = False`.

        :param ds: incrément de déplacement imposé en tête, strictement positif
        :type ds: float
        """
        # Récupération de l'état précédent
        etat_precedent = self.solution_non_lineaire[-1]
        domaine_loi_tau_s = etat_precedent.domaine_loi_tau_s.copy()
        coeff_k_domaine = _calculer_coeff_k_domaine(domaine_loi_tau_s)
        # Calcul linéaire de l'incrément avec les domaines de l'état précédent
        calcul = SolveurLineaire(self.maillage, self.coeff_k_sollicitation, coeff_k_domaine)
        increment = calcul.resoudre_deplacement_impose(ds)
        # Cumul (résultats état précédent + incrément)
        etat_provisoire = _cumuler_resultats(etat_precedent.resultats_etat_nl, increment)
        # Recalcul des domaines
        changement, convergence = False, False
        iteration = 0
        while not convergence and iteration < self.nombre_maximal_iterations:
            for i in range(len(etat_provisoire)):
                tau_moyen = (etat_provisoire[i].tau0 + etat_provisoire[i].tau1) / 2
                qs = self.maillage.elements[i].frottement_qs
                domaine_old = domaine_loi_tau_s[i]
                domaine_new = _tau_domaine_ajuste(domaine_old, tau_moyen, qs)
                if domaine_new != domaine_old:
                    # print(
                    #     f"N = {self.solution_non_lineaire[-1].n_tete} - Element: {i} - Domaine: {domaine_old} -> {domaine_new} - tau_moyen: {tau_moyen} - qs: {qs}"
                    # )
                    domaine_loi_tau_s[i] = domaine_new
                    changement = True
            # Reprise calcul linéaire incrément avec nouveaux domaines
            if changement:
                coeff_k_domaine = _calculer_coeff_k_domaine(domaine_loi_tau_s)
                calcul = SolveurLineaire(self.maillage, self.coeff_k_sollicitation, coeff_k_domaine)
                increment = calcul.resoudre_deplacement_impose(ds)
                etat_provisoire = _cumuler_resultats(etat_precedent.resultats_etat_nl, increment)
                iteration += 1
                changement = False
            else:
                convergence = True
        etat_suivant = Etat(etat_provisoire, domaine_loi_tau_s, convergence, iteration)
        self.solution_non_lineaire.append(etat_suivant)

    def calculer(self) -> None:
        self.solution_non_lineaire = []
        self.calcul_execute = False
        # Calcul de l'incrément en déplacement
        increment_s = self._increment_deplacement()
        # Construction de l'état 0, stocké dans solution_non_lineaire: list[Etat]
        self._construire_etat_0()
        # Calcul des états de proche en proche par ajout increment_s
        nbr_incr = 0
        while self.solution_non_lineaire[-1].n_tete < self.n_limite_max:
            nbr_incr += 1
            if nbr_incr > self.nombre_maximal_increments:
                raise ValueError("Nombre maximal d'incréments dépassé")
            self._calculer_etat_suivant(increment_s)
            # Vérifie que l'état calculé a bien convergé
            if not self.solution_non_lineaire[-1].convergence:
                raise ValueError("Non convergence")
        self.calcul_execute = True
        # Vérification minimale de cohérence des résultats
        for etat in self.solution_non_lineaire:
            for element in etat.resultats_etat_nl:
                if element.tau0 < 0 or element.tau1 < 0 or element.s0 < 0 or element.s1 < 0:
                    raise ValueError("tau < 0 et/ou déplacement < 0 détecté, cas hors domaine usuel du modèle")

    def verifier_execution_calcul(self) -> None:
        if not self.calcul_execute:
            raise ValueError("Calcul non exécuté")

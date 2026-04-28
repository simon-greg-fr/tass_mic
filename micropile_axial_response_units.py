from dataclasses import dataclass

"""
Unités du solveur :
- longueur: m
- force: kN
- donc aire en m2, module en kPa et contrainte en kPa

Les données doivent être converties dans les unités du solveur.
Le solveur travaille dans son sytème d'unités.
Les résultats sont convertis dans les unités utilisateur, par exemple dans le fichier plot.
"""


@dataclass(frozen=True)
class SystemeUnites:
    """
    Du système d'unités utilisateur au système d'unité solveur
    """

    nom: str

    facteur_force_vers_solveur: float
    facteur_longueur_vers_solveur: float
    facteur_contrainte_cisaillement_vers_solveur: float
    facteur_contrainte_normale_vers_solveur: float
    facteur_deplacement_vers_solveur: float
    facteur_deformation_vers_solveur: float
    facteur_dimension_section_vers_solveur: float
    facteur_aire_section_vers_solveur: float
    facteur_module_vers_solveur: float
    facteur_raideur_axiale_vers_solveur: float

    unite_force: str
    unite_longueur: str
    unite_contrainte_cisaillement: str
    unite_contrainte_normale: str
    unite_deplacement: str
    unite_deformation: str
    unite_dimension_section: str
    unite_aire_section: str
    unite_module: str
    unite_raideur_axiale: str

    def __post_init__(self):
        if (
            self.facteur_force_vers_solveur == 0
            or self.facteur_longueur_vers_solveur == 0
            or self.facteur_contrainte_cisaillement_vers_solveur == 0
            or self.facteur_contrainte_normale_vers_solveur == 0
            or self.facteur_deplacement_vers_solveur == 0
            or self.facteur_deformation_vers_solveur == 0
            or self.facteur_dimension_section_vers_solveur == 0
            or self.facteur_aire_section_vers_solveur == 0
            or self.facteur_module_vers_solveur == 0
            or self.facteur_raideur_axiale_vers_solveur == 0
        ):
            raise ValueError("Au moins un facteur d'échelle nul")


kN_m_mm_cm2 = SystemeUnites(
    nom="kN_m",
    facteur_force_vers_solveur=1.0,
    facteur_longueur_vers_solveur=1.0,
    facteur_contrainte_cisaillement_vers_solveur=1.0,
    facteur_contrainte_normale_vers_solveur=1e3,
    facteur_deformation_vers_solveur=1e-3,
    facteur_deplacement_vers_solveur=1e-3,
    facteur_dimension_section_vers_solveur=1e-3,
    facteur_aire_section_vers_solveur=1e-4,
    facteur_module_vers_solveur=1e3,
    facteur_raideur_axiale_vers_solveur=1e3,
    unite_force="kN",
    unite_longueur="m",
    unite_contrainte_cisaillement="kPa",
    unite_contrainte_normale="MPa",
    unite_deplacement="mm",
    unite_deformation="‰",
    unite_dimension_section="mm",
    unite_aire_section="cm2",
    unite_module="MPa",
    unite_raideur_axiale="MN/m",
)

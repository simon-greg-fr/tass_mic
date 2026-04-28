from micropile_axial_response_nonlinear_solver import SolveurNonLineaire
from micropile_axial_response_units import SystemeUnites, kN_m_mm_cm2
from micropile_axial_response_tools import (
    donnees_script,
    _marge_rapport,
    _coeff_n_max,
    chemin_ressource,
    chemin_sortie_utilisateur,
)
from reportlab.platypus import (
    SimpleDocTemplate,
    Paragraph,
    Spacer,
    Table,
    TableStyle,
    Image,
    KeepTogether,
    Flowable,
    PageBreak,
)
from reportlab.lib import colors
from reportlab.lib.styles import getSampleStyleSheet, StyleSheet1
from typing import Callable
from micropile_axial_response_extract_plot import Courbe
import matplotlib.pyplot as plt
import micropile_axial_response_extract_plot as ex_plot


def _bordure_page(canvas, doc):
    lageur, hauteur = doc.pagesize
    marge = _marge_rapport() * 0.5
    canvas.setLineWidth(1)
    canvas.rect(
        marge,
        marge,
        lageur - 2 * marge,
        hauteur - 2 * marge,
    )


def _formatage_table_str(table: Table) -> None:
    table.hAlign = "LEFT"
    table.setStyle(
        TableStyle(
            [
                ("GRID", (0, 0), (-1, -1), 1, colors.black),
            ]
        )
    )


def _formatage_table_img(table: Table) -> None:
    table.setStyle(
        TableStyle(
            [
                ("VALIGN", (0, 0), (-1, -1), "TOP"),
                ("ALIGN", (0, 0), (-1, -1), "CENTER"),
            ]
        )
    )


def _figure_echelle(name: str, echelle: float) -> Image:
    """
    Charge une figure PNG depuis le dossier 'figures' et applique un facteur d'échelle.

    :param name: nom du fichier sans extension
    :param echelle: coefficient multiplicatif appliqué à la largeur et à la hauteur
    :raises FileNotFoundError: si la figure n'existe pas
    :return: image ReportLab redimensionnée
    """
    path = chemin_ressource("figures", f"{name}.png")
    if not path.is_file():
        raise FileNotFoundError(f"Figure manquante: {path}")
    img = Image(str(path))
    img.drawWidth = img.imageWidth * echelle
    img.drawHeight = img.imageHeight * echelle
    return img


def _table_figure_courbe_globale(
    titre: str,
    styles: StyleSheet1,
    elements: list[Flowable],
    calcul_nl: SolveurNonLineaire,
    nom_figure: str,
    nom_courbe: str,
    fonction_courbe: Callable[[SolveurNonLineaire, SystemeUnites], Courbe],
    echelle_figure: float,
    echelle_courbe: float,
    unites: SystemeUnites = kN_m_mm_cm2,
) -> None:
    """
    Ajoute au rapport un bloc composé d'une figure à gauche et d'une courbe globale à droite.

    La courbe est calculée à partir du solveur non linéaire, tracée puis insérée dans le rapport.
    """
    dossier_courbes = chemin_sortie_utilisateur("courbes")
    dossier_courbes.mkdir(exist_ok=True)
    texte = Paragraph(titre, styles["Heading2"])
    figure = _figure_echelle(nom_figure, echelle_figure)
    if fonction_courbe not in ex_plot.fonctions_globales:
        raise ValueError("Fonction incorrecte")
    courbe = fonction_courbe(calcul_nl, unites)
    ex_plot.tracer_courbe(
        courbes=[courbe],
        convention_geotechnique=False,
        name=nom_courbe,
        figsize=(6, 5),
        dossier_courbes=dossier_courbes,
    )
    courbe_png = Image(str(dossier_courbes / f"{nom_courbe}.png"))
    courbe_png.drawWidth = courbe_png.drawWidth * echelle_courbe
    courbe_png.drawHeight = courbe_png.drawHeight * echelle_courbe
    data = [
        [figure, courbe_png],
    ]
    table = Table(data)
    _formatage_table_img(table)
    bloc: list[Flowable] = [texte, table]
    elements.append(KeepTogether(bloc))


def _table_figure_courbe_etat(
    titre: str,
    styles: StyleSheet1,
    elements: list[Flowable],
    calcul_nl: SolveurNonLineaire,
    liste_id_etat: list[int],
    nom_figure: str,
    nom_courbe: str,
    fonction_courbe: Callable[[SolveurNonLineaire, int, SystemeUnites], Courbe],
    echelle_figure: float,
    echelle_courbe: float,
    unites: SystemeUnites = kN_m_mm_cm2,
) -> None:
    """
    Ajoute au rapport un bloc composé d'une figure à gauche et d'une ou plusieurs courbes d'état à droite.

    Des seuils peuvent être ajoutés automatiquement pour certaines courbes, notamment tau(z).
    """
    dossier_courbes = chemin_sortie_utilisateur("courbes")
    dossier_courbes.mkdir(exist_ok=True)
    texte = Paragraph(titre, styles["Heading2"])
    figure = _figure_echelle(nom_figure, echelle_figure)
    if fonction_courbe not in ex_plot.fonctions_etats:
        raise ValueError("Fonction incorrecte")
    courbes = []
    for id in liste_id_etat:
        courbes.append(fonction_courbe(calcul_nl, id, unites))
    if fonction_courbe in ex_plot.fonction_etat_speciale:
        seuil_0 = ex_plot.courbe_palier_tau_z(calcul_nl.maillage, palier=1, unites=unites)
        seuil_1 = ex_plot.courbe_palier_tau_z(calcul_nl.maillage, palier=2, unites=unites)
        seuils = [seuil_0, seuil_1]
    else:
        seuils = []
    ex_plot.tracer_courbe(
        courbes=courbes,
        seuils=seuils,
        convention_geotechnique=True,
        name=nom_courbe,
        figsize=(6, 5),
        dossier_courbes=dossier_courbes,
    )
    courbe_png = Image(str(dossier_courbes / f"{nom_courbe}.png"))
    courbe_png.drawWidth = courbe_png.drawWidth * echelle_courbe
    courbe_png.drawHeight = courbe_png.drawHeight * echelle_courbe
    data = [
        [figure, courbe_png],
    ]
    table = Table(data)
    _formatage_table_img(table)
    bloc: list[Flowable] = [texte, table]
    elements.append(KeepTogether(bloc))


def micropile_axial_response_report(
    calcul_nl: SolveurNonLineaire, unites: SystemeUnites = kN_m_mm_cm2, rapport_detaille: bool = True
) -> None:
    """
    Génère la note de calcul du micropieu au format PDF.

    Le rapport contient les données d'entrée, les paramètres de calcul,
    des courbes globales et des résultats détaillés pour plusieurs niveaux de charge (si rapport_detaille = True)

    :raises FileNotFoundError: si une figure requise est absente
    :raises PermissionError: si le PDF ne peut pas être écrit
    """
    ####################################################################
    # Vérifications et paramétrage
    ####################################################################
    calcul_nl.verifier_execution_calcul()
    N_lim = calcul_nl.n_limite_max  # en unités solveur
    plt.rcParams["font.family"] = "sans-serif"
    plt.rcParams["font.size"] = 8
    chemin_pdf = chemin_sortie_utilisateur(f"{donnees_script.nom_abrege}_{donnees_script.version}_rapport.pdf")
    rapport = SimpleDocTemplate(
        str(chemin_pdf),
        leftMargin=_marge_rapport(),
        rightMargin=_marge_rapport(),
        topMargin=_marge_rapport(),
        bottomMargin=_marge_rapport(),
    )
    elements = []
    styles = getSampleStyleSheet()
    ####################################################################
    # Données d'entrée
    ####################################################################
    elements.append(Paragraph(f"{donnees_script.nom} - v{donnees_script.version}", styles["Title"]))
    description = (
        "Ce programme est dédié à l'étude du comportement non linéaire d'un micropieu sous charge axiale, "
        "suivant la norme NF P 94-262 annexe L.3. Il permet la détermination des tassements et de la raideur axiale, "
        "ainsi que des efforts, déformations, contraintes et déplacements sur la longueur du micropieu,"
        "dans l'hypothèse des petites déformations et de petits déplacements."
    )
    elements.append(Paragraph(description, styles["Italic"]))
    elements.append(Spacer(0, 10))
    elements.append(Paragraph("Hypothèses", styles["Heading1"]))
    img_mp = _figure_echelle("MicroPieu", 0.09)
    img_sol = _figure_echelle("Sol", 0.09)
    img_arm = _figure_echelle("ArmaMic", 0.09)
    data = [
        ["Dimensions", "Sol", "Armature"],
        [img_mp, img_sol, img_arm],
    ]
    table = Table(data)
    elements.append(table)
    texte = Paragraph(
        f"L = {(calcul_nl.maillage.mp.longueur_micropieu / unites.facteur_longueur_vers_solveur):.2f} {unites.unite_longueur}<br/>"
        f"B = {(calcul_nl.maillage.mp.diametre_micropieu / unites.facteur_dimension_section_vers_solveur):.0f} {unites.unite_dimension_section}",
        styles["BodyText"],
    )
    elements.append(texte)
    elements.append(Spacer(0, 10))
    # Tableau sol
    data = [
        [
            "ID",
            f"z toit ({unites.unite_longueur})",
            "Type",
            f"EM ({unites.unite_module})",
            f"qs ({unites.unite_contrainte_cisaillement})",
        ],
    ]
    z_troncon = calcul_nl.maillage.mp.z_troncon_sol
    troncon = calcul_nl.maillage.mp.troncon_sol
    for i in range(len(troncon)):
        if troncon[i].type_sol:
            type = "fin"
        else:
            type = "granulaire"
        data.append(
            [
                str(i + 1),
                f"{z_troncon[i] / unites.facteur_longueur_vers_solveur:.2f}",
                type,
                f"{troncon[i].module_pressio / unites.facteur_module_vers_solveur:.1f}",
                f"{troncon[i].frottement_qs / unites.facteur_contrainte_cisaillement_vers_solveur:.1f}",
            ]
        )
    table = Table(data, colWidths=75)
    _formatage_table_str(table)
    elements.append(table)
    elements.append(Spacer(0, 10))
    # Tableau armature
    data = [
        [
            "ID",
            f"z toit ({unites.unite_longueur})",
            f"E ({unites.unite_module})",
            f"S ({unites.unite_aire_section})",
        ],
    ]
    z_troncon = calcul_nl.maillage.mp.z_troncon_armature
    troncon = calcul_nl.maillage.mp.troncon_armature
    for i in range(len(troncon)):
        data.append(
            [
                str(i + 1),
                f"{z_troncon[i] / unites.facteur_longueur_vers_solveur:.2f}",
                f"{troncon[i].module_elasticite / unites.facteur_module_vers_solveur:.0f}",
                f"{troncon[i].aire_section / unites.facteur_aire_section_vers_solveur:.2f}",
            ]
        )
    table = Table(data, colWidths=75)
    _formatage_table_str(table)
    elements.append(table)
    elements.append(Spacer(0, 10))
    ####################################################################
    # Paramètres de calcul
    ####################################################################
    texte1 = Paragraph("Paramètres de calcul", styles["Heading1"])
    texte2 = Paragraph(
        f"N max = Σqsi*hi = {(calcul_nl.maillage.mp.n_max / unites.facteur_force_vers_solveur):.1f} {unites.unite_force}",
        styles["BodyText"],
    )
    texte3 = Paragraph(
        f"Limite de validité de la méthode: N lim = {_coeff_n_max():.2f}*Nmax = {(N_lim / unites.facteur_force_vers_solveur):.1f} {unites.unite_force}",
        styles["BodyText"],
    )
    texte4 = Paragraph(
        f"Maillage: {len(calcul_nl.maillage.elements)} éléments",
        styles["BodyText"],
    )
    texte5 = Paragraph(
        f"Nombre d'incréments : {len(calcul_nl.solution_non_lineaire)}",
        styles["BodyText"],
    )
    bloc: list[Flowable] = [texte1, texte2, texte3, texte4, texte5]
    elements.append(KeepTogether(bloc))
    elements.append(Spacer(0, 10))
    ####################################################################
    # Déplacement et raideur
    ####################################################################
    elements.append(PageBreak())
    texte1 = Paragraph("Déplacement et raideur", styles["Heading1"])
    elements.append(texte1)

    _table_figure_courbe_globale(
        "Tassement en tête",
        styles,
        elements,
        calcul_nl,
        "N_s",
        "N_s",
        ex_plot.courbe_N_s,
        0.1,
        0.25,
        unites,
    )

    _table_figure_courbe_globale(
        "Raideur axiale en tête",
        styles,
        elements,
        calcul_nl,
        "K_N",
        "K_N",
        ex_plot.courbe_K_N,
        0.1,
        0.25,
        unites,
    )

    _table_figure_courbe_globale(
        "Appui rigide équivalent",
        styles,
        elements,
        calcul_nl,
        "z_eq_N",
        "z_eq_N",
        ex_plot.courbe_z_eq_N,
        0.1,
        0.25,
        unites,
    )
    ####################################################################
    # Résultats détaillés
    ####################################################################
    if rapport_detaille:
        elements.append(PageBreak())
        texte1 = Paragraph("Résultats détaillés", styles["Heading1"])
        texte2 = Paragraph("Les résultats sont donnés pour : ", styles["BodyText"])

        ratios_affiches = [0.25, 0.50, 0.75, 1.00]

        data = []
        for ratio in ratios_affiches:
            data.append(
                [
                    f"{ratio:.2f} N lim = ",
                    f"{(ratio * N_lim / unites.facteur_force_vers_solveur):.1f} {unites.unite_force}",
                ]
            )
        table = Table(data, colWidths=75)
        _formatage_table_str(table)

        space = Spacer(0, 10)

        bloc: list[Flowable] = [texte1, texte2, space, table, space]
        elements.append(KeepTogether(bloc))

        liste_id_etat = []
        for ratio in ratios_affiches:
            liste_id_etat.append(ex_plot.rechercher_etat(calcul_nl, ratio * N_lim))

        _table_figure_courbe_etat(
            "Effort normal",
            styles,
            elements,
            calcul_nl,
            liste_id_etat,
            "res_N_eps_sig",
            "N_z",
            ex_plot.courbe_N_z,
            0.1,
            0.25,
            unites,
        )

        _table_figure_courbe_etat(
            "Déformation axiale",
            styles,
            elements,
            calcul_nl,
            liste_id_etat,
            "res_N_eps_sig",
            "eps_z",
            ex_plot.courbe_eps_z,
            0.1,
            0.25,
            unites,
        )

        _table_figure_courbe_etat(
            "Contrainte normale",
            styles,
            elements,
            calcul_nl,
            liste_id_etat,
            "res_N_eps_sig",
            "sig_z",
            ex_plot.courbe_sigma_z,
            0.1,
            0.25,
            unites,
        )

        _table_figure_courbe_etat(
            "Déplacement axial",
            styles,
            elements,
            calcul_nl,
            liste_id_etat,
            "res_s",
            "s_z",
            ex_plot.courbe_s_z,
            0.1,
            0.25,
            unites,
        )

        _table_figure_courbe_etat(
            "Contraintes de cisaillement sol/micropieu",
            styles,
            elements,
            calcul_nl,
            liste_id_etat,
            "res_tau",
            "tau_z",
            ex_plot.courbe_tau_z,
            0.1,
            0.25,
            unites,
        )

    ####################################################################
    try:
        rapport.build(elements, onFirstPage=_bordure_page, onLaterPages=_bordure_page)
    except PermissionError as e:
        raise PermissionError("Impossible d'écrire le PDF : il est peut-être déjà ouvert") from e

import tkinter as tk
import os
from tkinter import ttk
from tkinter.scrolledtext import ScrolledText
from micropile_axial_response_tools import (
    donnees_script,
    _float_positif,
    _coeff_k_sollicitation,
    _nombre_increments,
    _nombre_maximal_iterations,
    chemin_ressource,
    chemin_sortie_utilisateur,
    aire_tube,
    copier_doc_vers_utilisateur,
)
from micropile_axial_response_units import SystemeUnites, kN_m_mm_cm2
from micropile_axial_response_data import MicroPieu, ArmaMic, Sol
from micropile_axial_response_mesh import MaillageMicropieu
from micropile_axial_response_nonlinear_solver import SolveurNonLineaire
from micropile_axial_response_report import micropile_axial_response_report
from micropile_axial_response_extract_plot import resultats_etat
from PIL import Image, ImageTk


class Application(tk.Tk):
    def __init__(self):
        super().__init__()
        self.unites: SystemeUnites = kN_m_mm_cm2
        # Création et configuration de la fenêtre
        self.title(f"{donnees_script.nom} - v{donnees_script.version}")
        _centrer_fenetre(self, 1100, 770)
        self.resizable(False, False)
        self.columnconfigure(0, weight=1)
        self.columnconfigure(1, weight=1)
        try:
            self.iconbitmap(chemin_ressource("figures", "MAR.ico"))
        except tk.TclError:
            print("Fichier MAR.ico non trouvé.")
        self.validation = False
        self._afficher_avertissement()
        if self.validation:
            # Création de la fenêtre
            self._creer_widgets()
        else:
            self.destroy()

    def _creer_widgets(self):
        ## Aménagement de la fenêtre
        frame_gauche = ttk.Frame(self)
        frame_droite = ttk.Frame(self)
        frame_gauche.grid(column=0, row=0, sticky="NW", pady=(20, 0))
        frame_droite.grid(column=1, row=0, sticky="NW")
        # Frame de gauche: schéma
        try:
            img = Image.open(chemin_ressource("figures", "GUI.png"))
            img = img.resize((int(1030 * 0.2), int(2341 * 0.2)))
            self.image = ImageTk.PhotoImage(img)
            schema = ttk.Label(frame_gauche, image=self.image)
            schema.grid(column=0, row=0, sticky="W")
        except (tk.TclError, FileNotFoundError) as e:
            print(f"Fichier GUI.png non trouvé: {e}")
        # Frame de droite: le reste
        frame_droite.columnconfigure(0, weight=1)
        frame_droite.rowconfigure(3, weight=1)
        frame_haut = ttk.Frame(frame_droite, padding=5)
        frame_milieu = ttk.Frame(frame_droite, padding=5)
        frame_boutons = ttk.Frame(frame_droite, padding=5)
        frame_informations = ttk.LabelFrame(frame_droite, text="Informations", borderwidth=1, padding=5)
        frame_haut.grid(column=0, row=0, padx=5, pady=5, sticky="W")
        frame_milieu.grid(column=0, row=1, padx=5, pady=5, sticky="W")
        frame_boutons.grid(column=0, row=2, padx=5, pady=5)
        frame_informations.grid(column=0, row=3, padx=5, pady=5, sticky="NSEW")
        frame_informations.columnconfigure(0, weight=1)
        frame_informations.rowconfigure(0, weight=1)
        # Frame haut
        frame_haut_gauche = ttk.Frame(frame_haut)
        frame_geometrie = ttk.LabelFrame(frame_haut_gauche, text="Géométrie du micropieu", borderwidth=1, padding=5)
        frame_parametres = ttk.LabelFrame(frame_haut_gauche, text="Paramètres de calcul", borderwidth=1, padding=5)
        frame_armature = ttk.LabelFrame(frame_haut, text="Caractéristiques de l'armature", borderwidth=1, padding=5)
        frame_sol = ttk.LabelFrame(frame_haut, text="Caractéristiques du sol", borderwidth=1, padding=5)
        frame_haut_gauche.grid(column=0, row=0, padx=5, pady=5, sticky="NW")
        frame_geometrie.grid(column=0, row=0, padx=5, pady=5, sticky="NW")
        frame_parametres.grid(column=0, row=1, padx=5, pady=5, sticky="NW")
        frame_armature.grid(column=1, row=0, padx=5, pady=5, sticky="NW", rowspan=2)
        frame_sol.grid(column=2, row=0, padx=5, pady=5, sticky="NW", rowspan=2)
        # Frame milieu
        frame_resultats = ttk.LabelFrame(frame_milieu, text="Résultats", borderwidth=1, padding=5)
        frame_legende = ttk.Frame(frame_milieu, borderwidth=1, padding=5)
        frame_resultats.grid(column=1, row=0, padx=5, pady=5, sticky="NW")
        frame_legende.grid(column=2, row=0, sticky="W")

        # Zone géométrie
        ttk.Label(frame_geometrie, text="L = ").grid(column=0, row=0, padx=5, pady=5, sticky="W")
        ttk.Label(frame_geometrie, text="B = ").grid(column=0, row=1, padx=5, pady=5, sticky="W")
        self.entree_L = ttk.Entry(frame_geometrie, width=6)
        self.entree_L.focus()
        self.entree_L.grid(column=1, row=0)
        self.entree_B = ttk.Entry(frame_geometrie, width=6)
        self.entree_B.grid(column=1, row=1)
        ttk.Label(frame_geometrie, text=self.unites.unite_longueur).grid(column=2, row=0, padx=5, pady=5, sticky="W")
        ttk.Label(frame_geometrie, text=self.unites.unite_dimension_section).grid(
            column=2, row=1, padx=5, pady=5, sticky="W"
        )

        # Zone paramètres
        ttk.Label(frame_parametres, text="Maillage: ").grid(column=0, row=0, padx=5, pady=5, sticky="W")
        self.box_maillage = ttk.Combobox(
            frame_parametres, values=["défaut", "fin", "très fin"], width=6, state="readonly"
        )
        self.box_maillage.grid(column=1, row=0, sticky="W")
        self.box_maillage.current(0)

        ttk.Label(frame_parametres, text="Note de calcul: ").grid(column=0, row=1, padx=5, pady=5, sticky="W")
        self.box_ndc = ttk.Combobox(
            frame_parametres, values=["aucune", "simplifiée", "complète"], width=10, state="readonly"
        )
        self.box_ndc.grid(column=1, row=1, sticky="W")
        self.box_ndc.current(0)

        # Zone armature
        frame_arma_module = ttk.Frame(frame_armature, padding=5)
        frame_arma_tube_courant = ttk.LabelFrame(frame_armature, text="Tube courant", padding=5)
        frame_arma_tube_renfort = ttk.LabelFrame(frame_armature, text="Tube renfort", padding=5)

        frame_arma_module.grid(column=0, row=0, padx=5, pady=5, sticky="NW")
        frame_arma_tube_courant.grid(column=0, row=1, padx=5, pady=5, sticky="NW")
        frame_arma_tube_renfort.grid(column=0, row=2, padx=5, pady=5, sticky="NW")

        ttk.Label(frame_arma_module, text="E = ").grid(column=0, row=0, padx=5, pady=5)
        self.entree_E = ttk.Entry(frame_arma_module, width=9)
        self.entree_E.insert(0, "210000")
        self.entree_E.config(state="disabled")
        self.entree_E.grid(column=1, row=0)
        ttk.Label(frame_arma_module, text=self.unites.unite_module).grid(column=2, row=0, padx=5, pady=5)

        self.bouton_calcul_aire_courant = ttk.Button(
            frame_arma_tube_courant, text="Calcul", command=lambda: self._calculer_aire_tube(self.entree_S_courant)
        )
        self.bouton_calcul_aire_courant.bind("<Return>", lambda event: self._calculer_aire_tube(self.entree_S_courant))
        self.bouton_calcul_aire_courant.grid(column=0, row=0)
        ttk.Label(frame_arma_tube_courant, text="S = ").grid(column=1, row=0, padx=5, pady=5)
        self.entree_S_courant = ttk.Entry(frame_arma_tube_courant, width=7)
        self.entree_S_courant.grid(column=2, row=0)
        ttk.Label(frame_arma_tube_courant, text=self.unites.unite_aire_section).grid(column=3, row=0, padx=5, pady=5)

        self.armature_option_renfort = tk.BooleanVar(value=False)
        self.check_armature_renfort = ttk.Checkbutton(
            frame_arma_tube_renfort,
            text="Activer renfort",
            variable=self.armature_option_renfort,
            command=self._actionner_armature_renfort,
        )
        self.check_armature_renfort.grid(column=0, row=0)
        ttk.Label(frame_arma_tube_renfort, text="Long. = ").grid(column=1, row=0, padx=5, pady=5, sticky="E")
        self.entree_L_renfort = ttk.Entry(frame_arma_tube_renfort, width=7)
        self.entree_L_renfort.grid(column=2, row=0, padx=5, pady=5)
        ttk.Label(frame_arma_tube_renfort, text=f"{self.unites.unite_longueur}").grid(
            column=3, row=0, padx=5, pady=5, sticky="W"
        )

        self.bouton_calcul_aire_renfort = ttk.Button(
            frame_arma_tube_renfort, text="Calcul", command=lambda: self._calculer_aire_tube(self.entree_S_renfort)
        )
        self.bouton_calcul_aire_renfort.bind("<Return>", lambda event: self._calculer_aire_tube(self.entree_S_renfort))
        self.bouton_calcul_aire_renfort.grid(column=0, row=1)
        ttk.Label(frame_arma_tube_renfort, text="S = ").grid(column=1, row=1, padx=5, pady=5, sticky="E")
        self.entree_S_renfort = ttk.Entry(frame_arma_tube_renfort, width=7)
        self.entree_S_renfort.grid(column=2, row=1)
        ttk.Label(frame_arma_tube_renfort, text=self.unites.unite_aire_section).grid(
            column=3, row=1, padx=5, pady=5, sticky="W"
        )
        self._actionner_armature_renfort()

        # Zone sol
        frame_sol_haut = ttk.Frame(frame_sol, padding=5)
        frame_sol_tableau = ttk.Frame(frame_sol)
        frame_sol_haut.grid(column=0, row=0, sticky="NW")
        frame_sol_tableau.grid(column=0, row=1, sticky="NW")

        ttk.Label(frame_sol_haut, text="Nombre de couches :").grid(column=0, row=0, sticky="NW")
        self.choix_nbre_couches_sol = ["1", "2", "3", "4", "5"]
        self.box_couches_sol = ttk.Combobox(
            frame_sol_haut, values=self.choix_nbre_couches_sol, width=3, state="readonly"
        )
        self.box_couches_sol.grid(column=1, row=0, sticky="NW")
        self.box_couches_sol.current(1)
        self.box_couches_sol.bind("<<ComboboxSelected>>", self._actionner_couches_sol)

        ttk.Label(frame_sol_tableau, text="ID").grid(column=0, row=0, padx=5, pady=5)
        ttk.Label(frame_sol_tableau, text=f"z toit ({self.unites.unite_longueur})").grid(
            column=1, row=0, padx=5, pady=5
        )
        ttk.Label(frame_sol_tableau, text="Type de sol").grid(column=2, row=0, padx=5, pady=5)
        ttk.Label(frame_sol_tableau, text=f"Em ({self.unites.unite_module})").grid(column=3, row=0, padx=5, pady=5)
        ttk.Label(frame_sol_tableau, text=f"qs ({self.unites.unite_contrainte_cisaillement})").grid(
            column=4, row=0, padx=5, pady=5
        )

        self.entree_z: list[ttk.Entry] = []
        self.box_sol: list[ttk.Combobox] = []
        self.entree_em: list[ttk.Entry] = []
        self.entree_qs: list[ttk.Entry] = []

        for i in range(1, 1 + len(self.choix_nbre_couches_sol)):
            ttk.Label(frame_sol_tableau, text=f"{i}").grid(column=0, row=i, padx=5, pady=5)
            self.entree_z.append(ttk.Entry(frame_sol_tableau, width=6))
            self.entree_z[-1].grid(column=1, row=i, padx=5, pady=5)
            self.box_sol.append(
                ttk.Combobox(frame_sol_tableau, values=["fin", "granulaire"], width=10, state="readonly")
            )
            self.box_sol[-1].grid(column=2, row=i, padx=5, pady=5)
            self.entree_em.append(ttk.Entry(frame_sol_tableau, width=6))
            self.entree_em[-1].grid(column=3, row=i, padx=5, pady=5)
            self.entree_qs.append(ttk.Entry(frame_sol_tableau, width=6))
            self.entree_qs[-1].grid(column=4, row=i, padx=5, pady=5)

        self.entree_z[0].insert(0, "0.00")
        self._actionner_couches_sol()

        # Zone résultats
        largeur = 13
        ttk.Label(frame_resultats, text=f"N ({self.unites.unite_force})", width=largeur).grid(
            column=0, row=0, padx=5, pady=5
        )
        ttk.Label(frame_resultats, text=f"s ({self.unites.unite_deplacement})", width=largeur).grid(
            column=1, row=0, padx=5, pady=5
        )
        ttk.Label(frame_resultats, text=f"K ({self.unites.unite_raideur_axiale})", width=largeur).grid(
            column=2, row=0, padx=5, pady=5
        )
        ttk.Label(frame_resultats, text=f"z eq ({self.unites.unite_longueur})", width=largeur).grid(
            column=3, row=0, padx=5, pady=5
        )
        ttk.Label(frame_resultats, text=f"Kapp ({self.unites.unite_raideur_axiale})", width=largeur).grid(
            column=4, row=0, padx=5, pady=5
        )
        self.sorties_n = []
        self.sorties_s = []
        self.sorties_k = []
        self.sorties_z = []
        self.sorties_kapp = []
        nbre_lignes = 4
        for i in range(1, nbre_lignes + 1):
            sortie = ttk.Label(frame_resultats, width=largeur)
            sortie.grid(column=0, row=i, padx=5, pady=5)
            self.sorties_n.append(sortie)
            sortie = ttk.Label(frame_resultats, width=largeur)
            sortie.grid(column=1, row=i, padx=5, pady=5)
            self.sorties_s.append(sortie)
            sortie = ttk.Label(frame_resultats, width=largeur)
            sortie.grid(column=2, row=i, padx=5, pady=5)
            self.sorties_k.append(sortie)
            sortie = ttk.Label(frame_resultats, width=largeur)
            sortie.grid(column=3, row=i, padx=5, pady=5)
            self.sorties_z.append(sortie)
            sortie = ttk.Label(frame_resultats, width=largeur)
            sortie.grid(column=4, row=i, padx=5, pady=5)
            self.sorties_kapp.append(sortie)

        # Légende résultats
        ttk.Label(frame_legende, text="N: effort en tête").grid(column=0, row=0, padx=5, pady=5, sticky="W")
        ttk.Label(frame_legende, text="s: tassement en tête").grid(column=0, row=1, padx=5, pady=5, sticky="W")
        ttk.Label(frame_legende, text="K: raideur axiale, K=N/s").grid(column=0, row=2, padx=5, pady=5, sticky="W")
        ttk.Label(frame_legende, text="z eq: position de l'appui équivalent").grid(
            column=0, row=3, padx=5, pady=5, sticky="W"
        )
        ttk.Label(frame_legende, text="Kapp: raideur de l'appui équivalent").grid(
            column=0, row=4, padx=5, pady=5, sticky="W"
        )

        # Zone boutons
        self.bouton_calcul = ttk.Button(
            frame_boutons, text="Lancer le calcul", padding=7, width=20, command=self._calcul_clicked
        )
        self.bouton_calcul.grid(column=0, row=0)
        self.bouton_calcul.bind("<Return>", self._calcul_clicked)

        self.bouton_dossier = ttk.Button(
            frame_boutons, text="Dossier résultats", padding=7, width=20, command=self._dossier_clicked
        )
        self.bouton_dossier.grid(column=1, row=0)
        self.bouton_dossier.bind("<Return>", self._dossier_clicked)

        self.bouton_doc = ttk.Button(
            frame_boutons, text="Documentation", padding=7, width=20, command=self._doc_clicked
        )
        self.bouton_doc.grid(column=2, row=0)
        self.bouton_doc.bind("<Return>", self._doc_clicked)

        # Zone informations
        self.zone_info = ScrolledText(
            frame_informations, height=12, wrap="word", relief="flat", borderwidth=1, state="disabled"
        )
        self.zone_info.configure(background=self.cget("background"), font=("Segoe UI", 9), padx=5, pady=5)
        self.zone_info.grid(column=0, row=0, sticky="NSEW")

        # Message à l'ouverture
        self._afficher_message(
            f"Programme {donnees_script.nom} version {donnees_script.version} ({donnees_script.date_version})."
        )
        self._afficher_message("--------------------------------------------------")
        self._afficher_message(
            "Calcul du tassement d'un micropieu (s) en fonction de l'effort axial (N) appliqué en tête (NF P 94-262 annexe L.3)."
        )
        self._afficher_message("Hypothèse des petites déformations / petits déplacements.")
        self._afficher_message("Le programme fournit, pour intégration dans un modèle élastique de calcul :")
        self._afficher_message("- la raideur axiale équivalente (K = N/s), calculée en tête de micropieu")
        self._afficher_message("- ou z_eq et Kapp")
        self._afficher_message(
            "Si dans le modèle de calcul élastique, les micropieux sont modélisés par leurs tubes (y compris renfort éventuel)"
        )
        self._afficher_message(
            "alors introduire un appui élastique de raideur Kapp à la profondeur z eq permet d'obtenir K en tête de micropieu."
        )
        self._afficher_message("Kapp = inf (infini) => appui rigide")

        # Copie de la documentation dans le dossier utilisateur
        try:
            copier_doc_vers_utilisateur()
        except (FileNotFoundError, OSError) as e:
            self._afficher_message(f"Erreur lors de la copie des fichiers doc : {e}")

    # Actions

    def _calcul_clicked(self, event=None):
        try:
            self._vider_messages()
            self.bouton_calcul.config(state="disabled")
            self.bouton_dossier.config(state="disabled")
            self.bouton_doc.config(state="disabled")
            self._supprimer_affichage_resultats()

            try:
                L = self._get_float(self.entree_L, name="L")
                B = self._get_float(self.entree_B, name="B")
                E = self._get_float(self.entree_E, name="E")
                S = self._get_float(self.entree_S_courant, name="S")
                if self.armature_option_renfort.get():
                    S_renf = self._get_float(self.entree_S_renfort, name="S renfort")
                    L_renf = self._get_float(self.entree_L_renfort, name="L renfort")

                self.entree_z_: list[float] = []
                self.box_sol_: list[bool] = []
                self.entree_em_: list[float] = []
                self.entree_qs_: list[float] = []

                for i in range(self._get_nombre_couches_sol(self.box_couches_sol)):
                    self.entree_z_.append(self._get_float(self.entree_z[i], name=f"z{i + 1}", strictement=False))
                    self.box_sol_.append(self._get_type_sol(self.box_sol[i], i + 1))
                    self.entree_em_.append(self._get_float(self.entree_em[i], name=f"em{i + 1}"))
                    self.entree_qs_.append(self._get_float(self.entree_qs[i], name=f"qs{i + 1}"))

                alpha_b = self._get_maillage(self.box_maillage)
                type_ndc = self._get_ndc(self.box_ndc)
            except (TypeError, ValueError) as e:
                self._afficher_message(f"Erreur de saisie: {e}")
                return
            # Limites spécifiques imposées à la GUI pour des paramètres dans le système d'unités kN_m_mm_cm2
            if not 1.5 <= L <= 35:
                self._afficher_message("Erreur de saisie: L doit être compris entre 1.5m et 35m")
                return
            if not 100 <= B <= 300:
                self._afficher_message("Erreur de saisie: B doit être compris entre 100 et 300mm")
                return
            if not 1e3 <= E <= 1e7:
                self._afficher_message("Erreur de saisie: E doit être compris entre 1E3 MPa et 1E7 MPa")
                return
            if not 1 <= S <= 1e3:
                self._afficher_message("Erreur de saisie: S doit être compris entre 1 cm2 et 1000 cm2")
                return
            if self.armature_option_renfort.get():
                if not 1 <= S_renf <= 1e3:
                    self._afficher_message("Erreur de saisie: S renfort doit être compris entre 1 cm2 et 1000 cm2")
                    return
                if not 0.5 <= L_renf <= L - 0.50:
                    self._afficher_message(
                        f"Erreur de saisie: L renfort doit être compris entre 0.5m et {(L - 0.5):.2f}m"
                    )
                    return
            # La classe MicroPieu vérifie z croissants et longueur minimale de tronçon de sol lors de l'ajout d'une couche de sol
            # On prévoit toutefois un contrôle ici, pour un message plus explicite
            for i in range(len(self.entree_z_) - 1):
                if self.entree_z_[i + 1] - self.entree_z_[i] < 0.5:
                    self._afficher_message(f"z toit {i + 2} - z toit {i + 1} doit être >= 0.5m")
                    return
                if self.entree_z_[i + 1] > L - 0.5:
                    self._afficher_message(f"z toit {i + 2} doit être <= {L - 0.5}m")
                    return
            if self.armature_option_renfort.get():
                for z in self.entree_z_:
                    distance_z_L_renf = abs(z - L_renf)
                    if 0 < distance_z_L_renf < 0.25:
                        self._afficher_message(
                            f"Avec les paramètres considérés, une maille mesure {distance_z_L_renf:.2f}m."
                        )
                        self._afficher_message(
                            "Le programme impose une maille minimale de 0.25m > ajuster légèrement la longueur du renfort et/ou le z des couches"
                        )
                        return

            for i, e in enumerate(self.entree_em_):
                if not 0.01 <= e <= 1000:
                    self._afficher_message(f"Erreur de saisie: Em{i + 1} doit être compris entre 0.01 et 1000MPa")
                    return
            for i, q in enumerate(self.entree_qs_):
                if not 0.01 <= q <= 1000:
                    self._afficher_message(f"Erreur de saisie: qs{i + 1} doit être compris entre 0.01 et 1000kPa")
                    return

            # Création du micropieu
            try:
                self._afficher_message("Lecture des données...")
                mp = MicroPieu(longueur_micropieu=L, diametre_micropieu=B, unites=self.unites)
                if self.armature_option_renfort.get():
                    arm_tete = ArmaMic(module_elasticite=E, aire_section=S + S_renf, unites=self.unites)
                    arm_courante = ArmaMic(module_elasticite=E, aire_section=S, unites=self.unites)
                    mp.ajouter_armature(armature=arm_tete, zdebut=0.0)
                    mp.ajouter_armature(armature=arm_courante, zdebut=L_renf)
                else:
                    arm = ArmaMic(module_elasticite=E, aire_section=S, unites=self.unites)
                    mp.ajouter_armature(armature=arm, zdebut=0.0)
                mp.finaliser_armature()
                for i in range(self._get_nombre_couches_sol(self.box_couches_sol)):
                    sol = Sol(
                        type_sol=self.box_sol_[i],
                        module_pressio=self.entree_em_[i],
                        frottement_qs=self.entree_qs_[i],
                        unites=self.unites,
                    )
                    mp.ajouter_sol(couche=sol, zdebut=self.entree_z_[i])
                mp.finaliser_sol()
                mp.finaliser_micropieu()
            except (TypeError, ValueError) as e:
                self._afficher_message(f"Erreur lors de la lecture des données: {e}")
                return

            # Maillage du micropieu
            try:
                self._afficher_message("Maillage...")
                maillage = MaillageMicropieu(
                    micropieu=mp, pas_souhaite=B, alpha_b=alpha_b, longueur_minimale_troncon_fusionne=0.25
                )
                maillage.construire()
                maillage.verifier_finalisation_maillage()
                self._afficher_message(f"{len(maillage.elements)} éléments")
            except (TypeError, ValueError) as e:
                self._afficher_message(f"Erreur lors du maillage: {e}")
                return

            # Calcul non linéaire
            try:
                self._afficher_message("Calcul en cours...")
                self.update_idletasks()
                calcul_nl = SolveurNonLineaire(
                    maillage=maillage,
                    coeff_k_sollicitation=_coeff_k_sollicitation("statique"),
                    nombre_increments=_nombre_increments(),
                    nombre_maximal_iterations=_nombre_maximal_iterations(),
                )
                calcul_nl.calculer()
                calcul_nl.verifier_execution_calcul()
                self._afficher_message(f"Calcul terminé: {len(calcul_nl.solution_non_lineaire)} états non linéaires")
            except (TypeError, ValueError) as e:
                self._afficher_message(f"Erreur lors du calcul non linéaire: {e}")
                return

            # Affichage des résultats dans l'interface
            try:
                for i in range(len(self.sorties_n)):
                    alpha_n = (i + 1) / len(self.sorties_n)
                    res = resultats_etat(calcul_nl, alpha_n, self.unites)
                    self.sorties_n[i].config(text=f"{res[0]:.0f}")
                    self.sorties_s[i].config(text=f"{res[1]:.1f}")
                    self.sorties_k[i].config(text=f"{res[2]:.2f}")
                    self.sorties_z[i].config(text=f"{res[3]:.2f}")
                    self.sorties_kapp[i].config(text=f"{res[4]:.2e}")

            except (TypeError, ValueError) as e:
                self._afficher_message(f"Erreur lors de l'affichage des résultats: {e}")
                return

            # Génération de la note de calcul
            try:
                self.update_idletasks()
                if type_ndc == 1:
                    self._afficher_message("Génération note de calcul...")
                    self.update_idletasks()
                    micropile_axial_response_report(calcul_nl=calcul_nl, unites=self.unites, rapport_detaille=False)
                    self._afficher_message("Note de calcul générée")
                elif type_ndc == 2:
                    self._afficher_message("Génération note de calcul...")
                    self.update_idletasks()
                    micropile_axial_response_report(calcul_nl=calcul_nl, unites=self.unites, rapport_detaille=True)
                    self._afficher_message("Note de calcul générée")
            except Exception as e:
                self._afficher_message(f"Erreur lors de la génération de la note de calcul: {e}")
                return
        finally:
            self.bouton_calcul.config(state="normal")
            self.bouton_dossier.config(state="normal")
            self.bouton_doc.config(state="normal")

    def _dossier_clicked(self, event=None) -> None:
        try:
            chemin = chemin_sortie_utilisateur()
            os.startfile(chemin)
        except (FileNotFoundError, OSError) as e:
            self._afficher_message(f"Impossible d'ouvrir le dossier résultats: {e}")

    def _doc_clicked(self, event=None) -> None:
        try:
            chemin = chemin_sortie_utilisateur("doc")
            os.startfile(chemin)
        except (FileNotFoundError, OSError) as e:
            self._afficher_message(f"Impossible d'ouvrir le dossier doc: {e}")

    def _get_float(self, entree: ttk.Entry, name: str, strictement: bool = True) -> float:
        txt = entree.get().strip().replace(",", ".")
        return _float_positif(txt, name, strictement)

    def _get_type_sol(self, box_sol: ttk.Combobox, id: int) -> bool:
        type_sol = box_sol.get()
        if type_sol == "fin":
            return True
        elif type_sol == "granulaire":
            return False
        else:
            raise ValueError(f"Type de sol de la couche {id} doit être fin ou granulaire")

    def _get_maillage(self, box_maillage: ttk.Combobox) -> float:
        """
        Renvoie alpha_b
        """
        maillage = box_maillage.get()
        if maillage == "défaut":
            return 0.5
        elif maillage == "fin":
            return 0.25
        elif maillage == "très fin":
            return 0.125
        else:
            raise ValueError("Maillage doit être défaut, fin ou très fin")

    def _get_nombre_couches_sol(self, box_couches_sol: ttk.Combobox) -> int:
        nbre = box_couches_sol.get()
        if nbre == "1":
            return 1
        elif nbre == "2":
            return 2
        elif nbre == "3":
            return 3
        elif nbre == "4":
            return 4
        elif nbre == "5":
            return 5
        else:
            raise ValueError("Le nombre de couches de sol doit être compris entre 1 et 5")

    def _get_ndc(self, box_ndc: ttk.Combobox) -> int:
        type_ndc = box_ndc.get()
        if type_ndc == "aucune":
            return 0
        elif type_ndc == "simplifiée":
            return 1
        elif type_ndc == "complète":
            return 2
        else:
            raise ValueError("Note de calcul doit être aucune, simplifiée ou complète")

    def _afficher_message(self, message: str) -> None:
        self.zone_info.configure(state="normal")
        self.zone_info.insert("end", f"{message}\n")
        self.zone_info.see("end")
        self.zone_info.configure(state="disabled")

    def _vider_messages(self) -> None:
        self.zone_info.configure(state="normal")
        self.zone_info.delete("1.0", "end")
        self.zone_info.configure(state="disabled")

    def _supprimer_affichage_resultats(self) -> None:
        for i in range(len(self.sorties_n)):
            self.sorties_n[i].config(text="")
            self.sorties_s[i].config(text="")
            self.sorties_k[i].config(text="")
            self.sorties_z[i].config(text="")
            self.sorties_kapp[i].config(text="")
        self.update_idletasks()

    def _afficher_avertissement(self):
        fenetre = tk.Toplevel(self)
        fenetre.title("Avertissement")
        _centrer_fenetre(fenetre, 660, 250)
        fenetre.resizable(False, False)
        fenetre.columnconfigure(0, weight=1)
        try:
            fenetre.iconbitmap(chemin_ressource("figures", "MAR.ico"))
        except tk.TclError:
            print("Fichier MAR.ico non trouvé.")

        # Bloque interaction avec la fenêtre principale
        fenetre.transient(self)
        fenetre.grab_set()

        frame_haut = ttk.Frame(fenetre, padding=5)
        frame_milieu = ttk.Frame(fenetre, padding=5)
        frame_bas = ttk.Frame(fenetre, padding=5)
        frame_haut.grid(column=0, row=0, padx=5, pady=5, sticky="EW")
        frame_milieu.grid(column=0, row=1, padx=5, pady=5, sticky="EW")
        frame_bas.grid(column=0, row=2, padx=5, pady=5)
        frame_haut.columnconfigure(0, weight=1)
        frame_milieu.columnconfigure(0, weight=1)
        frame_bas.columnconfigure(0, weight=1)
        frame_bas.columnconfigure(1, weight=1)

        description = (
            "Cet outil est dédié à l'étude du comportement non linéaire d'un micropieu sous charge axiale "
            "(NF P 94-262 annexe L.3).\nIl permet en particulier la détermination des tassements et de la raideur axiale."
        )
        avertissement = (
            "Cet outil est destiné à des utilisateurs professionnels du domaine du calcul des structures et de la géotechnique.\n"
            "Il appartient à l’utilisateur de vérifier l’adéquation de l’outil à son cas d’étude, ainsi que la cohérence des résultats.\n"
            "Cet outil est fourni gratuitement, sans aucune garantie de fiabilité ou de conformité à un usage particulier.\n"
            "L’auteur ne saurait être tenu responsable des conséquences directes ou indirectes résultant de son utilisation.\n"
            "L’utilisation de cet outil se fait sous la seule responsabilité de l’utilisateur. "
        )
        label_description = ttk.Label(frame_haut, text=description, wraplength=630)
        label_avertissement = ttk.Label(frame_milieu, text=avertissement, wraplength=630)
        label_description.grid(column=0, row=0, padx=5, pady=5, sticky="EW")
        label_avertissement.grid(column=0, row=1, padx=5, pady=5, sticky="EW")

        def _accepter():
            self.validation = True
            fenetre.destroy()

        def _refuser():
            self.validation = False
            fenetre.destroy()

        bouton_accepter = ttk.Button(frame_bas, text="Accepter", width=10, command=_accepter)
        bouton_accepter.grid(column=0, row=0)
        ttk.Button(frame_bas, text="Refuser", width=10, command=_refuser).grid(column=1, row=0)
        fenetre.protocol("WM_DELETE_WINDOW", _refuser)
        self.wait_window(fenetre)

    def _calculer_aire_tube(self, entree_S: ttk.Entry):
        fenetre = tk.Toplevel(self)
        fenetre.title("Calcul de l'aire d'un tube")
        _centrer_fenetre(fenetre, 350, 200)
        fenetre.resizable(False, False)
        fenetre.columnconfigure(0, weight=1)
        resultat: float | None = None
        try:
            fenetre.iconbitmap(chemin_ressource("figures", "MAR.ico"))
        except tk.TclError:
            print("Fichier MAR.ico non trouvé.")
        # Bloque interaction avec la fenêtre principale
        fenetre.transient(self)
        fenetre.grab_set()
        # Structure
        frame_haut = ttk.Frame(fenetre, padding=5)
        frame_boutons = ttk.Frame(fenetre, padding=5)
        frame_bas = ttk.Frame(fenetre)
        frame_haut.grid(column=0, row=0, padx=5, pady=5, sticky="NW")
        frame_boutons.grid(column=0, row=1, padx=5, pady=5, sticky="EW")
        frame_bas.grid(column=0, row=2, padx=5, pady=5, sticky="EW")
        frame_boutons.columnconfigure(0, weight=1)
        frame_boutons.columnconfigure(1, weight=1)
        # Remplissage
        ttk.Label(frame_haut, text="Diamètre extérieur = ").grid(column=0, row=0, padx=5, pady=5, sticky="E")
        ttk.Label(frame_haut, text="Epaisseur = ").grid(column=0, row=1, padx=5, pady=5, sticky="E")
        ttk.Label(frame_haut, text="Corrosion face extérieure = ").grid(column=0, row=2, padx=5, pady=5, sticky="E")
        entree_phi = ttk.Entry(frame_haut, width=6)
        entree_phi.focus()
        entree_phi.grid(column=1, row=0, sticky="W")
        entree_ep = ttk.Entry(frame_haut, width=6)
        entree_ep.grid(column=1, row=1, sticky="W")
        entree_cor = ttk.Entry(frame_haut, width=6)
        entree_cor.grid(column=1, row=2, sticky="W")
        ttk.Label(frame_haut, text=f"{self.unites.unite_dimension_section}").grid(
            column=2, row=0, padx=5, pady=5, sticky="W"
        )
        ttk.Label(frame_haut, text=f"{self.unites.unite_dimension_section}").grid(
            column=2, row=1, padx=5, pady=5, sticky="W"
        )
        ttk.Label(frame_haut, text=f"{self.unites.unite_dimension_section}").grid(
            column=2, row=2, padx=5, pady=5, sticky="W"
        )
        label_information = ttk.Label(frame_bas)
        label_information.grid(column=0, row=0, sticky="W")

        def _completer(event=None):
            try:
                phi = self._get_float(entree_phi, "Diamètre extérieur")
                ep = self._get_float(entree_ep, "Epaisseur")
                cor = self._get_float(entree_cor, "Corrosion face extérieure", False)
                nonlocal resultat
                resultat = _float_positif(
                    aire_tube(diametre_ext=phi, epaisseur=ep, corrosion_ext=cor, unites=self.unites),
                    name="aire_section",
                )
                fenetre.destroy()
            except (TypeError, ValueError) as e:
                label_information.config(text=f"{e}")

        def _annuler(event=None):
            fenetre.destroy()

        bouton_completer = ttk.Button(frame_boutons, text="Compléter", padding=5, width=10, command=_completer)
        bouton_completer.grid(column=0, row=0, sticky="E")
        bouton_completer.bind("<Return>", _completer)
        bouton_annuler = ttk.Button(frame_boutons, text="Annuler", padding=5, width=10, command=_annuler)
        bouton_annuler.grid(column=1, row=0, sticky="W")
        bouton_annuler.bind("<Return>", _annuler)
        fenetre.protocol("WM_DELETE_WINDOW", _annuler)
        self.wait_window(fenetre)
        if resultat is not None:
            entree_S.delete(0, "end")
            entree_S.insert(0, f"{resultat:.3f}")
            self.update_idletasks()

    def _actionner_armature_renfort(self):
        etat = "normal" if self.armature_option_renfort.get() else "disabled"
        for widget in [self.bouton_calcul_aire_renfort, self.entree_S_renfort, self.entree_L_renfort]:
            widget.configure(state=etat)

    def _actionner_couches_sol(self, event=None):
        for i in range(len(self.choix_nbre_couches_sol)):
            if i in range(self._get_nombre_couches_sol(self.box_couches_sol)):
                state = "normal"
                state_box = "readonly"
            else:
                state = "disabled"
                state_box = "disabled"
            self.entree_z[i].config(state=state)
            self.box_sol[i].config(state=state_box)
            self.entree_em[i].config(state=state)
            self.entree_qs[i].config(state=state)
        self.entree_z[0].config(state="disabled")


def _centrer_fenetre(fenetre: tk.Tk | tk.Toplevel, fenetre_largeur: int, fenetre_hauteur: int) -> None:
    fenetre.update_idletasks()
    ecran_largeur = fenetre.winfo_screenwidth()
    ecran_hauteur = fenetre.winfo_screenheight()
    marge_x = int((ecran_largeur - fenetre_largeur) / 2)
    marge_y = int((ecran_hauteur - fenetre_hauteur) / 2)
    if marge_x < 0 or marge_y < 0:
        raise ValueError(f"Résolution minimale: {fenetre_largeur}x{fenetre_hauteur}")
    fenetre.geometry(f"{fenetre_largeur}x{fenetre_hauteur}+{marge_x}+{marge_y}")


if __name__ == "__main__":
    app = Application()
    app.mainloop()

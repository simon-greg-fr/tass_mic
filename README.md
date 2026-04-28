# TASS MIC v1.0

Outil de calcul du comportement non linéaire d’un micropieu sous charge axiale  
(selon NF P 94-262 annexe L.3)

## Fonctionnalités
- Calcul du tassement en tête (s) en fonction de l’effort axial (N)
- Détermination de la raideur axiale équivalente (K = N/s)
- Représentation des courbes de N, s, eps, sig et tau sur la longueur du micropieu
- Calcul de z_eq et Kapp pour modélisation simplifiée (voir documentation)
- Génération d’une note de calcul (PDF)

## Hypothèses
- Petites déformations
- Petits déplacements
- Rigidité axiale du micropieu = rigidité du (des) tube(s) (coulis non participant)
- Comportement élastique linéaire du (des) tube(s)
- Modèle basé sur la loi τ(s) (méthode de Frank et Zhao)
- Absence de frottement négatif

## Utilisation
- Lancer l’exécutable
- Renseigner les paramètres géométriques, armature et sol
- Lancer le calcul
- Consulter les résultats et la note de calcul générée

## Avertissement
Cet outil est destiné à des utilisateurs avertis en calcul des structures et géotechnique.

Il appartient à l’utilisateur :
- de vérifier la cohérence des données d’entrée
- de valider les résultats obtenus
- de s’assurer de l’adéquation du modèle à son cas d’étude

Le logiciel est fourni gratuitement, sans garantie de fiabilité ou d’aptitude à un usage particulier.  
L’utilisation se fait sous la seule responsabilité de l’utilisateur.

## Licence
MIT License

## Contact
Pour signaler un bug ou proposer une amélioration :
- GitHub Issues 
# Trafic routier en Ille-et-Vilaine
 
Livrable : GiHub + Mail avec le fichier « trafic_35.geojson ». 
 
J’ai commencé par situer l’Ille-et-Vilaine avec Google, puis j’ai cherché les données sur data.gouv.fr et dans les catalogues des producteurs. Le GeoJSON rassemble 1 023 tronçons et 934 points de comptage, soit 5 343,7 km de lignes après union géométrique.
Pour Chargeviz, le trafic moyen journalier annuel (TMJA) aide à présélectionner des axes où implanter des bornes. Le débit de poids lourds permet d’affiner cette sélection pour la recharge des camions.
 
<img src="docs/carte-tmja.png" alt="Carte du TMJA en Ille-et-Vilaine, en véhicules par jour sur une échelle logarithmique" width="270">
 
# Sources et hypothèses
 
Je reprends le trafic moyen journalier annuel (TMJA) publié en véhicules par jour, deux sens cumulés. Les valeurs absentes restent ‘ null ’ et les estimations des producteurs sont signalées. Les géométries proviennent des trois producteurs. Le périmètre est celui du département dans IGN ADMIN EXPRESS COG 2025.
 
a) Département : 975 tronçons codés D ou C. Je garde l’année de référence (2022) et celle du dernier comptage, qui est plus ancienne pour 731 tronçons : https://data.ille-et-vilaine.fr/dataset/trafic-routier 

b) DIR Ouest :  48 tronçons nationaux et autoroutiers, dont 28 débits estimés. Sur ces axes, j’ai remplacé les tronçons A et N du Département par cette couche pour limiter les doubles comptes. Le cumul des sens est déduit de la carte et des codes de mesure. Pour plusieurs valeurs identiques, le WFS indique 2025 et la légende de la carte 2024. J’ai gardé le millésime du WFS : https://www.dir.ouest.developpement-durable.gouv.fr/les-donnees-trafic-a1636.html 

c) Rennes Métropole :  934 points. Je retiens par station le comptage admissible le plus récent entre 2022 et 2025, tous sens, avec un débit positif et au moins 0,9 semaine de mesure. Les points restent à l’emplacement du comptage. Les rattacher à des tronçons aurait demandé de vérifier, station par station, la section mesurée : https://data.rennesmetropole.fr/explore/dataset/comptages-routiers-station/information/ 

 
J’ai écarté les inventaires de compteurs, le trafic en temps réel et le plan de gestion d’incidents. Je cherchais des débits journaliers comparables et localisés.
 
# Schéma & Reproductibilité 
 
Chaque entité indique sa source, son identifiant, son type, son millésime et son débit. Les longueurs des tronçons sont calculées en Lambert‑93, projection métrique adaptée à la France métropolitaine. [Schéma et démarche détaillée](DEMARCHE.md)
 
Avec Python 3.12 et le GeoJSON livré dans le dossier parent :
 
```bash
python -m pip install -r requirements.txt
python construire.py
python tests/comparer.py ../trafic_35.geojson dist/trafic_35.geojson \
  --rapports controles/rapport.json dist/controle.json
```
 
Après installation, les entrées figées permettent une reconstruction hors ligne. Sur mon Mac, j’ai retrouvé les mêmes attributs et rapports, avec un écart maximal de 5,8 × 10⁻¹²°, sous la tolérance de 10⁻⁹°.
 
# Limites et quatre heures de plus
 
Les campagnes courtes peuvent refléter une période atypique. Les points rennais n’ajoutent aucun kilomètre et des tracés décalés peuvent gonfler le linéaire. Le Département et l’IGN sont sous Licence Ouverte 2.0, Rennes Métropole sous ODbL 1.0. Les droits du WFS de la DIR Ouest restent à confirmer.
 
Avec quatre heures, je contacterais l’Observatoire du trafic de la DIR Ouest à cette adresse mail : trafic.diro@developpement-durable.gouv.fr  pour confirmer le millésime, le cumul des sens et les droits de réutilisation du WFS. Je comparerais ensuite les tracés à un référentiel commun pour chiffrer les recouvrements et les kilomètres manquants. Lien carte et contact :  https://www.dir.ouest.developpement-durable.gouv.fr/IMG/pdf/carte_diro-tmja-2025_cle7b1974.pdf 
 
 
Temps réellement passé : 95 min (+ environ 3 min relecture et dernière modification Readme). Codex m’a aidée à rechercher les sources, à écrire le script et à préparer les contrôles. J’ai ensuite vérifié les sources, la reconstruction sur mon Mac depuis le terminal de Visual Studio Code.

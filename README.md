# Trafic routier en Ille-et-Vilaine

**1 023 tronçons, 934 points de comptage et 5 343,7 km de lignes après union géométrique.** Le trafic désigne le débit publié en véhicules par jour, deux sens cumulés, avec les poids lourds quand ils sont renseignés. Le GeoJSON est livré séparément.

## Sources et choix

- **[Département](https://data.ille-et-vilaine.fr/dataset/trafic-routier)** — 975 tronçons D/C. Le débit est référencé à 2022, mais 731 tronçons ont un dernier comptage antérieur. Les deux années sont conservées.
- **[DIR Ouest](https://www.dir.ouest.developpement-durable.gouv.fr/les-donnees-trafic-a1636.html)** — 48 tronçons A/N, dont 28 débits estimés. La couche WFS remplace les tronçons A/N du Département pour limiter les doubles comptes. Le WFS indique 2025 et la légende de la carte indique 2024 pour plusieurs mêmes valeurs. Le fichier garde le millésime WFS.
- **[Rennes Métropole](https://data.rennesmetropole.fr/explore/dataset/comptages-routiers-station/information/)** — La campagne éligible la plus récente entre 2022 et 2025 par station, avec au moins 0,9 semaine et un débit positif tous sens. Les points complètent la couverture locale sans ajouter de kilomètres.

Écartés du calcul du trafic : inventaires de stations seuls, état du trafic en direct et plan de gestion d’incidents. Le fichier national 2024 du réseau concédé n’a aucun tronçon dans le 35. L’export GéoBretagne du Département est un sous-ensemble.

## Reproduction

Avec Python 3.12 dans un environnement virtuel :

```bash
python -m pip install -r requirements.txt
python construire.py
```

Le script produit `dist/trafic_35.geojson` et le rapport de contrôle. Les exports compressés permettent une reconstruction hors ligne après installation. L’option `--download` relit les sources publiques. [Schéma, contrôles et étapes assistées par LLM](DEMARCHE.md).

L’empreinte SHA‑256 identifie le fichier livré. Les derniers chiffres des coordonnées peuvent varier entre plateformes. Pour comparer une reconstruction au GeoJSON livré, avec les attributs et rapports identiques et une tolérance de 10⁻⁹ degré sur les coordonnées :

```bash
python tests/comparer.py ../trafic_35.geojson dist/trafic_35.geojson \
  --rapports controles/rapport.json dist/controle.json
```

## Limites et quatre heures de plus

Les comptages courts et les estimations ont une fiabilité variable. Le linéaire couvre les géométries publiées dans la limite IGN. Des tracés parallèles, des recouvrements proches et des voies sans données subsistent.

Avec quatre heures, je confirmerais d’abord le millésime DIR Ouest et demanderais au Département un export récent. Je comparerais ensuite les géométries à un référentiel routier unique, puis chiffrerais les manques par classe de route et vérifierais les axes à fort débit de poids lourds.

**Temps** — environ 10 min de préparation assistée par Codex, de 9 h 25 à 9 h 35 le 9 décembre 2026. Brouillon à réécrire à la main en indiquant le temps personnel réellement passé.

# Démarche, schéma et contrôles

## Recherche et priorisation

1. Recherche sur data.gouv.fr et dans les catalogues des producteurs. Le portail du Département expose une API CKAN. Les requêtes « trafic » et « comptage » ont permis de trouver ses données linéaires et son dictionnaire XLSX. Le catalogue GéoBretagne, interrogé via `GetCapabilities` WFS, a permis de repérer la couche de la DIR Ouest.
2. Priorité aux volumes de véhicules utilisables pour comparer des sites ou évaluer le passage de poids lourds. Les tronçons avec un débit publié couvrent les itinéraires structurants. Les points de Rennes Métropole ajoutent des mesures locales à l’emplacement du comptage.
3. Les données réunissent plusieurs producteurs et plusieurs années de référence. Pour le Département, la fiche XLSX définit `ANNEE_N` comme année de référence et `DERNANCPT` comme dernière année comptée. Les 290 entités de la couche départementale GéoBretagne portent un dernier comptage en 2022 et recoupent l’export départemental complet de 1 022 entités.
4. Le national 2019 a été examiné. Il inclut des tronçons sans débit et des mesures plus anciennes que la DIR Ouest. Le dernier export national trouvé pour 2024 porte sur le réseau concédé. Son contrôle spatial n’a renvoyé aucun tronçon dans le 35. Les PDF de la DIR apportent un contrôle visuel, tandis que le WFS fournit des géométries et des identifiants. Le plan de gestion du trafic sert à organiser des déviations et le trafic temps réel décrit l’état de la circulation.

## Transformation

- Le fichier départemental contient les routes D/C et des copies du réseau A/N. Les A/N sont prises dans la couche DIR Ouest, qui couvre les neuf codes d’axe A/N rencontrés dans l’export du Département. La couverture n’a pas été comparée mètre par mètre. Les suffixes départementaux sont conservés. Le quatrième composant de l’identifiant départemental vaut `3` pour les observations retenues, interprété à partir de la codification « somme des 2 sens » du dictionnaire. Le fichier contient une extension d’identifiant `.3.5`, conservée intégralement.
- Pour la DIR Ouest, toutes les lignes à TMJA positif dans le 35 sont retenues, y compris les portions de tronçons dont les points de repère commencent dans un autre département. Dans l’export étudié, le débit est attaché à la géométrie de côté D, avec des codes pour les deux sens dans la couche. Il est interprété comme un débit cumulé, d’après la carte, les codes de mesure et l’absence de valeurs dans le sens opposé. Les codes `M` et `E` sont interprétés comme « mesuré » et « estimé ». Le rapprochement manuel avec la carte montre une divergence de millésime. Le millésime 2025 est celui du WFS et aucune année de mesure n’est déduite. [Carte DIR Ouest](https://www.dir.ouest.developpement-durable.gouv.fr/IMG/pdf/carte_diro-tmja-2025_cle7b1974.pdf) · [Valeurs recoupées](controles/recoupement_diro.csv)
- À Rennes, le filtre privilégie des mesures récentes en années complètes. Le seuil de 0,9 semaine conserve les campagnes d’environ six jours et écarte les observations plus courtes ou sans durée. Il ne garantit pas une mesure représentative de l’année. Les mesures d’un seul sens et les valeurs nulles ou égales à zéro pour le trafic total sont écartées. Un point ancien valide peut être conservé si la campagne la plus récente est inéligible.
- Les lignes sont découpées sur le contour IGN ADMIN EXPRESS COG 2025 et les points testés dans ce contour. Les longueurs et l’union géométrique sont calculées en Lambert-93. Les morceaux inférieurs à un mètre sont écartés. La sortie est en WGS84 avec des coordonnées longitude, latitude. L’union enlève les superpositions géométriques exactes. Des chaussées parallèles ou des tracés décalés peuvent rester. À titre indicatif, environ 3,1 km du linéaire départemental sont à moins de 15 m d’un tronçon de la DIR Ouest, y compris aux croisements.

## Schéma de sortie

| Champ | Sens |
| --- | --- |
| `id`, `source`, `id_source` | Identifiant GeoJSON préfixé par la source et identifiant d’origine |
| `type_observation`, `route`, `libelle` | Tronçon ou point, code de route normalisé lorsqu’il existe, libellé d’origine si repris |
| `millesime_source`, `annee_derniere_mesure` | Année déclarée par la source, dernière année mesurée quand elle est identifiable |
| `tmja_veh_j`, `tmja_pl_j`, `part_pl_pct` | Débits publiés en véhicules et poids lourds par jour. Pourcentage recalculé quand le débit PL est exploitable |
| `sens`, `mode_tv`, `mode_pl` | Sens cumulés, statut mesuré ou estimé selon la source |
| `type_compteur`, `semaines_mesure`, `longueur_m` | Type de compteur départemental, durée à Rennes, longueur du tronçon dans le 35 |

`null` signifie que la valeur manque ou que le champ est sans objet. Parmi les points de Rennes, 235 ont un débit PL absent. Aucun débit n’est interpolé. Une mesure sur un tronçon et une mesure ponctuelle voisine peuvent décrire les mêmes véhicules. Elles sont conservées avec leur support et ne doivent pas être additionnées.

## Reproductibilité et provenance

Les URL, attributions et conditions connues sont réunies dans [sources.json](sources.json) et reprises dans le GeoJSON. Les quatre instantanés ont été récupérés le 9 décembre 2026. Le rapport donne les effectifs, exclusions, linéaires et empreintes des fichiers bruts. Le téléchargement direct a reproduit la même sortie le jour du test. Des horodatages dans les réponses WFS peuvent changer les empreintes des exports bruts sans modifier les entités. Le fichier final est ignoré par Git. Son empreinte figure dans [le contrôle de référence](controles/geojson.sha256).

La comparaison Linux et macOS arm64 rapportée pendant la vérification a trouvé les mêmes sources, identifiants, propriétés, structures de coordonnées et rapports, avec un écart maximal de 5,8 × 10⁻¹² degré. Le [comparateur](tests/comparer.py) vérifie les champs et le rapport à l'identique, et accepte un écart de coordonnées jusqu’à 10⁻⁹ degré par composante. Le GeoJSON d’origine est fourni séparément et sert de référence pour ce contrôle.

Département et IGN sont sous Licence Ouverte 2.0. Pour la DIR Ouest, la Licence Ouverte 2.0 est affichée sur son site et les capacités WFS ne précisent pas la licence de la couche. L’attribution est conservée et ce point reste à confirmer auprès du producteur avant une diffusion élargie. Les observations `source=rennes` et l’instantané rennais sont réutilisables sous [ODbL 1.0](https://opendatacommons.org/licenses/odbl/1-0/), avec attribution à Rennes Métropole. Cette composante est extractible en filtrant par source.

Codex a assisté la recherche, l’inspection des champs, le rapprochement de la carte DIR Ouest par OCR, l’écriture du script et le contrôle de sortie. Le CSV conserve les valeurs repérées sur la carte et rapprochées du WFS. Les règles de sélection sont dans le code. Aucune entité n’a été retouchée à la main. Le fichier livré a été ouvert avec GDAL et contrôlé pour les types de géométrie, l’unicité des identifiants, les débits, les longueurs et la présence dans le 35.

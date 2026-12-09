"""Construit un GeoJSON de trafic routier à partir des exports publics."""

import argparse
from collections import Counter
import gzip
import hashlib
import json
import math
from pathlib import Path
import re
from tempfile import NamedTemporaryFile
from time import sleep
from urllib.error import URLError
from urllib.request import urlopen

from pyproj import Transformer
from shapely import force_2d, make_valid, normalize, union_all
from shapely.geometry import MultiLineString, mapping, shape
from shapely.ops import transform
from shapely.prepared import prep

ROOT = Path(__file__).resolve().parent
SOURCES = json.loads((ROOT / "sources.json").read_text(encoding="utf-8"))
TO_METRES = Transformer.from_crs(4326, 2154, always_xy=True).transform
TO_WGS84 = Transformer.from_crs(2154, 4326, always_xy=True).transform
RENNES_YEARS = range(2022, 2026)
MIN_WEEKS = 0.9


def fetch(key):
    url = SOURCES[key]["url"]
    for attempt in range(3):
        try:
            with urlopen(url, timeout=60) as response:
                return response.read()
        except (URLError, TimeoutError) as error:
            status = getattr(error, "code", None)
            if attempt == 2 or (status is not None and status not in {429, 500, 502, 503, 504}):
                raise RuntimeError(f"Téléchargement impossible pour {key} ({url}) : {error}") from error
            sleep(attempt + 1)


def load_source(key, download):
    if download:
        raw = fetch(key)
    else:
        raw = gzip.decompress((ROOT / "inputs" / f"{key}.geojson.gz").read_bytes())
    collection = json.loads(raw)
    if collection["type"] != "FeatureCollection":
        raise ValueError(f"{key} : le serveur n'a pas fourni une FeatureCollection")
    features = collection["features"]
    if not features or collection.get("numberMatched", len(features)) != len(features):
        raise ValueError(f"{key} : export vide ou incomplet")
    return features, hashlib.sha256(raw).hexdigest()


def metric_geometry(feature, key):
    geom = force_2d(shape(feature["geometry"]))
    return transform(TO_METRES, geom) if SOURCES[key]["epsg"] == 4326 else geom


def line_parts(geom):
    if geom.is_empty:
        return
    if geom.geom_type == "LineString":
        if geom.length >= 1:
            yield geom
    elif geom.geom_type in {"GeometryCollection", "MultiLineString"}:
        for part in geom.geoms:
            yield from line_parts(part)


def clipped_line(feature, key, boundary, prepared):
    geom = metric_geometry(feature, key)
    if geom.geom_type not in {"LineString", "MultiLineString"}:
        raise ValueError(f"{key} : géométrie linéaire attendue")
    if not prepared.intersects(geom):
        return None
    clipped = geom if prepared.covers(geom) else boundary.intersection(geom)
    parts = list(line_parts(clipped))
    if not parts:
        return None
    return normalize(parts[0] if len(parts) == 1 else MultiLineString(parts))


def positive_number(value):
    return (
        isinstance(value, (int, float))
        and not isinstance(value, bool)
        and math.isfinite(value)
        and value > 0
    )


def road_name(value):
    match = re.fullmatch(r"([ADNC])0*(\d+)(.*)", value.strip().upper())
    if not match:
        raise ValueError(f"Code de route non reconnu {value!r}")
    prefix, number, suffix = match.groups()
    return f"{prefix}{number}{suffix}"


def observation(source, key, geom, road, vintage, traffic, trucks, audit, **details):
    if not isinstance(vintage, int) or not 1900 <= vintage <= 2100:
        raise ValueError(f"{source}/{key} : millésime incohérent")
    if trucks is not None and (
        not isinstance(trucks, (int, float))
        or not math.isfinite(trucks)
        or not 0 <= trucks <= traffic
    ):
        audit["pl_invalides_mis_a_null"] += 1
        trucks = None
    props = {
        "source": source,
        "id_source": key,
        "type_observation": "point" if geom.geom_type == "Point" else "troncon",
        "route": road,
        "millesime_source": vintage,
        "annee_derniere_mesure": None,
        "sens": "deux_sens",
        "tmja_veh_j": traffic,
        "tmja_pl_j": trucks,
        "part_pl_pct": round(100 * trucks / traffic, 2) if trucks is not None else None,
        "mode_tv": None,
        "mode_pl": None,
        "type_compteur": None,
        "semaines_mesure": None,
        "libelle": None,
        "longueur_m": round(geom.length, 2) if geom.geom_type != "Point" else None,
    }
    props.update(details)
    feature = {
        "type": "Feature",
        "id": f"{source}:{key}",
        "geometry": mapping(transform(TO_WGS84, geom)),
        "properties": props,
    }
    return feature, geom


def department_lines(features, boundary, prepared, audit):
    for feature in features:
        p = feature["properties"]
        key = p["IDENTIFIAN"]
        route = road_name(p["AXE"])
        # LA DR OUEST est prioriaire sur les axes A/N : je les écarte ici pour limiter les documents comptes 
        if route.startswith(("A", "N")):
            audit["axes_nationaux_reserves_a_diro"] += 1
            continue
        if key.split(".")[3:4] != ["3"] or not positive_number(p["MJATVTCJN"]):
            audit["trafic_ou_sens_non_retenu"] += 1
            continue
        geom = clipped_line(feature, "cd35", boundary, prepared)
        if geom is None:
            audit["hors_limite_ou_trop_court"] += 1
            continue
        yield observation(
            "cd35", key, geom, route, p["ANNEE_N"], p["MJATVTCJN"], p["MJAPLTCJN"],
            audit, annee_derniere_mesure=p["DERNANCPT"],
            libelle=p["LIBELLE"], type_compteur=p["TYPE_CPT"],
        )

def state_lines(features, boundary, prepared, audit):
    #Code E pour les débits estimés, M pour les débits mesurés
    modes = {"E": "estime", "M": "mesure"}
    for feature in features:
        p = feature["properties"]
        if not positive_number(p["tmja"]):
            audit["sans_tmja_positif"] += 1
            continue
        geom = clipped_line(feature, "diro", boundary, prepared)
        if geom is None:
            audit["hors_limite_ou_trop_court"] += 1
            continue
        route = road_name(p["route"])
        #Interprétation du débit comme un cummul des 2 sens et les codes de mesure. Hypothèse à confirmer auprès du producteur. 
        yield observation(
            "diro", p["segment"], geom, route, p["annee_tmja"], p["tmja"], p["pl"],
            audit, mode_tv=modes.get(p["source_tmja"]), mode_pl=modes.get(p["source_pl"]),
        )


def city_points(features, prepared, audit):
    stations = {}
    seen = set()
    for feature in features:
        p = feature["properties"]
        if p["sens"] != "Sens cumulés" or p["annee"] not in RENNES_YEARS:
            audit["hors_periode_ou_sens_non_cumule"] += 1
            continue
        #J'écarte les campagnes dont la durée est inférieur ou inconnue à 0.9 (environ 6 jours) pour limiter l'influence d'une journée atypique. 
        if not positive_number(p["nb_semaines"]) or p["nb_semaines"] < MIN_WEEKS:
            audit["campagne_trop_courte_ou_duree_inconnue"] += 1
            continue
        if not positive_number(p["tmja_tv"]) or not p["code_rm"] or not feature["geometry"]:
            audit["trafic_identifiant_ou_geometrie_manquants"] += 1
            continue
        geom = metric_geometry(feature, "rennes")
        if geom.geom_type != "Point" or not prepared.covers(geom):
            audit["geometrie_non_ponctuelle_ou_hors_limite"] += 1
            continue
        key = p["code_rm"]
        station_year = (key, p["annee"])
        if station_year in seen:
            raise ValueError(f"Rennes : plusieurs observations éligibles pour {station_year}")
        seen.add(station_year)
        # Je conserve la dernière observation pour chaque station, en supposant que les campagnes plus récentes sont plus fiables.
        if key not in stations or stations[key][0]["annee"] < p["annee"]:
            stations[key] = (p, geom)

    audit["observations_plus_anciennes"] = len(seen) - len(stations)
    for key, (p, geom) in stations.items():
        yield observation(
            "rennes", key, geom, None, p["annee"], p["tmja_tv"], p["tmja_pl"],
            audit, annee_derniere_mesure=p["annee"], semaines_mesure=p["nb_semaines"],
        )


def build(download):
    loaded = {key: load_source(key, download) for key in SOURCES}
    boundary_features, _ = loaded["limite"]
    if len(boundary_features) != 1 or boundary_features[0]["properties"]["code_insee"] != "35":
        raise ValueError("Limite IGN : département 35 attendu")
    boundary = make_valid(metric_geometry(boundary_features[0], "limite"))
    if boundary.geom_type not in {"Polygon", "MultiPolygon"} or boundary.is_empty:
        raise ValueError("Limite IGN : polygone départemental attendu")
    prepared = prep(boundary)

    audits = {key: Counter() for key in ("cd35", "diro", "rennes")}
    groups = {
        "cd35": list(department_lines(loaded["cd35"][0], boundary, prepared, audits["cd35"])),
        "diro": list(state_lines(loaded["diro"][0], boundary, prepared, audits["diro"])),
        "rennes": list(city_points(loaded["rennes"][0], prepared, audits["rennes"])),
    }
    if any(not items for items in groups.values()):
        raise ValueError("Au moins une source de trafic n'a fourni aucune observation")
    features = sorted((f for items in groups.values() for f, _ in items), key=lambda f: f["id"])
    if len({feature["id"] for feature in features}) != len(features):
        raise ValueError("Identifiants de sortie dupliqués")
    if any(not geom.is_valid for items in groups.values() for _, geom in items):
        raise ValueError("Géométrie de sortie invalide")

    lines = [geom for key in ("cd35", "diro") for _, geom in groups[key]]
    report = {
        "entites": len(features),
        "km_lineaires_bruts": round(sum(geom.length for geom in lines) / 1000, 3),
        #Je calcule l'union des lignes pour compter une seule fois les portions qui se superposent exactement. 2 tracés décalés du meme axe sont comptés 2 fois.
        "km_lineaires_union_geometrique": round(union_all(lines).length / 1000, 3),
        "sources": {},
    }
    for key, (rows, digest) in loaded.items():
        stats = {"entrees": len(rows), "sha256_entree": digest}
        if key in groups:
            items = groups[key]
            stats["sorties"] = len(items)
            stats["millesimes_source"] = dict(sorted(Counter(
                feature["properties"]["millesime_source"] for feature, _ in items
            ).items()))
            stats["km_lineaires_bruts"] = round(sum(geom.length for _, geom in items) / 1000, 3)
            stats["rejets_et_corrections"] = dict(audits[key])
        report["sources"][key] = stats
    collection = {
        "type": "FeatureCollection",
        "sources": {
            key: {k: v for k, v in src.items() if k != "epsg"}
            for key, src in SOURCES.items()
        },
        "features": features,
    }
    return collection, report


def write_json(path, data, *, indent=None):
    """Publie un fichier complet même si une sérialisation est interrompue."""
    path.parent.mkdir(parents=True, exist_ok=True)
    with NamedTemporaryFile(mode="w", encoding="utf-8", dir=path.parent, delete=False) as file:
        temporary = Path(file.name)
        try:
            separators = None if indent else (",", ":")
            json.dump(data, file, ensure_ascii=False, allow_nan=False, indent=indent, separators=separators)
            file.write("\n")
            file.close()
            temporary.replace(path)
        finally:
            temporary.unlink(missing_ok=True)


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--download", action="store_true", help="Relire les URL au lieu des instantanés")
    parser.add_argument("--output", type=Path, default=ROOT / "dist/trafic_35.geojson")
    parser.add_argument("--report", type=Path, default=ROOT / "dist/controle.json")
    args = parser.parse_args()
    if args.output.resolve() == args.report.resolve():
        parser.error("--output et --report doivent désigner deux fichiers distincts")
    collection, report = build(args.download)
    write_json(args.output, collection)
    write_json(args.report, report, indent=2)
    print(f'{report["entites"]} entités, {report["km_lineaires_union_geometrique"]:.3f} km de lignes')
    print(args.output)
    print(args.report)


if __name__ == "__main__":
    main()

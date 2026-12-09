"""Comparer un GeoJSON reconstruit au fichier livré, à 10⁻⁹ degré près."""

import argparse
import json
import math
from pathlib import Path

#j'accepte de petits écarts d'arrondi sur les coordonnées d'une machine à l'autre. Les attributs doivent etre identiques. Les rapports aussi, s'ils sont fournis
TOLERANCE = 1e-9
GEOMETRIES = {"Point", "LineString", "MultiLineString"}


def load_json(path):
    with path.open(encoding="utf-8") as file:
        return json.load(file)


def exact_fields(reference, rebuilt, context, *, except_field=None):
    """Ignore l'ordre des clés, mais distingue les types JSON."""
    left = {key: value for key, value in reference.items() if key != except_field}
    right = {key: value for key, value in rebuilt.items() if key != except_field}
    if json.dumps(left, sort_keys=True, allow_nan=False) != json.dumps(
        right, sort_keys=True, allow_nan=False
    ):
        raise ValueError(f"{context} : champs ou valeurs différents")


def by_id(collection, name):
    if collection.get("type") != "FeatureCollection":
        raise ValueError(f"{name} : FeatureCollection attendue")
    result = {}
    for feature in collection["features"]:
        identifier = feature["id"]
        if feature.get("type") != "Feature" or not isinstance(identifier, str) or not identifier:
            raise ValueError(f"{name} : entité ou identifiant invalide")
        if identifier in result:
            raise ValueError(f"{name} : identifiant dupliqué {identifier}")
        result[identifier] = feature
    return result


def coordinate_error(reference, rebuilt):
    if isinstance(reference, list) and isinstance(rebuilt, list):
        if not reference or len(reference) != len(rebuilt):
            raise ValueError("structure ou nombre de sommets différent")
        return max(coordinate_error(a, b) for a, b in zip(reference, rebuilt))
    if type(reference) not in (int, float) or type(rebuilt) not in (int, float):
        raise ValueError("coordonnée numérique attendue")
    if not math.isfinite(reference) or not math.isfinite(rebuilt):
        raise ValueError("coordonnée non finie")
    return abs(reference - rebuilt)


def compare(reference, rebuilt):
    reference_features = by_id(reference, "Référence")
    rebuilt_features = by_id(rebuilt, "Reconstruction")
    exact_fields(reference, rebuilt, "Collection et sources", except_field="features")
    if reference_features.keys() != rebuilt_features.keys():
        raise ValueError("Ensemble des identifiants différent")

    maximum = 0.0
    for identifier, original in reference_features.items():
        candidate = rebuilt_features[identifier]
        exact_fields(original, candidate, identifier, except_field="geometry")
        left, right = original["geometry"], candidate["geometry"]
        exact_fields(left, right, f"Géométrie de {identifier}", except_field="coordinates")
        if left["type"] not in GEOMETRIES:
            raise ValueError(f"{identifier} : type de géométrie inattendu")
        try:
            error = coordinate_error(left["coordinates"], right["coordinates"])
        except ValueError as exc:
            raise ValueError(f"{identifier} : {exc}") from exc
        if error > TOLERANCE:
            raise ValueError(f"{identifier} : écart de {error:.3g}° supérieur à {TOLERANCE:g}°")
        maximum = max(maximum, error)
    return len(reference_features), maximum


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("reference", type=Path, help="GeoJSON livré avec le dépôt")
    parser.add_argument("reconstruction", type=Path, help="GeoJSON produit par construire.py")
    parser.add_argument("--rapports", type=Path, nargs=2, metavar=("REFERENCE", "RECONSTRUIT"))
    args = parser.parse_args()
    try:
        count, maximum = compare(load_json(args.reference), load_json(args.reconstruction))
        if args.rapports:
            exact_fields(*(load_json(path) for path in args.rapports), "Rapport de contrôle")
    except (OSError, ValueError, KeyError, TypeError, AttributeError) as exc:
        parser.exit(1, f"Comparaison échouée : {exc}\n")

    print(f"Comparaison réussie : {count} entités, écart maximal {maximum:.3g}° "
          f"(tolérance {TOLERANCE:g}°).")
    if args.rapports:
        print("Rapports de contrôle identiques.")


if __name__ == "__main__":
    main()

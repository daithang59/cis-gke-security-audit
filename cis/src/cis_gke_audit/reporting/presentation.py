from itertools import chain


def items(evidence, key):
    value = evidence.get(key)
    return value if isinstance(value, list) else []


def diagnostics(evidence):
    return {
        "violations": [entry for entry in items(evidence, "violations") if isinstance(entry, str)],
        "review_items": [
            entry for entry in items(evidence, "review_items") if isinstance(entry, str)
        ],
        "collection_errors": [
            {
                "operation": entry.get("operation", ""),
                "category": entry.get("category", ""),
                "namespace": entry.get("namespace", ""),
            }
            for entry in items(evidence, "collection_errors")
            if isinstance(entry, dict)
        ],
    }


def resource_labels(evidence):
    labels = set()
    for item in chain.from_iterable(
        items(evidence, key)
        for key in ("workloads", "bindings", "observations", "inventory", "grants")
    ):
        if not isinstance(item, dict):
            continue
        resource = item.get("resource") or item.get("binding") or item
        if resource.get("kind") and resource.get("name"):
            labels.add(f"{resource['kind']}/{resource['name']}")
    labels.update(f"Repository/{key}" for key in (evidence.get("repositories") or {}))
    labels.update(f"ExternalSecret/{key}" for key in (evidence.get("external_secrets") or {}))
    labels.update(f"PVC/{item['pvc']}" for item in items(evidence, "volumes") if item.get("pvc"))
    return sorted(labels)

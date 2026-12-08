from cis_gke_audit.evaluation.findings import collection_errors, finding
from cis_gke_audit.normalizers.cloud_resources import DISK, kms_key

PD_CSI = "pd.csi.storage.gke.io"


def evaluate(snapshot, policy, timestamp):
    namespace = policy.environment.app_namespace
    context = policy.controls_context.storage
    database = policy.workloads.database
    expected_class = context.expected_storage_class
    approved_keys = {key for key in context.approved_kms_keys if kms_key(key) == key}
    operations = {"list CNPG Cluster", "list database PVC", "list Pod"}
    violations, reviews, observations = [], [], []
    if not approved_keys:
        reviews.append("No valid approved Cloud KMS keys are listed in the policy.")

    identity = database.cluster_name if database and database.namespace == namespace else None
    db = snapshot.databases.get(identity)
    claims = {
        name: claim
        for name, claim in snapshot.claims.items()
        if identity and claim["cluster"] == identity
    }
    used_classes = set()
    expected_claims = {
        name
        for item in snapshot.workloads
        if identity and item.cnpg_cluster == identity
        for name in item.claims
    }
    if db:
        expected_claims.update(db["claims"])
        used_classes.update(
            db[field] for field in ("storage_class", "wal_storage_class") if db[field]
        )
    if not db or not claims:
        reviews.append("No complete CNPG Cluster and PVC inventory was observed.")
    if expected_claims - claims.keys():
        reviews.append("One or more PVCs referenced by CNPG could not be matched.")

    for name, claim in sorted(claims.items()):
        if claim["class"]:
            used_classes.add(claim["class"])
        volume_name = claim["volume"]
        entry = {
            "pvc": name,
            "pvc_class": claim["class"],
            "phase": claim["phase"],
            "pv": volume_name,
        }
        observations.append(entry)
        if claim["phase"] != "Bound" or not volume_name:
            reviews.append(f"PVC {name} has no verified bound PV.")
            continue
        operations.add(f"get PV/{volume_name}")
        volume = snapshot.volumes.get(volume_name)
        if not volume:
            reviews.append(f"PV {volume_name} is unavailable.")
            continue
        if volume["class"]:
            used_classes.add(volume["class"])
        _evaluate_disk(
            snapshot,
            namespace,
            approved_keys,
            name,
            claim,
            volume,
            entry,
            operations,
            violations,
            reviews,
        )
    classes = {}
    for name in sorted(used_classes):
        operations.add(f"get StorageClass/{name}")
        sc = snapshot.storage_classes.get(name)
        classes[name] = sc
        if name != expected_class:
            violations.append(f"StorageClass {name} differs from expected class {expected_class}.")
        if sc is None:
            reviews.append(f"StorageClass {name} could not be verified.")
        elif (
            sc["driver"] != PD_CSI
            or not sc["key"]
            or kms_key(sc["key"]) != sc["key"]
            or approved_keys
            and sc["key"] not in approved_keys
        ):
            violations.append(f"StorageClass {name} lacks a valid approved PD CSI KMS key.")
    if not used_classes:
        reviews.append("No StorageClass was observed for PostgreSQL storage.")

    return finding(
        "5.9.1",
        namespace,
        timestamp,
        collection_errors(snapshot, operations, namespace),
        violations,
        reviews,
        {"database": identity, "storage_classes": classes, "volumes": observations},
        "All observed PostgreSQL Persistent Disks use the approved StorageClass and CMEK.",
    )


def _evaluate_disk(
    snapshot,
    namespace,
    approved_keys,
    name,
    claim,
    volume,
    entry,
    operations,
    violations,
    reviews,
):
    entry.update(volume)
    handle = volume["handle"]
    if (volume["claim_namespace"], volume["claim_name"], volume["claim_uid"]) != (
        namespace,
        name,
        claim["uid"],
    ):
        reviews.append(f"PV {claim['volume']} could not be matched to its expected PVC.")
        return
    if volume["class"] != claim["class"] or not volume["class"] or volume["driver"] != PD_CSI:
        violations.append(f"PV {claim['volume']} does not use its expected PD CSI StorageClass.")
    if not DISK.fullmatch(handle or ""):
        reviews.append(f"PV {claim['volume']} does not identify a supported Compute Disk.")
        return
    operations.add(f"GCP disk/{handle}")
    disk = snapshot.cloud.get(("disk", handle))
    if disk is None:
        reviews.append(f"Compute Disk for PV {claim['volume']} could not be verified.")
        return
    entry["disk_key"] = disk["key"]
    key = kms_key(disk["key"])
    sc = snapshot.storage_classes.get(volume["class"])
    if not key or approved_keys and key not in approved_keys or sc and key != kms_key(sc["key"]):
        violations.append(f"Compute Disk for PV {claim['volume']} lacks the expected CMEK.")

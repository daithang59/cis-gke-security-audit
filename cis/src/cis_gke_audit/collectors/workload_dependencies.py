from kubernetes.client.exceptions import ApiException


def collect_dependencies(
    snapshot, namespace, core, network, storage, custom, serialize, fetch, errors, failure, timeout
):
    def list_items(kind, method, **kwargs):
        return fetch(f"list {kind}", method, namespace=namespace, **kwargs)

    def custom_items(kind, group, plural):
        operation = f"list {kind}"
        token = ""
        try:
            while True:
                response = custom.list_namespaced_custom_object(
                    group,
                    "v1",
                    namespace,
                    plural,
                    limit=250,
                    _continue=token,
                    _request_timeout=timeout,
                )
                yield from response["items"]
                token = response.get("metadata", {}).get("continue")
                if not token:
                    break
        except errors as exc:
            snapshot.errors.append(failure(operation, exc, namespace))

    def read(kind, name, method):
        try:
            return method(name, _request_timeout=timeout)
        except errors as exc:
            if not isinstance(exc, ApiException) or exc.status != 404:
                snapshot.errors.append(failure(f"get {kind}/{name}", exc, namespace))
            return None

    for policy in list_items("NetworkPolicy", network.list_namespaced_network_policy):
        snapshot.network_policies.append({"name": policy.metadata.name, **serialize(policy.spec)})

    for item in custom_items("SecretStore", "external-secrets.io", "secretstores"):
        provider = item.get("spec", {}).get("provider", {}).get("gcpsm") or {}
        auth = provider.get("auth") or {}
        identity = auth.get("workloadIdentity") or {}
        snapshot.eso_stores[item["metadata"]["name"]] = {
            "project": provider.get("projectID"),
            "service_account": (identity.get("serviceAccountRef") or {}).get("name"),
            "cluster": identity.get("clusterName"),
            "location": identity.get("clusterLocation"),
            "cluster_project": identity.get("clusterProjectID"),
            "static_auth": bool(auth.get("secretRef")),
            "ready": _ready(item),
        }

    for item in custom_items("ExternalSecret", "external-secrets.io", "externalsecrets"):
        name = item["metadata"]["name"]
        spec = item.get("spec", {})
        store = spec.get("secretStoreRef", {})
        snapshot.external_secrets[name] = {
            "store": store.get("name"),
            "store_kind": store.get("kind", "SecretStore"),
            "target": spec.get("target", {}).get("name") or name,
            "remote_keys": sorted(
                {
                    key
                    for entry in spec.get("data", ())
                    if (key := (entry.get("remoteRef") or {}).get("key"))
                }
            ),
            "other_sources": bool(spec.get("dataFrom"))
            or any(entry.get("sourceRef") for entry in spec.get("data", ())),
            "ready": _ready(item),
            "refresh_time": item.get("status", {}).get("refreshTime"),
            "generation": item["metadata"].get("generation"),
        }

    for item in custom_items("CNPG Cluster", "postgresql.cnpg.io", "clusters"):
        spec = item.get("spec", {})
        initdb = spec.get("bootstrap", {}).get("initdb", {})
        snapshot.databases[item["metadata"]["name"]] = {
            "bootstrap_secret": (initdb.get("secret") or {}).get("name"),
            "storage_class": (spec.get("storage") or {}).get("storageClass"),
            "wal_storage_class": (spec.get("walStorage") or {}).get("storageClass"),
            "claims": item.get("status", {}).get("healthyPVC") or [],
        }

    cnpg_claims = {
        claim: cluster
        for cluster, database in snapshot.databases.items()
        for claim in database["claims"]
    }
    cnpg_claims.update(
        {
            claim: item.cnpg_cluster
            for item in snapshot.workloads
            if item.cnpg_cluster
            for claim in item.claims
        }
    )
    for claim in list_items("database PVC", core.list_namespaced_persistent_volume_claim):
        name = claim.metadata.name
        cluster = (claim.metadata.labels or {}).get("cnpg.io/cluster") or cnpg_claims.get(name)
        if not cluster:
            continue
        snapshot.claims[name] = {
            "cluster": cluster,
            "class": claim.spec.storage_class_name,
            "volume": claim.spec.volume_name,
            "phase": getattr(claim.status, "phase", None),
            "uid": claim.metadata.uid,
        }

    for name in sorted({claim["volume"] for claim in snapshot.claims.values() if claim["volume"]}):
        if volume := read("PV", name, core.read_persistent_volume):
            csi = volume.spec.csi
            claim = volume.spec.claim_ref
            snapshot.volumes[name] = {
                "class": volume.spec.storage_class_name,
                "driver": getattr(csi, "driver", None),
                "handle": getattr(csi, "volume_handle", None),
                "claim_name": getattr(claim, "name", None),
                "claim_namespace": getattr(claim, "namespace", None),
                "claim_uid": getattr(claim, "uid", None),
            }

    classes = {
        value
        for item in (*snapshot.claims.values(), *snapshot.volumes.values())
        if (value := item["class"])
    }
    classes.update(
        value
        for db in snapshot.databases.values()
        for field in ("storage_class", "wal_storage_class")
        if (value := db[field])
    )
    for name in sorted(classes):
        if storage_class := read("StorageClass", name, storage.read_storage_class):
            snapshot.storage_classes[name] = {
                "driver": storage_class.provisioner,
                "key": (storage_class.parameters or {}).get("disk-encryption-kms-key"),
            }


def _ready(item):
    ready = next(
        (
            entry
            for entry in item.get("status", {}).get("conditions", ())
            if entry.get("type") == "Ready"
        ),
        None,
    )
    if ready and ready.get("observedGeneration", item["metadata"].get("generation")) == (
        item["metadata"].get("generation")
    ):
        return ready.get("status")
    return None

from cis_gke_audit.evaluation.evidence import cloud_operations, fingerprint
from cis_gke_audit.evaluation.findings import WORKLOAD_OPERATIONS, collection_errors, finding
from cis_gke_audit.normalizers.workloads import token_policy, workload_index


def _file_secrets(item, container):
    return sorted(
        {secret for mount in container.mounts for secret in item.secret_volumes.get(mount, ())}
    )


def environment_variables(snapshot, policy, timestamp):
    namespace = policy.environment.app_namespace
    errors = collection_errors(snapshot, WORKLOAD_OPERATIONS, namespace)
    observations = []
    violations = []
    checked = 0
    for item in snapshot.workloads:
        for container in item.containers:
            if container.category == "ephemeral":
                continue
            checked += 1
            files = _file_secrets(item, container)
            if not (files or container.secret_env or container.sensitive_literals):
                continue
            observations.append(
                {
                    "kind": item.resource.kind,
                    "name": item.resource.name,
                    "container": container.name,
                    "category": container.category,
                    "secret_env": [
                        {"type": kind, "variable_or_prefix": name, "secret": secret}
                        for kind, name, secret in container.secret_env
                    ],
                    "mounted_secrets": files,
                    "lab_sensitive_literals": list(container.sensitive_literals),
                }
            )
            if container.secret_env or container.sensitive_literals:
                violations.append(f"{item.resource.kind}/{item.resource.name}/{container.name}")
    return finding(
        "4.4.1",
        namespace,
        timestamp,
        errors,
        violations,
        [] if checked else ["No workload containers were available for inspection."],
        {"containers_checked": checked, "observations": observations},
        "No Secret environment references or known sensitive literals were found.",
    )


def _consumers(snapshot, policy):
    configured = {
        (entry.namespace, entry.kind, entry.name): entry.expected_secret
        for entry in policy.workloads.application
        if entry.expected_secret
    }
    index = workload_index(snapshot.workloads)
    observed = {identity: {} for identity in configured}
    for item in snapshot.workloads:
        identity, _ = token_policy(item, index, policy)
        if identity in configured:
            observed[identity][f"{item.resource.kind}/{item.resource.name}"] = sorted(
                {
                    secret
                    for container in item.containers
                    if container.category != "ephemeral"
                    for secret in (
                        *_file_secrets(item, container),
                        *(ref[2] for ref in container.secret_env),
                    )
                }
            )
    return [
        {
            "workload": "/".join(identity),
            "expected_secret": secret,
            "references": observed[identity],
        }
        for identity, secret in sorted(configured.items())
    ]


def external_storage(snapshot, policy, timestamp):
    env = policy.environment
    context = policy.controls_context.eso
    namespace = env.app_namespace
    operations = (
        WORKLOAD_OPERATIONS
        | {
            "list SecretStore",
            "list ExternalSecret",
            "list CNPG Cluster",
            "list ServiceAccount",
            f"GCP cluster/{env.cluster_name}",
        }
        | cloud_operations(snapshot, "secret metadata")
    )
    errors = collection_errors(snapshot, operations, namespace)
    reviews, violations = [], []
    cluster = snapshot.cloud.get(("cluster", env.cluster_name))
    if cluster is None:
        reviews.append("GKE Workload Identity configuration is unavailable.")
    elif cluster["workload_pool"] != f"{env.project_id}.svc.id.goog":
        violations.append("GKE Workload Identity Federation is not configured for this project.")
    store_name = _scoped_name(context.expected_secret_store, namespace)
    store = snapshot.eso_stores.get(store_name)
    account = None
    if not store_name or not context.expected_gcp_service_account:
        reviews.append("Expected SecretStore and GCP service account must be specified.")
    elif not store:
        violations.append("The expected SecretStore is missing.")
    else:
        account = snapshot.account_identities.get(store["service_account"])
        if (
            (store["project"], store["cluster"], store["location"], account)
            != (
                env.project_id,
                env.cluster_name,
                env.location,
                context.expected_gcp_service_account,
            )
            or store["static_auth"]
            or store["cluster_project"] not in (None, env.project_id)
        ):
            violations.append("SecretStore or Workload Identity wiring differs from policy.")
        _check_ready("SecretStore", store["ready"], violations, reviews)

    syncs = {}
    remote_secrets = {}
    if not context.expected_external_secrets:
        reviews.append("Expected ExternalSecrets must be specified.")
    for expected in sorted(context.expected_external_secrets):
        name = _scoped_name(expected, namespace)
        sync = snapshot.external_secrets.get(name)
        if not name:
            reviews.append(f"ExternalSecret {expected} is outside the audit namespace.")
            continue
        if not sync:
            violations.append(f"ExternalSecret {name} is missing.")
            continue
        syncs[name] = sync
        if sync["store"] != store_name or sync["store_kind"] != "SecretStore":
            violations.append(f"ExternalSecret {name} points to a different SecretStore.")
        _check_ready(name, sync["ready"], violations, reviews)
        if not sync["refresh_time"]:
            reviews.append(f"ExternalSecret {name} has no reported sync time.")
        if sync["other_sources"] or not sync["remote_keys"]:
            reviews.append(f"ExternalSecret {name} has sources outside the supported data mapping.")
        for key in sync["remote_keys"]:
            metadata_key = ("secret metadata", key)
            value = snapshot.cloud.get(metadata_key)
            remote_secrets[key] = value
            if value is None:
                if metadata_key in snapshot.cloud and not any(
                    error["operation"] == f"GCP secret metadata/{key}" for error in errors
                ):
                    violations.append(f"Secret Manager metadata is missing for {key}.")
                else:
                    reviews.append(f"Secret Manager metadata is unverified for {key}.")

    consumers = _consumers(snapshot, policy)
    targets = {sync["target"] for sync in syncs.values()}
    if not consumers:
        reviews.append("Expected application Secret consumers must be specified.")
    for consumer in consumers:
        secret = consumer["expected_secret"]
        refs = consumer["references"]
        if secret not in targets:
            violations.append(f"{consumer['workload']} has no matching ExternalSecret target.")
        if not refs:
            reviews.append(f"{consumer['workload']} has no observed Pod or workload template.")
        elif any(secret not in secrets for secrets in refs.values()):
            violations.append(f"{consumer['workload']} does not consistently reference {secret}.")

    db = policy.workloads.database
    bootstrap = snapshot.databases.get(db.cluster_name, {}).get("bootstrap_secret") if db else None
    if not db:
        reviews.append("CNPG inventory is missing from the policy.")
    elif not bootstrap:
        reviews.append("The CNPG bootstrap Secret reference could not be verified.")
    elif bootstrap not in targets:
        violations.append("The CNPG bootstrap Secret has no matching ExternalSecret target.")

    # Sync timestamps and generated Pod names change during normal reconciliation.
    chain = fingerprint(
        {
            "target": [env.project_id, env.location, env.cluster_name, namespace],
            "store": store,
            "account": account,
            "bootstrap": bootstrap,
            "syncs": {
                name: {key: value for key, value in sync.items() if key != "refresh_time"}
                for name, sync in syncs.items()
            },
            "consumers": {item["workload"]: item["expected_secret"] for item in consumers},
        }
    )
    signoff = context.signoff
    if not signoff or signoff.chain_fingerprint != chain:
        reviews.append("ESO equivalence and least-privilege review await matching sign-off.")
        signoff = None
    elif signoff.result == "FAIL":
        violations.append("The reviewer rejected the ESO equivalence or access configuration.")
    return finding(
        "4.4.2",
        namespace,
        timestamp,
        errors,
        violations,
        reviews,
        {
            "workload_pool": cluster.get("workload_pool") if cluster else None,
            "store": store,
            "gcp_service_account": account,
            "external_secrets": syncs,
            "consumers": consumers,
            "cnpg_bootstrap_secret": bootstrap,
            "secret_manager_metadata": remote_secrets,
            "chain_fingerprint": chain,
            "signoff": signoff.model_dump() if signoff else None,
        },
        "The Secret Manager to ESO chain is verified and has reviewer sign-off.",
    )


def _check_ready(name, ready, violations, reviews):
    if ready == "False":
        violations.append(f"{name} reports Ready=False.")
    elif ready != "True":
        reviews.append(f"{name} has no current Ready=True condition.")


def _scoped_name(value, namespace):
    scope, _, name = (value or "").rpartition("/")
    return name if scope in ("", namespace) else None

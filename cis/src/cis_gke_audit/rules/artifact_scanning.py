from cis_gke_audit.collectors.gcp import SCANNING_APIS
from cis_gke_audit.evaluation.evidence import cloud_operations
from cis_gke_audit.evaluation.findings import WORKLOAD_OPERATIONS, collection_errors, finding
from cis_gke_audit.normalizers.cloud_resources import artifact_image, repository
from cis_gke_audit.rules.image_scope import image_observations


def evaluate(snapshot, policy, timestamp):
    namespace = policy.environment.app_namespace
    operations = WORKLOAD_OPERATIONS | cloud_operations(snapshot, "service", "repository", "image")
    errors = collection_errors(snapshot, operations, namespace)
    reviews, violations = [], []
    scope, observations = image_observations(snapshot, policy)
    included = [entry for entry in observations if not entry["excluded"]]
    repositories = {}
    verified_runtime = set()
    for entry in included:
        repo, artifact = entry["repository"], entry["artifact"]
        metadata = snapshot.cloud.get(("image", f"{repo}/{artifact}"))
        uri = metadata.get("uri") if metadata else None
        entry["digest_verified"] = bool(
            uri and repository(uri) == repo and artifact_image(uri, None) == artifact
        )
        if entry["running"] and entry["digest_verified"]:
            verified_runtime.add(_container_key(entry))

    for entry in included:
        if entry["digest_verified"]:
            continue
        if (
            entry["running"]
            or entry["digest_pinned"]
            or _container_key(entry) not in verified_runtime
        ):
            reviews.append(
                f"Digest unverified for {entry['kind']}/{entry['resource']}/{entry['container']}."
            )
    for workload in sorted(scope - {entry["workload"] for entry in observations}):
        reviews.append(f"No image observations for {workload}.")

    expected = repository(policy.controls_context.images.expected_repository)
    for repo in sorted({entry["repository"] for entry in included if entry["repository"]}):
        project = repo.split("/")[1]
        services = {
            service: (snapshot.cloud.get(("service", f"{project}/{service}")) or {}).get("state")
            for service in SCANNING_APIS
        }
        metadata = snapshot.cloud.get(("repository", repo))
        repositories[repo] = {"services": services, "repository": metadata}
        if expected and repo != expected:
            reviews.append(f"{repo} is outside the expected VLeague repository.")
        if "DISABLED" in services.values():
            violations.append(f"Required scanning API is disabled for {project}.")
        elif any(state != "ENABLED" for state in services.values()):
            reviews.append(f"Required API states are incomplete for {project}.")
        if not metadata:
            if "DISABLED" not in services.values():
                reviews.append(f"Artifact Registry metadata is unavailable for {repo}.")
        elif (
            metadata["scanning"] in {"SCANNING_DISABLED", "SCANNING_UNSUPPORTED"}
            or metadata["format"] != "DOCKER"
        ):
            violations.append(f"{repo} does not have Docker vulnerability scanning enabled.")
        elif metadata["scanning"] != "SCANNING_ACTIVE":
            reviews.append(f"Active vulnerability scanning has not been verified for {repo}.")

    na = None
    if observations and not included:
        na = "All observed images are excluded by the documented third-party scope."
    elif not observations:
        reviews.append("No in-scope images were observed.")
    return finding(
        "5.1.1",
        namespace,
        timestamp,
        errors,
        sorted(set(violations)),
        sorted(set(reviews)),
        {"images": observations, "repositories": repositories},
        "The Artifact Registry repositories used by in-scope images have active scanning.",
        not_applicable=na,
    )


def _container_key(entry):
    return entry["workload"], entry["category"], entry["container"], entry["image"]

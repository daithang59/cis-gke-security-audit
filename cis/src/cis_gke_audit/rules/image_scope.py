from cis_gke_audit.normalizers.cloud_resources import artifact_image, repository
from cis_gke_audit.normalizers.workloads import token_policy, workload_index


def image_observations(snapshot, policy):
    context = policy.controls_context.images
    scope = set(context.in_scope_workloads) or {
        f"{entry.namespace}/{entry.name}" for entry in policy.workloads.application
    }
    index = workload_index(snapshot.workloads)
    observations = []
    for workload in snapshot.workloads:
        (namespace, _, name), _ = token_policy(workload, index, policy)
        if f"{namespace}/{name}" not in scope and not workload.cnpg_cluster:
            continue
        for container in workload.containers:
            image = container.image
            excluded = any(
                image
                and (
                    image.startswith(prefix)
                    if prefix.endswith("/")
                    else image == prefix or image.startswith((prefix + ":", prefix + "@"))
                )
                for prefix in context.excluded_third_party_image_prefixes
            )
            observations.append(
                {
                    "workload": f"{namespace}/{name}",
                    "kind": workload.resource.kind,
                    "resource": workload.resource.name,
                    "container": container.name,
                    "category": container.category,
                    "image": image,
                    "repository": repository(image),
                    "excluded": excluded,
                    "artifact": artifact_image(image, container.image_id),
                    "running": workload.resource.kind == "Pod",
                    "digest_pinned": bool(image and "@sha256:" in image),
                }
            )
    return scope, observations

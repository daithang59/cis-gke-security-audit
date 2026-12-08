import json
from urllib.parse import quote, urlencode

from kubernetes.client.exceptions import ApiException

from cis_gke_audit.models import InventoryItem, Resource

CORE = "/api/v1"
APPS = "/apis/apps/v1"
BATCH = "/apis/batch/v1"
NETWORKING = "/apis/networking.k8s.io/v1"
INVENTORY_RESOURCES = (
    ("Pod", CORE, "pods"),
    ("ReplicationController", CORE, "replicationcontrollers"),
    ("Service", CORE, "services"),
    ("ConfigMap", CORE, "configmaps"),
    ("PersistentVolumeClaim", CORE, "persistentvolumeclaims"),
    ("ServiceAccount", CORE, "serviceaccounts"),
    ("ResourceQuota", CORE, "resourcequotas"),
    ("Deployment", APPS, "deployments"),
    ("ReplicaSet", APPS, "replicasets"),
    ("StatefulSet", APPS, "statefulsets"),
    ("DaemonSet", APPS, "daemonsets"),
    ("Job", BATCH, "jobs"),
    ("CronJob", BATCH, "cronjobs"),
    ("Ingress", NETWORKING, "ingresses"),
    ("NetworkPolicy", NETWORKING, "networkpolicies"),
    ("RoleBinding", "/apis/rbac.authorization.k8s.io/v1", "rolebindings"),
    ("IngressRoute", "/apis/traefik.io/v1alpha1", "ingressroutes"),
    ("Cluster", "/apis/postgresql.cnpg.io/v1", "clusters"),
)


def metadata_items(api, namespace, kind, base, plural, timeout):
    path = f"{base}/namespaces/{quote(namespace, safe='')}/{plural}"
    query = {"limit": 250}
    while True:
        headers = {"Accept": "application/json;as=PartialObjectMetadataList;g=meta.k8s.io;v=v1"}
        api.update_params_for_auth(headers, [], ["BearerToken"], path, "GET", None)
        response = api.rest_client.request(
            "GET",
            f"{api.configuration.host}{path}?{urlencode(query)}",
            headers=headers,
            _request_timeout=timeout,
        )
        if response.status != 200:
            if response.data is None:
                response.read()
            raise ApiException(status=response.status)
        data = response.data if response.data is not None else response.read()
        page = json.loads(data)
        if not isinstance(page, dict) or page.get("kind") != "PartialObjectMetadataList":
            raise ValueError("Expected Kubernetes metadata-only inventory")
        items = page["items"]
        if items is not None and not isinstance(items, list):
            raise ValueError("Expected a list of Kubernetes resource metadata")
        for item in items or ():
            metadata = item["metadata"]
            labels = metadata.get("labels") or {}
            owner = next(
                (ref for ref in metadata.get("ownerReferences") or () if ref.get("controller")), {}
            )
            yield InventoryItem(
                Resource(kind, namespace, metadata["name"], metadata.get("uid")),
                labels.get("app.kubernetes.io/part-of"),
                labels.get("cnpg.io/cluster"),
                owner.get("uid"),
            )
        token = (page.get("metadata") or {}).get("continue")
        if not token:
            return
        query["continue"] = token

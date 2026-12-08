from time import sleep
from urllib.parse import quote

import google.auth
from google.auth.exceptions import GoogleAuthError
from google.auth.transport.requests import AuthorizedSession
from requests.exceptions import RequestException

from cis_gke_audit.models import CollectionError
from cis_gke_audit.normalizers.cloud_resources import DISK
from cis_gke_audit.rules.image_scope import image_observations

SCANNING_APIS = ("artifactregistry.googleapis.com", "containerscanning.googleapis.com")


class GcpCollector:
    def __init__(self, snapshot, session=None):
        self.snapshot = snapshot
        self.session = session
        self.owns_session = session is None
        self.auth_failed = False

    def read(self, source, name, host, path, normalize, fields=None):
        key = source, name
        operation = f"GCP {source}/{name}"
        if key in self.snapshot.cloud:
            return self.snapshot.cloud[key]
        self.snapshot.cloud[key] = None
        try:
            if self.auth_failed:
                raise GoogleAuthError
            if self.session is None:
                credentials, _ = google.auth.default(
                    scopes=["https://www.googleapis.com/auth/cloud-platform"]
                )
                self.session = AuthorizedSession(credentials)
            url = f"https://{host}.googleapis.com/{path}"
            for attempt in range(3):
                response = self.session.get(
                    url,
                    timeout=(5, 20),
                    params={"fields": fields} if fields else None,
                    allow_redirects=False,
                )
                if response.status_code not in {429, 500, 502, 503, 504} or attempt == 2:
                    break
                retry_after = response.headers.get("Retry-After", "")
                delay = 2**attempt
                if retry_after.isdecimal():
                    delay = int(retry_after)
                    if delay > 10:
                        break
                sleep(delay)
            if response.status_code == 404:
                if source == "cluster":
                    self.snapshot.errors.append(CollectionError(operation, "HTTP 404"))
                return None
            if response.status_code != 200:
                self.snapshot.errors.append(
                    CollectionError(operation, f"HTTP {response.status_code}")
                )
                return None
            value = normalize(response.json())
        except GoogleAuthError:
            self.auth_failed = True
            self.snapshot.errors.append(CollectionError(operation, "ADC credential error"))
            return None
        except (RequestException, OSError, ValueError, KeyError, AttributeError, TypeError):
            self.snapshot.errors.append(CollectionError(operation, "connection or response error"))
            return None
        self.snapshot.cloud[key] = value
        return value

    def collect(self, target, policy):
        try:
            self.collect_cluster(target)
            self.collect_images(policy)
            self.collect_secrets(target, policy)
            self.collect_disks()
        finally:
            if self.owns_session and self.session is not None:
                self.session.close()

    def collect_cluster(self, target):
        path = "/".join(
            quote(part, safe="")
            for part in (
                "projects",
                target.project_id,
                "locations",
                target.location,
                "clusters",
                target.cluster_name,
            )
        )
        self.read(
            "cluster",
            target.cluster_name,
            "container",
            f"v1/{path}",
            _cluster_fields,
            "networkConfig(datapathProvider),networkPolicy,addonsConfig(networkPolicyConfig),"
            "workloadIdentityConfig(workloadPool)",
        )

    def collect_images(self, policy):
        _, observations = image_observations(self.snapshot, policy)
        for item in observations:
            repo = item["repository"]
            if not repo or item["excluded"]:
                continue
            project = repo.split("/")[1]
            for service in SCANNING_APIS:
                self.read(
                    "service",
                    f"{project}/{service}",
                    "serviceusage",
                    f"v1/projects/{project}/services/{service}",
                    lambda data: {"state": data["state"]},
                    "state",
                )
            artifact_api = self.snapshot.cloud.get(
                ("service", f"{project}/artifactregistry.googleapis.com")
            )
            if artifact_api and artifact_api["state"] == "DISABLED":
                continue
            self.read(
                "repository",
                repo,
                "artifactregistry",
                f"v1/{repo}",
                lambda data: {
                    "format": data.get("format"),
                    "scanning": data.get("vulnerabilityScanningConfig", {}).get("enablementState"),
                },
                "format,vulnerabilityScanningConfig(enablementState)",
            )
            if artifact := item["artifact"]:
                self.read(
                    "image",
                    f"{repo}/{artifact}",
                    "artifactregistry",
                    f"v1/{repo}/dockerImages/{quote(artifact, safe='')}",
                    lambda data: {"uri": data["uri"]},
                    "uri",
                )

    def collect_secrets(self, target, policy):
        context = policy.controls_context.eso
        store_name = (context.expected_secret_store or "").rsplit("/", 1)[-1]
        names = {entry.rsplit("/", 1)[-1] for entry in context.expected_external_secrets}
        store = self.snapshot.eso_stores.get(store_name)
        if not store or not names or store["project"] != target.project_id:
            return
        for name in sorted(names):
            external = self.snapshot.external_secrets.get(name, {})
            if external.get("store") != store_name:
                continue
            for key in external["remote_keys"]:
                project = quote(target.project_id, safe="")
                secret = quote(key, safe="")
                self.read(
                    "secret metadata",
                    key,
                    "secretmanager",
                    f"v1/projects/{project}/secrets/{secret}",
                    lambda data: {"name": data["name"]},
                    "name",
                )

    def collect_disks(self):
        for volume in self.snapshot.volumes.values():
            handle = volume["handle"]
            if DISK.fullmatch(handle or ""):
                self.read(
                    "disk",
                    handle,
                    "compute",
                    f"compute/v1/{handle}",
                    lambda data: {"key": (data.get("diskEncryptionKey") or {}).get("kmsKeyName")},
                    "diskEncryptionKey(kmsKeyName)",
                )


def _cluster_fields(data):
    return {
        "datapath": data.get("networkConfig", {}).get("datapathProvider"),
        "network_enabled": data.get("networkPolicy", {}).get("enabled", False),
        "provider": data.get("networkPolicy", {}).get("provider"),
        # Empty protobuf configuration omits false-valued fields.
        "addon_disabled": data.get("addonsConfig", {})
        .get("networkPolicyConfig", {})
        .get("disabled", False),
        "workload_pool": data.get("workloadIdentityConfig", {}).get("workloadPool"),
    }

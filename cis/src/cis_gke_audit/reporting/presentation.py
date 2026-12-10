from datetime import datetime, timedelta, timezone
from itertools import chain

from cis_gke_audit.models import STATUSES

VN_TZ = timezone(timedelta(hours=7))

REMEDIATION_HINTS = {
    "4.1.2": (
        "Thu hẹp quyền đọc Kubernetes Secret theo nguyên tắc đặc quyền tối thiểu và "
        "bổ sung xác nhận approved_grants cùng identity_review trong policy-context.yaml."
    ),
    "4.1.4": (
        "Gán ServiceAccount riêng cho từng workload ứng dụng (Wave 1) và không gán "
        "RoleBinding/ClusterRoleBinding cho ServiceAccount default."
    ),
    "4.1.5": (
        "Đặt automountServiceAccountToken: false cho các workload không cần gọi "
        "Kubernetes API (Wave 1); các ngoại lệ như CNPG cần xác nhận approved_api_access."
    ),
    "4.2.1": (
        "Kiểm thử dry-run rồi áp dụng nhãn Pod Security Admission "
        "(enforce=baseline, warn/audit=restricted) cho namespace đích (Wave 2)."
    ),
    "4.3.1": (
        "Bật GKE Dataplane V2 (ADVANCED_DATAPATH) hoặc NetworkPolicy enforcement "
        "tương thích trên cụm GKE Standard."
    ),
    "4.3.2": (
        "Áp dụng các NetworkPolicy cho phép luồng hợp lệ (allow) trước rồi bật "
        "default-deny hai chiều Ingress/Egress và lưu bằng chứng kiểm thử traffic (Wave 3)."
    ),
    "4.4.1": (
        "Loại bỏ secretKeyRef/secretRef khỏi biến môi trường và chuyển sang mount Secret "
        "dạng file chỉ đọc tại /run/secrets/vleague (Wave 1)."
    ),
    "4.4.2": (
        "Xác nhận đồng bộ SecretStore/ExternalSecret qua GKE Workload Identity và "
        "bổ sung chữ ký xác nhận signoff khớp chain_fingerprint trong policy-context.yaml."
    ),
    "4.6.3": (
        "Siết securityContext ở cấp Pod và container (runAsNonRoot, seccompProfile, "
        "allowPrivilegeEscalation: false, capabilities.drop: [ALL], readOnlyRootFilesystem) "
        "(Wave 2)."
    ),
    "4.6.4": (
        "Triển khai toàn bộ tài nguyên ứng dụng trong namespace chuyên biệt (vleague), "
        "giữ namespace default sạch và bổ sung xác nhận secret_inventory/governance."
    ),
    "5.1.1": (
        "Ghim image ứng dụng theo digest bất biến (@sha256:...) trên Artifact Registry "
        "đã bật Artifact Analysis (SCANNING_ACTIVE)."
    ),
    "5.9.1": (
        "Cấp phát Persistent Disk cho PostgreSQL qua StorageClass pd-cmek "
        "(pd.csi.storage.gke.io) gắn khóa Cloud KMS đã được phê duyệt."
    ),
}

SOURCE_LABELS = {
    "local": "Local CLI",
    "manual": "Manual Audit",
    "remote": "Remote CLI",
}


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


def status_class(status):
    if not status:
        return "UNKNOWN"
    text = str(status).strip().upper()
    if text == "N/A":
        return "NA"
    return "".join(ch for ch in text if ch.isalnum()) or "UNKNOWN"


def format_timestamp(value):
    if not value or not isinstance(value, str):
        return ""
    raw = value.strip()
    try:
        parsed = datetime.fromisoformat(raw.replace("Z", "+00:00"))
    except ValueError:
        return raw
    if parsed.tzinfo is None:
        return parsed.strftime("%Y-%m-%d %H:%M:%S")
    vn_time = parsed.astimezone(VN_TZ).strftime("%Y-%m-%d %H:%M:%S +07:00")
    utc_time = parsed.astimezone(timezone.utc).strftime("%H:%M:%S UTC")
    return f"{vn_time} ({utc_time})"


def remediation_hint(cis_id):
    return REMEDIATION_HINTS.get(str(cis_id), "")


def has_remote(rows, stage):
    return any(bool((row.get(stage) or {}).get("results", {}).get("remote")) for row in rows)


def milestone_summary(rows, stage):
    counts = {status: 0 for status in STATUSES}
    source = None
    for candidate in ("local", "manual", "remote"):
        if any((row.get(stage) or {}).get("results", {}).get(candidate) for row in rows):
            source = candidate
            break
    if source is not None:
        for row in rows:
            entry = (row.get(stage) or {}).get("results", {}).get(source)
            status = entry.get("status") if isinstance(entry, dict) else None
            if status in counts:
                counts[status] += 1
    return {
        "counts": counts,
        "has_data": source is not None,
        "source_label": SOURCE_LABELS.get(source, "Chưa có dữ liệu"),
    }

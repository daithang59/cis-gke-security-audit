import { writeFileSync } from "node:fs";
import { fileURLToPath } from "node:url";
import { execFileSync as __exec } from "node:child_process";
import { Diagram, frame, grid, icon, box, phantom, renderTree } from "drawio-ai-kit";
import { applyJetBrainsMono } from "./font_helper.mjs";

const d = new Diagram("pipeline");

// 1-to-1 horizontally aligned 5-row pipeline matching terraform/shared/{iam_wif,secrets,kms}.tf line-for-line:
//   4 custom least-privilege GCP SAs (sa-ci-builder, sa-cis-auditor, sa-eso-vleague, sa-gke-nodes)
//   + 1 Google-managed Compute Engine Service Agent (CMEK Encrypt/Decrypt on vleague-pd-cmek)
const colCallers = grid(
  "callers",
  null,
  "1. Chủ thể gọi (OIDC / GKE WIF / CSI — Không khóa tĩnh)",
  { cols: 1, gap: 16, pad: 14, stroke: "#1B3139" },
  [
    icon("id_gh_build", "github", "GitHub Actions\nbuild-push-vleague.yml (SHA 94a2bb7)"),
    icon("id_gh_audit", "github", "GitHub Actions (ubuntu-latest)\nremote-audit.yml (Read-Only Audit)"),
    icon("id_eso_ksa", "kubernetes", "K8s SA: vleague-eso-sa\nns: vleague (GKE Workload Identity)"),
    icon("id_nodes", "gcp_google_kubernetes_engine", "GKE Worker Nodes\nvleague-pool (GKE_METADATA)"),
    icon("id_csi", "kubernetes", "GKE PD CSI Driver\nStorageClass pd-cmek (CIS 5.9.1)"),
  ],
);

const colSAs = grid(
  "sa_grid",
  null,
  "2. Danh tính GCP Tách biệt (4 Custom SAs + 1 Service Agent)",
  { cols: 1, gap: 16, pad: 14, stroke: "#248814" },
  [
    icon("sa_builder", "gcp_workload_identity_pool", "sa-ci-builder\nChỉ roles/artifactregistry.writer"),
    icon("sa_auditor", "gcp_workload_identity_pool", "sa-cis-auditor\n5 Viewer + SM Viewer (4 secrets)"),
    icon("sa_eso", "gcp_identity_platform", "sa-eso-vleague\nsecretAccessor (đúng 4 secrets)"),
    icon("sa_nodes", "gcp_identity_platform", "sa-gke-nodes\nAR Reader + 4 Log/Metric Roles"),
    icon("sa_compute_agent", "gcp_identity_platform", "Compute Engine Service Agent\ncloudkms.cryptoKeyEncrypterDecrypter"),
  ],
);

const colTargets = grid(
  "targets",
  null,
  "3. Tài nguyên GCP & Kubernetes đích",
  { cols: 1, gap: 16, pad: 14, stroke: "#545B64" },
  [
    icon("tgt_ar", "gcp_artifact_registry", "Artifact Registry\nvleague-images (CIS 5.1.1)"),
    icon("tgt_gke", "gcp_google_kubernetes_engine", "GKE DNS Endpoint + GCP Metadata\nK8s RBAC Read-Only (k8s/ci-rbac)"),
    icon("tgt_sm", "gcp_secret_manager", "GCP Secret Manager\n4 Lab Secrets (CIS 4.4.2)"),
    icon("tgt_obs", "gcp_artifact_registry", "Artifact Registry (Pull)\n& Cloud Logging / Monitoring"),
    icon("tgt_kms", "gcp_key_management_service", "Cloud KMS: vleague-pd-cmek\nMã hóa PV PostgreSQL (CIS 5.9.1)"),
  ],
);

const pipelineRow = phantom("pipeline_row", "", { dir: "row", gap: 64, align: "center" }, [colCallers, colSAs, colTargets]);

const guardBand = grid(
  "net_guard",
  null,
  "Hàng rào bảo vệ đường vào Kubernetes API (Luồng 4 — Thắng ↔ Thái)",
  { cols: 3, gap: 28, pad: 12, stroke: "#DD344C" },
  [
    icon("auth_net", "gcp_cloud_firewall_rules", "Master Authorized Networks\nChỉ IP quản trị · cấm 0.0.0.0/0"),
    icon("dns_ep", "gcp_cloud_dns", "GKE DNS-based Endpoint\n*.gke.goog · IAM + K8s RBAC"),
    icon("oidc_cond", "shield", "OIDC Attribute Condition\nKhóa chặt repo & refs/heads/main"),
  ],
);

const footer = box(
  "iam_note",
  "Separation of Duties: 0 JSON Key tĩnh · Remote Audit qua GKE DNS-based Endpoint (IAM + k8s/ci-rbac, không mở 0.0.0.0/0) · sa-cis-auditor chỉ đọc metadata (có secretmanager.viewer trên 4 secret, 0 quyền đọc giá trị/ghi) · Compute Engine Service Agent riêng xử lý CMEK.",
  { w: 1080, h: 46 },
);

const project = frame("iam_proj", "GCP Project — IAM, OIDC/WIF & Access Boundaries", { dir: "col", gap: 20, stroke: "#4285F4", cornerIcon: "gcp_project" }, [
  pipelineRow,
  guardBand,
]);

const tree = phantom("root", "", { dir: "col", gap: 18, align: "center" }, [project, footer]);
renderTree(d, tree, [40, 90]);
d.title("Kiến trúc IAM, OIDC/WIF & Tách biệt Danh tính GCP (Least Privilege)");

// Clean straight horizontal 1-to-1 flows (solid for active OIDC/WIF/Node auth, dashed for Google-managed CMEK)
d.link("id_gh_build", "sa_builder", "GitHub OIDC");
d.link("sa_builder", "tgt_ar", "Push digest");

d.link("id_gh_audit", "sa_auditor", "GitHub OIDC");
d.link("sa_auditor", "tgt_gke", "Read-only");

d.link("id_eso_ksa", "sa_eso", "GKE WIF");
d.link("sa_eso", "tgt_sm", "Read 4 secrets");

d.link("id_nodes", "sa_nodes", "Node SA");
d.link("sa_nodes", "tgt_obs", "Pull + Telemetry");

d.link("id_csi", "sa_compute_agent", "Google-managed", { dash: true });
d.link("sa_compute_agent", "tgt_kms", "Encrypt/Decrypt", { dash: true });

const res = d.validate();
console.log("VALIDATE:", JSON.stringify({ ok: res.ok, errors: res.errors, warnings: res.warnings, advice: res.audit.advice }));
const outUrl = new URL("./vleague-iam-wif-topology.drawio", import.meta.url);
writeFileSync(outUrl, applyJetBrainsMono(d.mxfile("VLeague IAM and WIF Topology")));

const __cli = (a) => process.env.DRAWIO_AI_CLI
  ? __exec(process.execPath, [process.env.DRAWIO_AI_CLI, ...a], { encoding: "utf8" })
  : __exec("drawio-ai", a, { encoding: "utf8" });
const __f = fileURLToPath(outUrl);
try {
  console.log(__cli(["render", __f, "--check", "-o", __f + ".png"]).trim());
} catch (e) { console.error("RENDER-SKIPPED:", String(e.message).split("\n")[0]); }

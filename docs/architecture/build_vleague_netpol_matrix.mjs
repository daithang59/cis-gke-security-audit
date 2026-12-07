import { writeFileSync } from "node:fs";
import { fileURLToPath } from "node:url";
import { execFileSync as __exec } from "node:child_process";
import { Diagram, frame, grid, icon, box, phantom, renderTree } from "drawio-ai-kit";
import { applyJetBrainsMono } from "./font_helper.mjs";

const d = new Diagram("network");

// Left column: Authorized ingress & operator sources
const leftCol = phantom("left_col", "", { dir: "col", gap: 36, align: "center" }, [
  grid("ns_traefik", null, "Namespace: traefik", { cols: 1, gap: 12, pad: 12, stroke: "#4285F4" }, [
    icon("np_traefik", "gcp_cloud_load_balancing", "Traefik LB\nIngress Controller"),
  ]),
  grid("ns_cnpg", null, "Namespace: cnpg-system", { cols: 1, gap: 12, pad: 12, stroke: "#545B64" }, [
    icon("np_cnpg_op", "kubernetes", "CNPG Operator\nQuản trị Cluster"),
  ]),
]);

// Center: Namespace vleague enforced by Dataplane V2 (eBPF)
// Semantic accuracy: ALL 3 top pods (API/Job, Web, Probe) attempt TCP :5432 to Database Tier (vleague-postgres):
//   - API/Job -> ALLOW TCP 5432 (solid)
//   - Web -> DENY :5432 (dashed, dropped by Dataplane V2 eBPF)
//   - Probe -> DENY :5432 EXIT=1 (dashed, dropped by Dataplane V2 eBPF)
// AND Database Tier connects DIRECTLY out to K8s API :443!
const centerNs = frame(
  "ns_vleague",
  "Namespace: vleague — Dataplane V2 (eBPF) thực thi default-deny-all (CIS 4.3.2)",
  { dir: "col", gap: 60, stroke: "#248814" },
  [
    phantom("top_pods", "", { dir: "row", gap: 28, align: "center" }, [
      grid("apps_allowed", null, "VLeague Web & API (Traefik → :8080)", { cols: 2, gap: 76, pad: 16, stroke: "#147EBA" }, [
        icon("np_api", "docker", "vleague-api (:8080)\n& Migration Job"),
        icon("np_web", "docker", "vleague-web\nNginx · TCP :8080"),
      ]),
      grid("probe_box", null, "Negative Test Pod", { cols: 1, gap: 12, pad: 16, stroke: "#DD344C" }, [
        icon("np_probe", "shield", "netpol-probe\nNgoài danh sách Allow"),
      ]),
    ]),
    grid("db_row", null, "Database Tier — vleague-postgres-rw (ClusterIP nội bộ, Không Public IP)", { cols: 1, gap: 12, pad: 18, stroke: "#248814" }, [
      icon("np_pg", "postgres", "CNPG: vleague-postgres\nPG 16 :5432 · Manager :8000"),
    ]),
  ],
);

// Right column: Authorized Egress targets
const rightCol = phantom("right_col", "", { dir: "col", gap: 36, align: "center" }, [
  grid("ns_dns", null, "Namespace: kube-system", { cols: 1, gap: 12, pad: 12, stroke: "#4285F4" }, [
    icon("np_dns", "gcp_cloud_dns", "kube-dns\nUDP/TCP :53"),
  ]),
  grid("k8s_api_box", null, "GKE Control Plane", { cols: 1, gap: 12, pad: 12, stroke: "#545B64" }, [
    icon("np_k8s_api", "gcp_google_kubernetes_engine", "Kubernetes API\nEndpoint /32 · TCP :443"),
  ]),
]);

const mainRow = phantom("main_row", "", { dir: "row", gap: 48, align: "center" }, [leftCol, centerNs, rightCol]);
const legend = box(
  "legend",
  "Nét liền (ALLOW): 5 luồng tối thiểu mở tường minh (01..04).  |  Nét đứt (DENY): Bị Dataplane V2 eBPF chặn bởi 99-default-deny-all (vleague-web & netpol-probe chạm :5432 → EXIT_CODE=1).",
  { w: 1060, h: 46 },
);

const tree = phantom("root", "", { dir: "col", gap: 22, align: "center" }, [mainRow, legend]);
renderTree(d, tree, [40, 100]);
d.title("Ma trận Luồng Mạng NetworkPolicy (CIS 4.3.2) — Namespace vleague");

// ALLOW flows (crisp SOLID lines)
d.link("np_traefik", "apps_allowed", "ALLOW TCP 8080");
d.link("np_api", "db_row", "ALLOW :5432", { route: { es: "B", en: "T" } });
d.link("np_cnpg_op", "db_row", "ALLOW 8000, 5432");
d.link("ns_vleague", "np_dns", "ALLOW DNS 53");
d.link("db_row", "np_k8s_api", "ALLOW TCP 443");

// DENY flows (DASHED lines — attempting DB :5432, blocked by Dataplane V2 eBPF)
d.link("np_web", "db_row", "DENY :5432", { dash: true, route: { es: "B", en: "T" } });
d.link("probe_box", "db_row", "DENY (EXIT=1)", { dash: true });

const res = d.validate();
console.log("VALIDATE:", JSON.stringify({ ok: res.ok, errors: res.errors, warnings: res.warnings, advice: res.audit.advice }));
const outUrl = new URL("./vleague-network-policy-matrix.drawio", import.meta.url);
writeFileSync(outUrl, applyJetBrainsMono(d.mxfile("VLeague NetworkPolicy Matrix CIS 4.3.2")));

const __cli = (a) => process.env.DRAWIO_AI_CLI
  ? __exec(process.execPath, [process.env.DRAWIO_AI_CLI, ...a], { encoding: "utf8" })
  : __exec("drawio-ai", a, { encoding: "utf8" });
const __f = fileURLToPath(outUrl);
try {
  console.log(__cli(["render", __f, "--check", "-o", __f + ".png"]).trim());
} catch (e) { console.error("RENDER-SKIPPED:", String(e.message).split("\n")[0]); }

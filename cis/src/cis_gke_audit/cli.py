from pathlib import Path
from typing import Annotated

import typer
from jinja2 import TemplateError
from rich.console import Console
from rich.table import Table

from cis_gke_audit.audit import build_report
from cis_gke_audit.collectors.gcp import GcpCollector
from cis_gke_audit.collectors.kubernetes import collect
from cis_gke_audit.config import Target, load_policy
from cis_gke_audit.evaluation.registry import RULES
from cis_gke_audit.reporting.export import write_reports

app = typer.Typer(help="Read-only audit of CIS GKE Standard controls.")


@app.command("list-rules")
def list_rules() -> None:
    table = Table(title="Registered CIS Benchmark Rules")
    for label in ("CIS ID", "Control", "Level", "Assessment", "Implementation"):
        table.add_column(label)
    for rule in RULES:
        table.add_row(
            rule.cis_id,
            rule.title,
            str(rule.level),
            rule.assessment_type,
            "IMPLEMENTED" if rule.implemented else "NOT_IMPLEMENTED",
        )
    Console().print(table)


@app.command("audit")
def audit(
    project: Annotated[str, typer.Option(help="Google Cloud project ID.")],
    cluster: Annotated[str, typer.Option(help="GKE cluster name.")],
    location: Annotated[str, typer.Option(help="GKE zone or region.")],
    context_file: Annotated[Path, typer.Option(help="Audit policy context YAML.")],
    namespace: Annotated[str, typer.Option(help="Workload namespace.")] = "vleague",
    out_dir: Annotated[Path, typer.Option(help="Report output directory.")] = Path("reports"),
    kubeconfig: Annotated[Path | None, typer.Option(help="Kubernetes configuration file.")] = None,
    kube_context: Annotated[str | None, typer.Option(help="Override the GKE context name.")] = None,
) -> None:
    target = Target(project, cluster, location, namespace)
    try:
        policy = load_policy(context_file, target)
    except ValueError as exc:
        typer.echo(str(exc), err=True)
        raise typer.Exit(2) from exc
    snapshot = collect(target, kubeconfig, kube_context)
    GcpCollector(snapshot).collect(target, policy)
    report = build_report(target, policy, snapshot)
    try:
        write_reports(report, out_dir)
    except (OSError, TemplateError) as exc:
        typer.echo("Could not write reports. Check the output directory and template.", err=True)
        raise typer.Exit(1) from exc

    for finding in report["findings"]:
        typer.echo(f"CIS {finding['cis_id']}: {finding['status']}")
    typer.echo(f"Reports saved to {out_dir}.")
    lab_error = any(
        finding["evidence"].get("lab_default_deny", {}).get("status") == "ERROR"
        for finding in report["findings"]
    )
    if report["summary"]["ERROR"] or lab_error:
        for error in snapshot.errors:
            scope = f" ({error.namespace})" if error.namespace else ""
            typer.echo(f"{error.operation}{scope}: {error.category}", err=True)
        raise typer.Exit(1)


if __name__ == "__main__":
    app()

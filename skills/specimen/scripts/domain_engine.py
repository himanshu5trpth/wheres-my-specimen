"""Domain engine for Where's My Specimen? (specimen)."""
from __future__ import annotations

import json
from pathlib import Path
from typing import Any, Dict, List

from evidence_store import EvidenceStore, SourceRecord, TenantIsolationError
from neurosymbolic import (
    GateDecision,
    GateInput,
    KGNode,
    KnowledgeHyperGraph,
    QualifiedRelation,
    WorkflowDAG,
    check_required_event,
    draft_gate,
    sanitize_untrusted_text,
)
from ontology_io import export_jsonld, validate_graph_shapes

SKILL_NAME = "Where's My Specimen?"
SKILL_SLUG = 'wheres-my-specimen'
ALIAS = 'specimen'
VERSION = "0.1.0"
QUIP = 'Tracking one biopsy from collection cup to two aliquots and three send-out tests without guessing where it went.'


def run_workflow(
    data: Dict[str, Any],
    subcommand: str = 'trace',
    dry_run: bool = False,
    config: Dict[str, Any] | None = None,
) -> Dict[str, Any]:
    tenant_id = str(data.get("tenant_id") or (config or {}).get("tenant_id") or "")
    subject_id = str(data.get("subject_id") or "")
    policy_version = data.get("policy_version")
    feed_current = bool(data.get("feed_current", False))
    scope_complete = bool(data.get("scope_complete", False))

    if not tenant_id:
        raise TenantIsolationError("Missing tenant_id; cross-tenant guard blocked execution.")

    store = EvidenceStore(tenant_id=tenant_id)
    graph = KnowledgeHyperGraph(tenant_id=tenant_id)
    dag = WorkflowDAG()

    nodes = data.get("nodes", [])
    findings = []
    gap_or_conflict = False
    for n in nodes:
        nid = n["id"]
        graph.add_node(KGNode(nid, "SpecimenRef", f"{nid} ({n['milestone']})", {"issuer": n["issuer"]}))
        if n.get("parent"):
            dag.add_dependency(n["parent"], nid)
        if not n.get("label_ok", True):
            gap_or_conflict = True
            findings.append({"kind": "label_disagreement", "status": "conflicting", "item": nid, "detail": f"Accession identifier conflict on {nid}; quarantined for lab verification (no auto-relabel).", "owner": "lab-supervisor"})
        elif n["milestone"] in ("collected", "transport_to_ref_lab") and not feed_current:
            gap_or_conflict = True
            findings.append({"kind": "unconfirmed_transport", "status": "unknown", "item": nid, "detail": f"Last milestone '{n['milestone']}' with stale courier feed; status unknown (never declare specimen lost).", "owner": "lab-ops"})
        else:
            findings.append({"kind": "custody_milestone", "status": "observed", "item": nid, "detail": f"Milestone='{n['milestone']}' via {n['issuer']}.", "owner": "none"})

    graph.add_hyperedge(QualifiedRelation(f"trace-{subject_id}", "CustodyChain", {"accession": subject_id, "nodes": ",".join(n["id"] for n in nodes)}, tuple(n["id"] for n in nodes), "specimen-trace", str(policy_version or "v1"), "conflicting" if gap_or_conflict else "observed"))

    decision = draft_gate(GateInput(
        tenant_matches=True,
        subject_verified=bool(subject_id),
        authorized=True,
        source_current=feed_current,
        evidence_complete=scope_complete and not gap_or_conflict,
        conflict_present=gap_or_conflict,
        policy_version_known=bool(policy_version),
    ))

    repo_root = Path(__file__).resolve().parents[3]
    ctx_path = repo_root / "ontology" / "context.jsonld"
    if not ctx_path.exists():
        ctx_path = Path(__file__).resolve().parents[1] / "assets" / "context.jsonld"
    jsonld = export_jsonld(graph, ctx_path)
    shape_errors = validate_graph_shapes(jsonld)
    if shape_errors:
        decision = GateDecision.REVIEW

    return {
        "skill": SKILL_NAME,
        "slug": SKILL_SLUG,
        "alias": ALIAS,
        "version": VERSION,
        "subcommand": subcommand,
        "dry_run": dry_run,
        "tenant_id": tenant_id,
        "subject_id": subject_id,
        "decision": decision.value,
        "feed_current": feed_current,
        "scope_complete": scope_complete,
        "findings": findings,
        "shape_errors": shape_errors,
        "record_count": len(store.all_records()),
        "node_count": len(graph.nodes),
        "hyperedge_count": len(graph.hyperedges),
        "jsonld": jsonld,
    }

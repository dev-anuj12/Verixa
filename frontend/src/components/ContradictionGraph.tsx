"use client";

import React, { useMemo, useState } from "react";
import {
  Background,
  Controls,
  MiniMap,
  ReactFlow,
  type Edge,
  type Node,
} from "@xyflow/react";
import "@xyflow/react/dist/style.css";
import { GitBranch, List } from "lucide-react";
import type { NetworkResponse } from "@/lib/types_v2";
import { StatusBadge } from "./StatusBadge";

const EDGE_COLORS: Record<string, string> = {
  supports: "#16A34A",
  contradicts: "#DC2626",
  missing: "#64748B",
  states: "#2563EB",
};

export function ContradictionGraph({ network }: { network: NetworkResponse }) {
  const [view, setView] = useState<"graph" | "list">("graph");
  const [selectedNodeId, setSelectedNodeId] = useState<string | null>(null);

  const rfNodes: Node[] = useMemo(
    () =>
      network.nodes.map((n) => {
        const bg =
          n.type === "source"
            ? "#0F172A"
            : n.type === "missing"
            ? "#F1F5F9"
            : n.data.status === "Supported"
            ? "#ECFDF5"
            : n.data.status === "Contradicted"
            ? "#FEF2F2"
            : "#FFFBEB";
        const border =
          n.type === "source"
            ? "#0F172A"
            : n.type === "missing"
            ? "#CBD5E1"
            : n.data.status === "Supported"
            ? "#16A34A"
            : n.data.status === "Contradicted"
            ? "#DC2626"
            : "#D97706";
        const text = n.type === "source" ? "#FFFFFF" : "#0F172A";
        const rawLabel = String(n.data.label || "");
        const shortLabel = rawLabel.length > 58 ? rawLabel.slice(0, 56) + "…" : rawLabel;
        const sub =
          n.type === "source"
            ? `${String(n.data.reliability_category || "")} · ${String(n.data.freshness_status || "")}`
            : n.type === "missing"
            ? "MISSING EVIDENCE"
            : String(n.data.status || "");

        return {
          id: n.id,
          position: n.position,
          data: {
            label: (
              <div className="text-left leading-snug">
                <div className="text-[10px] font-bold uppercase tracking-wide opacity-75">
                  {n.type} · {sub}
                </div>
                <div className="text-xs font-medium mt-0.5">{shortLabel}</div>
              </div>
            ),
          },
          style: {
            background: bg,
            color: text,
            border: `2px solid ${border}`,
            borderRadius: "10px",
            padding: "8px 10px",
            width: n.type === "source" ? 260 : 280,
            fontSize: "12px",
          },
        };
      }),
    [network.nodes]
  );

  const rfEdges: Edge[] = useMemo(
    () =>
      network.edges.map((e) => ({
        id: e.id,
        source: e.source,
        target: e.target,
        label: e.label,
        animated: e.relation === "contradicts",
        style: {
          stroke: EDGE_COLORS[e.relation] || "#64748B",
          strokeWidth: e.relation === "missing" ? 1.5 : 2,
          strokeDasharray: e.relation === "missing" ? "5 5" : undefined,
        },
        labelStyle: { fontSize: 10, fill: "#334155", fontWeight: 600 },
      })),
    [network.edges]
  );

  const selectedNode = network.nodes.find((n) => n.id === selectedNodeId) || null;

  if (network.nodes.length === 0) {
    return (
      <div className="card p-10 text-center text-sm text-slate-500">
        No claims or evidence relationships to visualize yet.
      </div>
    );
  }

  return (
    <div className="space-y-4">
      <div className="flex flex-wrap items-center justify-between gap-3">
        <div className="flex flex-wrap gap-3 text-xs text-slate-600">
          <span>
            <strong>{network.counts.claims}</strong> claims
          </span>
          <span>
            <strong>{network.counts.sources}</strong> sources
          </span>
          <span>
            <strong>{network.counts.missing_evidence_nodes}</strong> missing-evidence nodes
          </span>
          <span>
            <strong>{network.counts.edges}</strong> links
          </span>
        </div>

        <div className="inline-flex rounded-lg border border-slate-200 bg-white p-0.5 text-xs">
          <button
            type="button"
            onClick={() => setView("graph")}
            className={`inline-flex items-center gap-1 rounded-md px-3 py-1 font-medium ${
              view === "graph" ? "bg-navy-900 text-white" : "text-slate-600"
            }`}
          >
            <GitBranch className="h-3.5 w-3.5" /> Interactive Graph
          </button>
          <button
            type="button"
            onClick={() => setView("list")}
            className={`inline-flex items-center gap-1 rounded-md px-3 py-1 font-medium ${
              view === "list" ? "bg-navy-900 text-white" : "text-slate-600"
            }`}
          >
            <List className="h-3.5 w-3.5" /> Accessible List
          </button>
        </div>
      </div>

      {view === "graph" ? (
        <div className="grid lg:grid-cols-12 gap-4">
          <div className="card overflow-hidden lg:col-span-8 h-[460px]">
            <ReactFlow
              nodes={rfNodes}
              edges={rfEdges}
              fitView
              onNodeClick={(_evt, node) => setSelectedNodeId(node.id)}
            >
              <Background color="#CBD5E1" gap={18} />
              <MiniMap />
              <Controls />
            </ReactFlow>
          </div>
          <div className="card p-4 lg:col-span-4 space-y-3 max-h-[460px] overflow-y-auto">
            <h4 className="text-xs font-bold uppercase tracking-wider text-slate-500">
              Selected Node Details
            </h4>
            {!selectedNode ? (
              <p className="text-xs text-slate-500">
                Click any source, claim, or missing-evidence node to inspect its verbatim snippet
                and metadata.
              </p>
            ) : (
              <div className="space-y-2.5 text-xs">
                <div className="font-semibold text-navy-900">
                  {String(selectedNode.data.label)}
                </div>
                <div className="text-slate-500 capitalize">Type: {selectedNode.type}</div>
                {Boolean(selectedNode.data.status) && (
                  <StatusBadge status={String(selectedNode.data.status)} />
                )}
                {Boolean(selectedNode.data.reason) && (
                  <p className="text-slate-700 leading-relaxed">
                    {String(selectedNode.data.reason)}
                  </p>
                )}
                {Boolean(selectedNode.data.snippet) && (
                  <blockquote className="border-l-2 border-accent-600 pl-2.5 font-mono text-[11px] bg-slate-50 p-2 rounded">
                    &ldquo;{String(selectedNode.data.snippet)}&rdquo;
                  </blockquote>
                )}
                {Array.isArray(selectedNode.data.snippets) &&
                  (selectedNode.data.snippets as Array<{ evidence_id: number; snippet: string; page?: number }>).length > 0 && (
                    <div className="space-y-2 pt-1">
                      <div className="font-semibold text-slate-700">
                        Verified Snippets from Source:
                      </div>
                      {(
                        selectedNode.data.snippets as Array<{
                          evidence_id: number;
                          snippet: string;
                          page?: number;
                        }>
                      )
                        .slice(0, 6)
                        .map((sn) => (
                          <div
                            key={sn.evidence_id}
                            className="rounded border border-slate-200 bg-slate-50 p-2 font-mono text-[11px]"
                          >
                            {sn.page ? (
                              <span className="text-[10px] text-slate-500 block mb-0.5">
                                Page {sn.page}
                              </span>
                            ) : null}
                            &ldquo;{sn.snippet}&rdquo;
                          </div>
                        ))}
                    </div>
                  )}
              </div>
            )}
          </div>
        </div>
      ) : (
        <div className="card overflow-hidden">
          <div className="overflow-x-auto">
            <table className="w-full text-xs">
              <thead className="bg-slate-50 text-left text-slate-600 border-b border-slate-200">
                <tr>
                  <th className="px-4 py-2.5">Source / Origin</th>
                  <th className="px-4 py-2.5">Relation</th>
                  <th className="px-4 py-2.5">Claim / Target</th>
                  <th className="px-4 py-2.5">Evidence Snippet</th>
                </tr>
              </thead>
              <tbody className="divide-y divide-slate-100">
                {network.edges.map((e) => {
                  const sNode = network.nodes.find((n) => n.id === e.source);
                  const tNode = network.nodes.find((n) => n.id === e.target);
                  return (
                    <tr key={e.id}>
                      <td className="px-4 py-2.5 font-medium text-navy-900">
                        {String(sNode?.data.label || e.source)}
                      </td>
                      <td className="px-4 py-2.5">
                        <span
                          className="rounded-full px-2 py-0.5 font-semibold text-white text-[10px] uppercase"
                          style={{ backgroundColor: EDGE_COLORS[e.relation] || "#64748B" }}
                        >
                          {e.label}
                        </span>
                      </td>
                      <td className="px-4 py-2.5 text-slate-700">
                        {String(tNode?.data.label || e.target)}
                      </td>
                      <td className="px-4 py-2.5 font-mono text-[11px] text-slate-600">
                        {e.snippet ? `"${e.snippet}"` : "—"}
                      </td>
                    </tr>
                  );
                })}
              </tbody>
            </table>
          </div>
        </div>
      )}
    </div>
  );
}

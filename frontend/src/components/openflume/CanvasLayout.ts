/**
 * Visuels de coloration par grandeur pour le graphe backend : remplitures
 * de nœuds et traits/lectures d'arêtes selon la grandeur active. La pose
 * et le routage vivent dans le renderer partagé (``components/circuit``).
 */

import type { GraphOut, StatePointOut } from "../../api/client";
import {
  computeEdgeVisual,
  computeNodeVisual,
  type EdgeVisualData,
  type NodeVisualData,
} from "../../state/canvasColor";
import type { QuantityKey } from "../../state/tokens";

export function buildVisualsForGraph(
  graph: GraphOut,
  responseOk: boolean,
  stateByRole: ReadonlyMap<string, StatePointOut>,
  quantity: QuantityKey,
  domain: Parameters<typeof computeNodeVisual>[4],
): {
  nodeVisuals: Map<string, NodeVisualData>;
  edgeVisuals: Map<string, EdgeVisualData>;
} {
  const nodeVisuals = new Map<string, NodeVisualData>();
  for (const node of graph.nodes) {
    nodeVisuals.set(
      node.id,
      computeNodeVisual(node, graph, stateByRole, quantity, domain, responseOk),
    );
  }
  const edgeVisuals = new Map<string, EdgeVisualData>();
  for (const edge of graph.edges) {
    edgeVisuals.set(
      edge.id,
      computeEdgeVisual(edge, stateByRole, quantity, domain, responseOk),
    );
  }
  return { nodeVisuals, edgeVisuals };
}

import dagre from '@dagrejs/dagre';
import { Position, type Node, type Edge } from 'reactflow';

export interface LayoutOptions {
  direction?: 'LR' | 'TB';
  horizontalSpacing?: number;
  verticalSpacing?: number;
}

export function getLayoutedElements<T = unknown>(
  nodes: Node<T>[],
  edges: Edge[],
  options: LayoutOptions = {},
): { nodes: Node<T>[]; edges: Edge[] } {
  const { direction = 'LR', horizontalSpacing = 300, verticalSpacing = 80 } = options;

  if (nodes.length === 0) return { nodes, edges };

  const dagreGraph = new dagre.graphlib.Graph();
  dagreGraph.setDefaultEdgeLabel(() => ({}));

  const isHorizontal = direction === 'LR';
  dagreGraph.setGraph({
    rankdir: direction,
    nodesep: Math.max(30, Math.round(verticalSpacing * 1.5)),
    ranksep: Math.max(80, Math.round(horizontalSpacing + 100)),
    edgesep: 50,
    ranker: 'network-simplex',
  });

  nodes.forEach((node) => {
    dagreGraph.setNode(node.id, { width: 220, height: 80 });
  });

  edges.forEach((edge) => {
    dagreGraph.setEdge(edge.source, edge.target);
  });

  dagre.layout(dagreGraph);

  nodes.forEach((node) => {
    const nodeWithPosition = dagreGraph.node(node.id);
    if (nodeWithPosition) {
      node.targetPosition = isHorizontal ? Position.Left : Position.Top;
      node.sourcePosition = isHorizontal ? Position.Right : Position.Bottom;
      node.position = {
        x: nodeWithPosition.x - 220 / 2,
        y: nodeWithPosition.y - 80 / 2,
      };
    }
  });

  return { nodes, edges };
}

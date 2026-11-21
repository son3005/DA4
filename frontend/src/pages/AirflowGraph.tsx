import React, { useState, useCallback, useEffect } from 'react';
import ReactFlow, {
  Controls,
  Background,
  useNodesState,
  useEdgesState,
  Panel,
  type Connection,
} from 'reactflow';
import 'reactflow/dist/style.css';
import { SlidersHorizontal } from 'lucide-react';
import TaskNode from '../components/graph/TaskNode';
import { useGraphData } from '../components/graph/useGraphData';

const nodeTypes = {
  taskNode: TaskNode,
};

const flowStyle: React.CSSProperties = { width: '100%', height: '100%', minHeight: '550px' };

export interface AirflowGraphProps {
  projectId?: string;
  tasks: Array<Record<string, unknown>>;
  dependencies: Array<Record<string, unknown>>;
  onConnectEdge?: (source: string, target: string) => void;
  onDeleteTask?: (taskId: string) => void;
  onEditTask?: (task: unknown) => void;
  selectedOptionModes?: number[];
  selectedGlpoData?: Record<string, unknown>;
  criticalityIndices?: Record<string, number>;
  appliedTaskIds?: string[];
  appliedTaskDetails?: Record<string, unknown>;
  searchHighlight?: string;
  earliestStartMs?: number;
}

export const AirflowGraph: React.FC<AirflowGraphProps> = ({
  tasks,
  dependencies,
  onConnectEdge,
  onEditTask,
  selectedOptionModes,
  selectedGlpoData,
  criticalityIndices,
  appliedTaskIds = [],
  appliedTaskDetails = {},
  searchHighlight = '',
  earliestStartMs = Infinity,
}) => {
  const [horizSpacing, setHorizSpacing] = useState(300);
  const [vertSpacing, setVertSpacing] = useState(80);
  const [showSpacingConfig, setShowSpacingConfig] = useState(false);

  const { initialNodesLayout, initialEdgesLayout } = useGraphData({
    tasks,
    dependencies,
    selectedOptionModes,
    selectedGlpoData,
    criticalityIndices,
    appliedTaskIds,
    appliedTaskDetails,
    searchHighlight,
    earliestStartMs,
    horizSpacing,
    vertSpacing,
  });

  const [nodes, setNodes, onNodesChange] = useNodesState(initialNodesLayout);
  const [edges, setEdges, onEdgesChange] = useEdgesState(initialEdgesLayout);

  useEffect(() => {
    setNodes(initialNodesLayout);
    setEdges(initialEdgesLayout);
  }, [initialNodesLayout, initialEdgesLayout, setNodes, setEdges]);

  const onNodeClick = useCallback(
    (_: React.MouseEvent, node: { data: unknown }) => {
      if (onEditTask) {
        onEditTask(node.data);
      }
    },
    [onEditTask],
  );

  const onConnect = useCallback(
    (connection: Connection) => {
      if (onConnectEdge && connection.source && connection.target) {
        onConnectEdge(connection.source, connection.target);
      }
    },
    [onConnectEdge],
  );

  return (
    <div className="w-full h-full min-h-[550px] bg-surface rounded-card shadow-card border border-ink/10 overflow-hidden relative flex flex-col">
      <div className="w-full h-full min-h-[550px] flex-1 relative">
        <ReactFlow
          style={flowStyle}
          nodes={nodes}
          edges={edges}
          onNodesChange={onNodesChange}
          onEdgesChange={onEdgesChange}
          onNodeClick={onNodeClick}
          onConnect={onConnect}
          nodeTypes={nodeTypes}
          fitView
          fitViewOptions={{ padding: 0.15 }}
          minZoom={0.1}
          maxZoom={2.5}
          nodesDraggable={true}
          elementsSelectable={true}
        >
          <Background color="#071b2b" gap={16} size={1} className="opacity-10" />
          <Controls position="bottom-right" className="bg-surface border border-ink/10 shadow-card rounded-field" />

          {/* Controls Panel */}
          <Panel position="top-right" className="bg-surface/95 backdrop-blur-md border border-ink/10 p-2 rounded-field shadow-card flex items-center gap-2">
            <button
              onClick={() => setShowSpacingConfig(!showSpacingConfig)}
              className="text-xs px-2.5 py-1 bg-canvas hover:bg-ink/5 text-ink font-semibold rounded-field flex items-center gap-1 transition"
              title="Cấu hình khoảng cách đồ thị"
            >
              <SlidersHorizontal size={14} /> Khoảng cách
            </button>
            {showSpacingConfig && (
              <div className="flex items-center gap-3 text-xs text-ink/70 border-l border-ink/10 pl-3">
                <label className="flex items-center gap-1">
                  Ngang:
                  <input
                    type="range"
                    min="150"
                    max="500"
                    value={horizSpacing}
                    onChange={(e) => setHorizSpacing(Number(e.target.value))}
                    className="w-20"
                  />
                  <span className="mono">{horizSpacing}px</span>
                </label>
                <label className="flex items-center gap-1">
                  Dọc:
                  <input
                    type="range"
                    min="40"
                    max="180"
                    value={vertSpacing}
                    onChange={(e) => setVertSpacing(Number(e.target.value))}
                    className="w-20"
                  />
                  <span>{vertSpacing}px</span>
                </label>
              </div>
            )}
          </Panel>
        </ReactFlow>
      </div>
    </div>
  );
};

export default AirflowGraph;

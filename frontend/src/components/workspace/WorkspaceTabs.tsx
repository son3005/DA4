import React from 'react';
import { Columns, Activity, Sliders, Cpu } from 'lucide-react';

export type WorkspaceTabId = 'overview' | 'analysis' | 'assignment' | 'ai_pipeline';

interface TabItem {
  id: WorkspaceTabId;
  label: string;
  icon: React.ComponentType<{ size?: number; className?: string }>;
}

const TABS: TabItem[] = [
  { id: 'overview', label: '1. Tổng quan & Chỉ số', icon: Columns },
  { id: 'analysis', label: '2. Phân tích Chi phí & Tiến độ', icon: Activity },
  { id: 'assignment', label: '3. Digital Twin & Đồ thị DAG', icon: Sliders },
  { id: 'ai_pipeline', label: '4. GLPO AI Pipeline & Pareto', icon: Cpu },
];

interface WorkspaceTabsProps {
  currentTab: WorkspaceTabId;
  onTabChange: (tab: WorkspaceTabId) => void;
  hasAiResults?: boolean;
}

export const WorkspaceTabs: React.FC<WorkspaceTabsProps> = ({
  currentTab,
  onTabChange,
  hasAiResults = false,
}) => {
  return (
    <div className="bg-surface border-b-[3px] border-ink px-6 flex gap-2 overflow-x-auto shrink-0">
      {TABS.map((tab) => {
        const Icon = tab.icon;
        const isSelected = currentTab === tab.id;
        return (
          <button
            key={tab.id}
            type="button"
            onClick={() => onTabChange(tab.id)}
            className={`flex items-center gap-2 py-3.5 px-4 border-b-[4px] text-sm font-semibold transition whitespace-nowrap ${
              isSelected
                ? 'border-teal text-teal font-bold'
                : 'border-transparent text-ink/70 hover:text-ink hover:border-ink/30'
            }`}
          >
            <Icon size={16} />
            <span>{tab.label}</span>
            {tab.id === 'ai_pipeline' && hasAiResults && (
              <span className="w-2 h-2 rounded-pill bg-mint animate-ping ml-1" />
            )}
          </button>
        );
      })}
    </div>
  );
};

export default WorkspaceTabs;


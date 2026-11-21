import React from 'react';
import { SelectionTab } from '../tabs/SelectionTab';
import { EvaluationTab } from '../tabs/EvaluationTab';
import type { ParetoOption, ApplyParetoPayload } from '../../../types/api';

interface ResultsPanelProps {
  glpoTargetDate: string;
  setGlpoTargetDate: (val: string) => void;
  glpoTargetHour: string;
  setGlpoTargetHour: (val: string) => void;
  glpoPenaltyPerDay: number;
  setGlpoPenaltyPerDay: (val: number) => void;
  glpoBonusPerDay: number;
  setGlpoBonusPerDay: (val: number) => void;
  glpoOvertimeMulti: number;
  setGlpoOvertimeMulti: (val: number) => void;
  glpoAddresEfficiency: number;
  setGlpoAddresEfficiency: (val: number) => void;
  glpoParetoCount: number;
  setGlpoParetoCount: (val: number) => void;
  glpoMcIterations: number;
  setGlpoMcIterations: (val: number) => void;
  glpoParetoSort: string;
  setGlpoParetoSort: (val: string) => void;
  isGlpoLoading: boolean;
  onRunGLPO: () => void;
  // Evaluation
  allParetoOptions: ParetoOption[];
  paretoChartType: 'scatter' | 'bar';
  setParetoChartType: (type: 'scatter' | 'bar') => void;
  paretoBarData: Array<Record<string, unknown>>;
  selectedGlpoOptionIndex: number;
  setSelectedGlpoOptionIndex: (idx: number) => void;
  isApplyingOption: boolean;
  onRestoreBaseline: () => void;
  onApplyParetoOption: (idx: number, opt: ApplyParetoPayload) => void;
}

export const ResultsPanel: React.FC<ResultsPanelProps> = ({
  glpoTargetDate,
  setGlpoTargetDate,
  glpoTargetHour,
  setGlpoTargetHour,
  glpoPenaltyPerDay,
  setGlpoPenaltyPerDay,
  glpoBonusPerDay,
  setGlpoBonusPerDay,
  glpoOvertimeMulti,
  setGlpoOvertimeMulti,
  glpoAddresEfficiency,
  setGlpoAddresEfficiency,
  glpoParetoCount,
  setGlpoParetoCount,
  glpoMcIterations,
  setGlpoMcIterations,
  glpoParetoSort,
  setGlpoParetoSort,
  isGlpoLoading,
  onRunGLPO,
  allParetoOptions,
  paretoChartType,
  setParetoChartType,
  paretoBarData,
  selectedGlpoOptionIndex,
  setSelectedGlpoOptionIndex,
  isApplyingOption,
  onRestoreBaseline,
  onApplyParetoOption,
}) => {
  return (
    <div className="space-y-8">
      {/* Phân vùng 1: Cấu hình tham số AI Pipeline */}
      <div>
        <SelectionTab
          glpoTargetDate={glpoTargetDate}
          setGlpoTargetDate={setGlpoTargetDate}
          glpoTargetHour={glpoTargetHour}
          setGlpoTargetHour={setGlpoTargetHour}
          glpoPenaltyPerDay={glpoPenaltyPerDay}
          setGlpoPenaltyPerDay={setGlpoPenaltyPerDay}
          glpoBonusPerDay={glpoBonusPerDay}
          setGlpoBonusPerDay={setGlpoBonusPerDay}
          glpoOvertimeMulti={glpoOvertimeMulti}
          setGlpoOvertimeMulti={setGlpoOvertimeMulti}
          glpoAddresEfficiency={glpoAddresEfficiency}
          setGlpoAddresEfficiency={setGlpoAddresEfficiency}
          glpoParetoCount={glpoParetoCount}
          setGlpoParetoCount={setGlpoParetoCount}
          glpoMcIterations={glpoMcIterations}
          setGlpoMcIterations={setGlpoMcIterations}
          glpoParetoSort={glpoParetoSort}
          setGlpoParetoSort={setGlpoParetoSort}
          isGlpoLoading={isGlpoLoading}
          handleRunAI={onRunGLPO}
        />
      </div>

      {/* Phân vùng 2: Phân tích đường biên Pareto */}
      <div>
        <EvaluationTab
          allParetoOptions={allParetoOptions}
          paretoChartType={paretoChartType}
          setParetoChartType={setParetoChartType}
          paretoBarData={paretoBarData}
          selectedGlpoOptionIndex={selectedGlpoOptionIndex}
          setSelectedGlpoOptionIndex={setSelectedGlpoOptionIndex}
          isGlpoLoading={isGlpoLoading}
          isApplyingOption={isApplyingOption}
          handleRestoreBaseline={onRestoreBaseline}
          handleApplyParetoOption={onApplyParetoOption}
        />
      </div>
    </div>
  );
};

export default ResultsPanel;


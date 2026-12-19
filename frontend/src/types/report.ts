export type AgentStepType =
  | "clone"
  | "scan"
  | "think"
  | "tool_call"
  | "report"
  | "error";

export interface AgentStep {
  type: AgentStepType | string;
  title: string;
  detail: string;
  timestamp: string;
}

export interface HealthResponse {
  status: string;
  service: string;
  db_ready: boolean;
  max_core_source_files: number;
}

export interface ReportSummary {
  id: string;
  repo_url: string;
  repo_name: string;
  status: "running" | "done" | "failed" | string;
  step_count: number;
  created_at: string;
}

export interface ReportDetail {
  id: string;
  repo_url: string;
  repo_name: string;
  status: "running" | "done" | "failed" | string;
  steps: AgentStep[];
  markdown_content: string;
  created_at: string;
}

export interface AnalyzeInitPayload {
  report_id: string;
  repo_url: string;
  repo_name: string;
  created_at: string;
}

export interface AnalyzeStepPayload {
  report_id: string;
  step: AgentStep;
}

export interface AnalyzeReportPayload {
  report_id: string;
  repo_name: string;
  repo_url: string;
  status: string;
  markdown_content: string;
}

export interface AnalyzeErrorPayload {
  report_id?: string;
  message: string;
}

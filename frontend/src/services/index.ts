import { api } from "../lib/api";
import type {
  Assessment, Certification, Company, CompanyFit, DepartmentStat, Filters, MatchList, Methodology, ModelInfo, Overview, Page,
  ImportPreview, QuickAddResult, InterventionAnalytics, InterventionDetail, InterventionListItem, KnowledgeDoc, AssistantAnswer, AssistantStatus,
  ModelVersionRec, MonitoringReport, Recommendation, RecommendationList, ResumeAnalysis, ResumeRecord, Project, ReadinessDetail, Skill, SkillGapStat, Snapshot, Student, StudentFull, StudentListItem, StudentSkill, SystemCounts, TokenResponse, User,
} from "../types";

export const authApi = {
  login: (email: string, password: string) => api.post<TokenResponse>("/auth/login", { email, password }),
  me: () => api.get<User>("/auth/me"),
};

export interface StudentQuery {
  search?: string; department?: string; batch?: number | ""; band?: string; sort?: string; order?: "asc" | "desc";
  page?: number; page_size?: number; min_readiness?: number | ""; max_readiness?: number | ""; placed?: "" | "true" | "false";
}

export const studentApi = {
  list: (q: StudentQuery) => api.get<Page<StudentListItem>>("/students", q as Record<string, string | number>),
  me: () => api.get<Student>("/students/me"),
  get: (id: number) => api.get<Student>(`/students/${id}`),
  full: (id: number) => api.get<StudentFull>(`/students/${id}/full`),
  create: (body: Record<string, unknown>) => api.post<Student>("/students", body),
  quickAdd: (body: Record<string, unknown>) => api.post<QuickAddResult>("/students/quick-add", body),
};

export const readinessApi = {
  get: (id: number) => api.get<ReadinessDetail>(`/readiness/students/${id}`),
  snapshot: (id: number) => api.post<ReadinessDetail>(`/readiness/students/${id}/snapshot`),
  history: (id: number) => api.get<Snapshot[]>(`/readiness/students/${id}/history`),
  methodology: () => api.get<Methodology>("/readiness/methodology"),
};

export const skillApi = {
  catalog: () => api.get<Skill[]>("/skills"),
  forStudent: (id: number) => api.get<StudentSkill[]>(`/skills/students/${id}`),
  add: (sid: number, body: { skill_id: number; proficiency: number; target_level: number }) => api.post<StudentSkill>(`/skills/students/${sid}`, body),
  upsert: (sid: number, skillId: number, body: { proficiency: number; target_level: number }) => api.put<StudentSkill>(`/skills/students/${sid}/${skillId}`, body),
  remove: (sid: number, skillId: number) => api.del(`/skills/students/${sid}/${skillId}`),
};

export const assessmentApi = {
  list: (studentId: number) => api.get<Assessment[]>("/assessments", { student_id: studentId }),
};

export const projectApi = {
  list: (studentId: number) => api.get<Project[]>("/projects", { student_id: studentId }),
  create: (body: Record<string, unknown>) => api.post<Project>("/projects", body),
  update: (id: number, body: Record<string, unknown>) => api.patch<Project>(`/projects/${id}`, body),
  remove: (id: number) => api.del(`/projects/${id}`),
};

export const certificationApi = {
  list: (studentId: number) => api.get<Certification[]>("/certifications", { student_id: studentId }),
  create: (body: Record<string, unknown>) => api.post<Certification>("/certifications", body),
  remove: (id: number) => api.del(`/certifications/${id}`),
};

export const companyApi = {
  list: () => api.get<Company[]>("/companies"),
  get: (id: number) => api.get<Company>(`/companies/${id}`),
  create: (body: Record<string, unknown>) => api.post<Company>("/companies", body),
  update: (id: number, body: Record<string, unknown>) => api.patch<Company>(`/companies/${id}`, body),
  remove: (id: number) => api.del(`/companies/${id}`),
  matches: (id: number, params: { only_eligible?: boolean; min_match?: number; limit?: number }) => api.get<MatchList>(`/companies/${id}/matches`, params),
  fit: (studentId: number) => api.get<CompanyFit[]>(`/companies/fit/${studentId}`),
};

export const analyticsApi = {
  overview: (department?: string, batch?: number | "") => api.get<Overview>("/analytics/overview", { department, batch }),
  departments: (batch?: number | "") => api.get<DepartmentStat[]>("/analytics/departments", { batch }),
  skillGaps: (department?: string, batch?: number | "") => api.get<SkillGapStat[]>("/analytics/skill-gaps", { department, batch, limit: 12 }),
  filters: () => api.get<Filters>("/analytics/filters"),
  system: () => api.get<SystemCounts>("/analytics/system"),
};

export const mlApi = { info: () => api.get<ModelInfo>("/ml/info") };

export const userApi = {
  list: () => api.get<User[]>("/users"),
  create: (body: Record<string, unknown>) => api.post<User>("/users", body),
  update: (id: number, body: Record<string, unknown>) => api.patch<User>(`/users/${id}`, body),
  remove: (id: number) => api.del(`/users/${id}`),
};

export const recommendationApi = {
  list: (sid: number) => api.get<RecommendationList>(`/recommendations/students/${sid}`),
  generate: (sid: number) => api.post<RecommendationList>(`/recommendations/students/${sid}/generate`),
  setStatus: (id: number, status: string) => api.patch<Recommendation>(`/recommendations/${id}`, { status }),
};

export const resumeApi = {
  list: (sid: number) => api.get<ResumeRecord[]>("/resumes", { student_id: sid }),
  upload: (file: File) => { const f = new FormData(); f.append("file", file); return api.upload<ResumeRecord>("/resumes", f); },
  analyze: (id: number, companyId?: number) => api.post<ResumeAnalysis>(`/resumes/${id}/analyze${companyId ? `?company_id=${companyId}` : ""}`),
  analyses: (id: number) => api.get<ResumeAnalysis[]>(`/resumes/${id}/analyses`),
  llmFeedback: (analysisId: number) => api.post<ResumeAnalysis>(`/resumes/analyses/${analysisId}/llm-feedback`),
  remove: (id: number) => api.del(`/resumes/${id}`),
};

export const assistantApi = {
  status: () => api.get<AssistantStatus>("/assistant/status"),
  ask: (question: string) => api.post<AssistantAnswer>("/assistant/ask", { question }),
};

export const documentApi = {
  list: () => api.get<KnowledgeDoc[]>("/documents"),
  types: () => api.get<string[]>("/documents/source-types"),
  upload: (title: string, sourceType: string, file: File) => { const f = new FormData(); f.append("title", title); f.append("source_type", sourceType); f.append("file", file); return api.upload<KnowledgeDoc>("/documents", f); },
  remove: (id: number) => api.del(`/documents/${id}`),
  reindex: () => api.post<{ chunks_indexed: number }>("/documents/reindex"),
};

export const interventionApi = {
  list: () => api.get<InterventionListItem[]>("/interventions"),
  detail: (id: number) => api.get<InterventionDetail>(`/interventions/${id}`),
  analytics: (p: { department?: string; skill?: string; batch?: number | ""; start?: string; end?: string }) => api.get<InterventionAnalytics>("/interventions/analytics", p),
  create: (body: Record<string, unknown>) => api.post<InterventionDetail>("/interventions", body),
  remove: (id: number) => api.del(`/interventions/${id}`),
  exportCsv: (p: Record<string, string | number | undefined>) => api.download("/interventions/export.csv", "intervention_analytics.csv", p),
};

export const dataApi = {
  preview: (kind: string, file: File) => { const f = new FormData(); f.append("file", file); return api.upload<ImportPreview>(`/import/${kind}/preview`, f); },
  commit: (token: string) => api.post<{ imported: number; kind: string; note: string }>("/import/commit", { token }),
  exportStudents: () => api.download("/export/students.csv", "student_readiness.csv"),
  exportGaps: (department?: string) => api.download("/export/skill-gaps.csv", "skill_gaps.csv", { department }),
  exportMatches: (companyId: number) => api.download(`/export/company-matches/${companyId}.csv`, `company_${companyId}_matches.csv`),
};

export const modelApi = {
  list: () => api.get<ModelVersionRec[]>("/ml/models"),
  train: () => api.post<ModelVersionRec>("/ml/models/train"),
  activate: (id: number) => api.post<ModelVersionRec>(`/ml/models/${id}/activate`),
  monitoring: () => api.get<MonitoringReport>("/ml/monitoring"),
};

export const outcomeApi = {
  list: (companyId: number) => api.get<{ student_id: number; student_name: string; student_code: string; status: string; applied_at: string }[]>(`/companies/${companyId}/applications`),
  set: (companyId: number, studentId: number, status: string) => api.put(`/companies/${companyId}/applications/${studentId}`, { status }),
};

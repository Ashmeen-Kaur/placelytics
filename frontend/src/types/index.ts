export type Role = "ADMIN" | "TPO" | "STUDENT" | "FACULTY";

export interface User { id: number; name: string; email: string; role: Role; is_active: boolean; created_at: string; student_pk: number | null }
export interface TokenResponse { access_token: string; token_type: string; user: User }

export interface Page<T> { items: T[]; total: number; page: number; page_size: number; pages: number }

export interface Student {
  id: number; user_id: number | null; student_id: string; name: string; department: string; batch: number; semester: number;
  cgpa: number; resume_score: number; profile_completeness: number; created_at: string; updated_at: string;
}
export interface StudentListItem extends Student {
  readiness_score: number | null; prediction_probability: number | null; prediction_label: string | null;
  readiness_band: string | null; placed: boolean;
}
export interface StudentSkill { skill_id: number; skill_name: string; category: string; proficiency: number; target_level: number; gap: number }
export interface Skill { id: number; name: string; category: string }
export interface Assessment { id: number; student_id: number; assessment_type: string; category: string; score: number; max_score: number; assessment_date: string; percentage: number }
export interface Project { id: number; student_id: number; title: string; description: string; technology_stack: string; quality_score: number }
export interface Certification { id: number; student_id: number; name: string; issuer: string; issue_date: string | null }
export interface StudentFull { student: Student; skills: StudentSkill[]; assessments: Assessment[]; projects: Project[]; certifications: Certification[] }

export interface Dimension { key: string; label: string; weight: number; value: number; contribution: number; description: string }
export interface Readiness { score: number; band: string; dimensions: Dimension[] }
export interface Prediction { probability: number | null; label: string | null; model_version: string | null; model_name?: string | null; available: boolean; message?: string | null }
export interface Contribution { feature: string; label: string; value: number | null; contribution: number; direction: "positive" | "negative" | "neutral" }
export interface Explanation { method: string; is_shap: boolean; unit: string; base_value: number; note?: string | null; contributions: Contribution[] }
export interface Snapshot { id: number; student_id: number; readiness_score: number; prediction_probability: number; prediction_label: string; model_version: string; feature_snapshot: Record<string, number | null>; created_at: string }
export interface ReadinessDetail {
  student_id: number; features: Record<string, number | null>; readiness: Readiness; prediction: Prediction;
  explanation: Explanation | null; history: Snapshot[]; computed_at: string; saved_snapshot_id: number | null;
}

export interface Company { id: number; name: string; industry: string; role: string; minimum_cgpa: number; minimum_readiness: number; scoring_weights?: Record<string, number> | null; required_skills: string[]; preferred_skills: string[]; description: string }
export interface MatchResult {
  student_id: number; student_code: string; student_name: string; department: string; batch: number; cgpa: number; eligible: boolean; cgpa_ok: boolean;
  required_matched: string[]; required_missing: string[]; preferred_matched: string[]; required_ratio: number; preferred_ratio: number;
  skill_match: number; assessment_readiness: number; project_relevance: number; meets_readiness: boolean; minimum_readiness: number;
  readiness_score: number | null; overall_match: number; rank: number | null; breakdown: Record<string, { component: number; weight: number; points: number }>;
  reasons: string[]; improvements: string[];
}
export interface CompanyFit { company: Company; match: MatchResult }
export interface MatchList { company: Company; total_candidates: number; eligible_count: number; weights: Record<string, number>; matches: MatchResult[] }

export interface Overview {
  total_students: number; current_students: number; historical_students: number; avg_readiness: number | null; avg_cgpa: number | null;
  placement_rate: number | null; placed_count: number; avg_package_lpa: number | null; ready_threshold: number; at_risk_threshold: number;
  above_ready_threshold: number; below_at_risk_threshold: number; bands: { band: string; count: number }[];
  distribution: { range: string; from: number; count: number }[];
  placement_by_batch: { batch: number; students: number; placed: number; rate: number }[];
}
export interface DepartmentStat { department: string; students: number; avg_cgpa: number | null; avg_readiness: number | null; placement_rate: number | null; historical_students: number }
export interface SkillGapStat { skill: string; category: string; students: number; avg_proficiency: number; avg_target: number; avg_gap: number; below_target: number }
export interface Filters { departments: string[]; batches: number[] }
export interface SystemCounts { users: number; users_by_role: Record<string, number>; students: number; companies: number; assessments: number; projects: number; certifications: number; placements: number; readiness_snapshots: number; skills: number }

export interface ModelMetrics { accuracy: number; precision: number; recall: number; f1: number; roc_auc: number; confusion_matrix: { tn: number; fp: number; fn: number; tp: number }; n: number }
export interface ModelInfo {
  model_version: string; selected_model: string; trained_at: string; selection_criterion: string; loaded_model_version: string | null;
  models: Record<string, { validation: ModelMetrics; test: ModelMetrics; cv_roc_auc_mean: number }>;
  feature_importance_permutation_validation: { feature: string; label: string; importance: number; std: number }[];
  dataset: { rows: number; train: number; validation: number; test: number; placement_rate: number; label: string; features: string[] };
  leakage_excluded_columns: string[]; explainability: string; xgboost_evaluated: boolean;
}
export interface Methodology { weights: Record<string, number>; descriptions: Record<string, string>; bands: Record<string, string>; note: string }

export interface Recommendation {
  id: number; student_id: number; dedupe_key: string; title: string; category: string; skill: string | null; company_id: number | null; company: string | null;
  current_value: number | null; target_value: number | null; baseline_value: number | null; gap: number; priority: number; priority_label: string;
  rationale: string; action: string; status: string; progress_change: number | null; created_at: string; updated_at: string; completed_at: string | null;
}
export interface RecommendationList { items: Recommendation[]; summary: { skill_gap_score: number | null; by_status: Record<string, number>; skills_improved_since_generated: number; note: string } }

export interface ResumeRecord { id: number; student_id: number; filename: string; size_bytes: number; pages: number; text_chars: number; extraction_status: string; extraction_message: string | null; uploaded_at: string; latest_overall: number | null }
export interface ResumeResult {
  overall: number; scores: Record<string, number | null>; weights_used: Record<string, number>; required_found: string[]; required_missing: string[];
  preferred_found: string[]; weakly_evidenced: string[]; suggestions: string[]; type: string; disclaimer: string;
}
export interface ResumeAnalysis {
  id: number; resume_id: number; company_id: number | null; target: string | null; overall: number; result: ResumeResult;
  parsed: { sections_found: string[]; detected_skills: string[]; skills_evidenced_in_projects_or_experience: string[]; education: string[]; projects: string[]; certifications: string[]; experience: string[]; links: string[]; word_count: number };
  llm_feedback: string | null; created_at: string; labels: { result: string; llm_feedback: string | null };
}

export interface AssistantStatus { available: boolean; provider: string | null; model: string | null; message: string | null }
export interface AssistantAnswer {
  answer: string; answer_source: "llm" | "database_summary"; llm: AssistantStatus; facts: { title: string; lines: string[] }[];
  sources: { n: number; document_id: number; title: string; source_type: string; page: number | null; snippet: string; score: number }[];
  warnings: string[]; labels: { facts: string; sources: string; answer: string }; disclaimer: string;
}
export interface KnowledgeDoc { id: number; title: string; source_type: string; filename: string; chunk_count: number; created_at: string }

export interface InterventionSummary {
  participants: number; with_pre: number; with_post: number; paired: number; missing_pre: number; missing_post: number; mean_pre: number | null; mean_post: number | null;
  mean_change_pp: number | null; median_change_pp: number | null; ci95_mean_change_pp: number[] | null; improved: number; declined: number; stable: number;
  stable_band_pp: number; distribution: { range: string; count: number }[]; note: string;
}
export interface InterventionGroup { participants: number; paired: number; mean_pre: number | null; mean_post: number | null; mean_change_pp: number | null; improved: number; stable: number; declined: number; [k: string]: string | number | null }
export interface InterventionAnalytics { overall: InterventionSummary; by_skill: InterventionGroup[]; by_department: InterventionGroup[]; by_intervention: InterventionGroup[]; rows: number; note: string; data_label: string }
export interface InterventionListItem { id: number; name: string; skill_category: string; department: string | null; start_date: string; end_date: string; participants: number; paired: number; mean_change_pp: number | null }
export interface InterventionDetail {
  id: number; name: string; description: string; skill_category: string; department: string | null; start_date: string; end_date: string; summary: InterventionSummary;
  by_department: InterventionGroup[]; participants: { student_id: number; student_code: string; student_name: string; department: string; pre: number | null; post: number | null; completed: boolean; attendance: number | null }[];
  comparison: { participants: InterventionSummary; comparison: InterventionSummary; difference_in_mean_change_pp: number | null; note: string } | null;
}

export interface ImportPreview { token: string | null; kind: string; total_rows: number; valid_count: number; error_count: number; errors: { row: number; field: string; message: string }[]; missing_columns: string[]; unknown_columns: string[]; sample: Record<string, unknown>[]; can_commit: boolean; transaction_rule: string }
export interface ModelVersionRec {
  id: number; version: string; algorithm: string; status: string; trained_at: string; activated_at: string | null; dataset_fingerprint: string; error: string | null;
  metrics: { validation_roc_auc: number | null; test: ModelMetrics | null; cv_roc_auc_mean: number | null; baseline_test: ModelMetrics | null; dataset: { rows: number; label: string; class_distribution: Record<string, { n: number; positive_rate: number }> } | null; all_models: Record<string, { val_auc: number; test_auc: number; test_accuracy: number }> } | null;
}
export interface MonitoringReport {
  status?: string; message?: string; overall_status?: string; active_version?: string; last_trained?: string | null; current_rows?: number; note?: string;
  thresholds?: Record<string, number>; input_quality?: { rows: number; status: string; issues: { feature: string; issue: string; count: number }[] };
  feature_drift?: { status: string; message?: string; features: { feature: string; psi: number; psi_status: string; ks_flag: boolean; reference_mean: number; current_mean: number }[] };
  prediction_drift?: { status: string; psi: number | null; message?: string };
  ground_truth_performance?: { status: string; n: number; roc_auc?: number; accuracy?: number; caveat?: string; message?: string };
}

export interface QuickAddResult {
  student: Student; readiness: ReadinessDetail; company_fit: CompanyFit[]; recommendations: Recommendation[];
  login_created: boolean; assessments_created: number; skills_added: number;
}

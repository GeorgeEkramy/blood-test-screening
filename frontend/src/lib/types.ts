/** The shapes the server answers with. */
export type Role = "admin" | "analyst";

export interface Session {
  access_token: string;
  username: string;
  role: Role;
  /** Sent once, when an account is made or its password reset. */
  recovery_code?: string | null;
}

export interface UserAccount {
  id: number;
  username: string;
  role: Role;
  active: boolean;
}

export interface AuditEvent {
  at: string;
  actor: string;
  action: string;
  detail: string;
  ip: string;
}

export type Urgency = "ok" | "watch" | "high";
export type Band = "unlikely" | "uncertain" | "likely";
export type Sex = "male" | "female";

export interface Test {
  key: string;
  name: string;
  group: "count" | "chemistry" | "confirm" | "body";
  unit: string;
  units: string[];
  male: [number | null, number | null];
  female: [number | null, number | null];
  /** How much this result moves in one healthy person, %. Null where no figure is published. */
  variation: number | null;
}

export interface Flag {
  analyte: string;
  status: "low" | "high" | "critical_low" | "critical_high";
  low: number | null;
  high: number | null;
}

export interface Finding {
  code: string;
  urgency: "high" | "watch" | "info";
  analytes: string[];
  causes: string[];
  tests: string[];
}

export interface Screen {
  target: string;
  test: string;
  probability: number;
  band: Band;
  usual: number;
  variant: "count" | "full";
  reasons: [string, number][];
}

export interface Assessment {
  urgency: Urgency;
  flags: Flag[];
  findings: Finding[];
  screens: Screen[];
  computed: Record<string, number>;
  next_tests: string[];
  /** The anaemia limit used, only when pregnancy, smoking or altitude moved it. */
  haemoglobin_limit: number | null;
}

export interface Report {
  id: number;
  person: string;
  taken_on: string;
  urgency: Urgency;
  values: Record<string, number>;
  age: number;
  male: boolean;
  pregnant: boolean;
  created_at: string;
}

export type ReportDetail = Report & { assessment: Assessment };

export interface Measured {
  cv_auc: number;
  auc: number;
  auc_interval: [number, number];
  at_low: { flagged: number; sensitivity: number; specificity: number; ppv: number };
  at_high: { flagged: number; sensitivity: number; specificity: number; ppv: number };
  /** The screen allowed to test as many people as the simple rule does. */
  at_rule_workload?: { sensitivity: number };
  groups: { group: string; people: number; cases: number; auc: number; sensitivity_at_low: number }[];
}

export interface Target {
  test: string;
  trained_on: { people: number; cases: number };
  tested_on: { people: number; cases: number };
  usual: number;
  /** Who the screen is limited to; empty for every adult. */
  only: { sex?: "female" | "male"; max_age?: number };
  baseline: { rule: string; sensitivity?: number; ppv?: number; auc?: number; flagged?: number };
  variants: Partial<Record<"count" | "full", { low: number; high: number; metrics: Measured }>>;
  rejected: Partial<Record<"count" | "full", { metrics: Measured }>>;
}

export interface Models {
  targets: Record<string, Target>;
  not_offered: Record<string, Target>;
}

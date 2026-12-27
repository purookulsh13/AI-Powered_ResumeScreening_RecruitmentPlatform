import { HttpClient, HttpErrorResponse, HttpParams } from '@angular/common/http';
import { DatePipe, NgTemplateOutlet } from '@angular/common';
import { ChangeDetectorRef, Component, DestroyRef, HostListener, OnInit, ViewChild, inject } from '@angular/core';
import { FormsModule } from '@angular/forms';

import { SelectedSkill, SkillPicker } from './skill-picker';
import { Dashboard } from './dashboard';

interface User {
  id: string;
  login_name: string;
  role: 'admin' | 'hr';
  default_theme?: Theme;
}

interface HRUser {
  id: string;
  login_name: string;
  is_active: boolean;
  real_name: string | null;
  role: 'admin' | 'hr';
  last_activity: string | null;
  work_email?: string | null;
  phone?: string | null;
  employee_id?: string | null;
  department?: string | null;
  designation?: string | null;
  manager_name?: string | null;
  manager_email?: string | null;
  office_location?: string | null;
}

interface HrEditableDetails {
  real_name: string;
  work_email: string;
  phone: string;
  employee_id: string;
  department: string;
  designation: string;
  manager_name: string;
  manager_email: string;
  office_location: string;
}

interface OwnHrProfile {
  id: string;
  login_name: string;
  full_name: string | null;
  work_email: string | null;
  phone: string | null;
  employee_id: string | null;
  department: string | null;
  designation: string | null;
  manager_name: string | null;
  manager_email: string | null;
  office_location: string | null;
  reason: string | null;
  request_status: string | null;
  requested_at: string | null;
  decided_at: string | null;
}

interface AccessRequestForm {
  full_name: string;
  work_email: string;
  phone: string;
  employee_id: string;
  department: string;
  designation: string;
  manager_name: string;
  manager_email: string;
  office_location: string;
  reason: string;
  password: string;
  password_confirmation: string;
}

type AccessRequestStatus = 'Pending' | 'Approved' | 'Rejected';

interface AccessRequest {
  id: string;
  full_name: string;
  work_email: string;
  phone: string;
  employee_id: string;
  department: string;
  designation: string;
  manager_name: string;
  manager_email: string;
  office_location: string | null;
  reason: string | null;
  status: AccessRequestStatus;
  created_at: string;
  decided_at: string | null;
}

interface AccessRequestList {
  requests: AccessRequest[];
  pending_count: number;
  domains_configured: boolean;
}

interface AdminJob {
  id: string;
  title: string;
  created_by: string | null;
  creator_login: string | null;
  is_archived: boolean;
  version: number;
  application_count: number;
  hired_count: number;
  vacancies: number | null;
}

interface AuditEvent {
  id: string;
  actor_user_id: string | null;
  action: string;
  target_type: string;
  target_id: string | null;
  changes: Record<string, string | boolean | string[]>;
  created_at: string;
  person: string;
  action_label: string;
  item: string;
  change_label: string;
}

interface AdminOverview {
  counts: { active_hr: number; inactive_hr: number; jobs: number; applications: number };
  hr_candidates: { id: string; real_name: string | null; candidate_count: number }[];
  recent_activity: AuditEvent[];
}

interface AdminReports {
  jobs_per_day: { day: string; count: number }[];
  applications_per_day: { day: string; count: number }[];
  hr_activity: { user_id: string; login_name: string; count: number }[];
  unknown_attribution: { jobs: number; applications: number };
  hr_recruitment: {
    user_id: string; login_name: string; jobs_created: number; uploads: number;
    reviews: number; current_hires: number;
  }[];
  unknown_hire_attribution: number;
}

interface PersonalAnalytics {
  jobs: number;
  applications: number;
  jobs_without_my_uploads: number;
  applications_by_status: Record<string, number>;
  applications_by_job: { job_id: string; count: number }[];
  recent_application_ids: string[];
  reviews: number;
  pending_reviews: number;
  status_changes: number;
  recent_activity: {
    kind: 'job_created' | 'resume_uploaded' | 'status_changed' | 'reviewed';
    target_id: string;
    job_title: string;
    old_status: string | null;
    new_status: string | null;
    occurred_at: string;
  }[];
}

interface JobSkill {
  id: string;
  catalog_skill_id: string;
  display_name: string;
  requirement_type: 'must_have' | 'nice_to_have';
  weight: number;
}

interface Job {
  id: string;
  title: string;
  skills: JobSkill[];
  min_experience_years: number;
  max_experience_years: number;
  vacancies: number | null;
  version: number;
  is_archived?: boolean;
}

interface JobDraft {
  title: string;
  skills: SelectedSkill[];
  minimum: number | null;
  maximum: number | null;
  vacancies: number | null;
}

interface ReviewOrder {
  formula: string;
  ordered: {
    application_id: string; display_name: string; matched_weight: string; total_weight: string;
    percentage: number; rank: number; tied: boolean;
  }[];
  needs_review: { application_id: string; display_name: string; reason: string }[];
}

interface Verification {
  state: 'verified' | 'unverified';
  source_line: string | null;
}

interface ProfileValues {
  name?: string | null;
  email?: string | null;
  phone?: string | null;
  total_experience_years?: number | null;
  skills?: string[] | null;
  experience_evidence?: string | null;
}

interface SkillMatch {
  job_skill_id: string;
  skill_name: string;
  status: 'matched' | 'not_found' | 'unverified' | 'no_readable_text';
  evidence_quote: string | null;
  verification: 'verified' | 'unverified' | null;
  source_line: string | null;
  freshness: 'Current' | 'Outdated';
}

interface CandidateSummary {
  summary_text: string;
  freshness: 'Current' | 'Outdated';
  format: 'legacy_ai' | 'deterministic';
  evidence: { id: string; skill_name: string; source_line: string }[];
}

interface Application {
  id: string;
  job_id: string;
  job_title: string;
  status: string;
  version: number;
  candidate_version: number;
  correction_version: number;
  processing_state: string;
  failure_code: string | null;
  original: ProfileValues;
  effective: ProfileValues;
  corrections: ProfileValues;
  verification: {
    name?: Verification;
    email?: Verification;
    phone?: Verification;
    experience?: Verification;
    skills?: (Verification & { value: string })[];
  };
  missing: string[];
  has_readable_text?: boolean;
  experience?: { label: string; source_line: string | null };
  matches?: SkillMatch[];
  must_have_result?: 'All must-haves found' | 'Some must-haves missing' | 'Cannot verify';
  must_have_detail?: string | null;
  automatic_matching?: {
    state: 'completed' | 'cannot_verify' | 'failed';
    error?: { code: string; message: string };
  };
  summary?: CandidateSummary | null;
  filter_skill_matches?: string[];
  filter_skill_evidence?: { name: string; source_line: string; verification: 'verified' | 'unverified' }[];
  status_history?: {
    old_status: string;
    new_status: string;
    changed_by: string;
    changed_by_login: string;
    changed_at: string;
    reason?: string | null;
  }[];
}

interface ProfileDraft {
  name: string;
  email: string;
  phone: string;
  experience: number | null;
  skills: SelectedSkill[];
}

interface ApplicationFilters {
  jobId: string;
  status: string;
  experience: string;
  skillIds: string[];
}

type UploadStatus = 'Waiting' | 'Uploading' | 'Done' | 'Needs details' | 'Extraction failed'
  | 'Matching failed' | 'Needs comparison' | 'Blocked' | 'Rejected';
interface UploadRow {
  file: File;
  status: UploadStatus;
  reason: string;
  application: Application | null;
  retry: 'extraction' | 'matching' | 'unknown' | null;
  checked: boolean;
}

type Section = 'dashboard' | 'jobs' | 'saved' | 'upload' | 'applications' | 'status' | 'profile';
type AdminSection = 'overview' | 'users' | 'jobs' | 'audit' | 'reports' | 'profile';
type Theme = 'light' | 'dark' | 'system';

@Component({
  selector: 'app-root',
  imports: [DatePipe, NgTemplateOutlet, FormsModule, SkillPicker, Dashboard],
  templateUrl: './app.html',
  styleUrl: './app.css',
})
export class App implements OnInit {
  @ViewChild('jobSkillsPicker') private jobSkillsPicker?: SkillPicker;
  @ViewChild('profileSkillsPicker') private profileSkillsPicker?: SkillPicker;
  @ViewChild('filterSkillsPicker') private filterSkillsPicker?: SkillPicker;
  private readonly http = inject(HttpClient);
  private readonly changeDetector = inject(ChangeDetectorRef);
  private readonly themeMedia = typeof window.matchMedia === 'function'
    ? window.matchMedia('(prefers-color-scheme: dark)') : null;
  private systemDark = this.themeMedia?.matches ?? false;

  user: User | null = null;
  loading = true;
  workspaceLoading = false;
  busy = false;
  error = '';
  success = '';
  stale = false;
  loginName = '';
  loginPassword = '';
  accessRequestOpen = false;
  accessRequestMode: 'loading' | 'shared' | 'standard' | 'error' = 'loading';
  private accessRequestConfigVersion = 0;
  accessRequestForm: AccessRequestForm = this.emptyAccessRequest();
  hrSearch = '';
  userTab: 'All' | 'Admins' | 'HR' | 'Pending' = 'All';
  readonly userTabs = ['All', 'Admins', 'HR', 'Pending'] as const;
  roleTarget: HRUser | null = null;
  rolePassword = '';
  requestStatus: AccessRequestStatus = 'Pending';
  readonly requestStatuses: AccessRequestStatus[] = ['Pending', 'Approved', 'Rejected'];
  accessRequests: AccessRequest[] = [];
  pendingRequestCount = 0;
  requestDomainsConfigured: boolean | null = null;
  accessRequestsLoading = false;
  accessRequestsFailed = false;
  private accessRequestsVersion = 0;
  editingHrId: string | null = null;
  editingHrDraft: HrEditableDetails = this.emptyHrDetails();
  hrUsers: HRUser[] = [];
  hrUsersFailed = false;
  private hrUsersVersion = 0;
  ownHrProfile: OwnHrProfile | null = null;
  ownHrProfileLoading = false;
  ownHrProfileFailed = false;
  hrPhoneDraft = '';
  hrOfficeDraft = '';
  private ownHrProfileVersion = 0;
  adminOverview: AdminOverview | null = null;
  adminOverviewLoading = false;
  adminOverviewFailed = false;
  private adminOverviewRequest = 0;
  adminReports: AdminReports | null = null;
  reportsLoading = false;
  reportsFailed = false;
  private reportsRequest = 0;
  adminJobs: AdminJob[] = [];
  adminJobsLoading = false;
  adminJobsFailed = false;
  auditEvents: AuditEvent[] = [];
  auditLoading = false;
  auditFailed = false;
  private auditRequest = 0;
  auditActor = '';
  auditAction = '';
  auditFrom = '';
  auditTo = '';
  auditPage = 0;
  auditHasNext = false;
  readonly auditPageSize = 25;
  readonly auditActions = ['LOGIN_SUCCESS', 'LOGIN_FAILED', 'LOGIN_BLOCKED', 'HR_CREATED',
    'HR_ACTIVATED', 'HR_DEACTIVATED', 'JOB_CREATED', 'JOB_UPDATED', 'JOB_DELETED',
    'JOB_ARCHIVED', 'JOB_RESTORED', 'RESUME_UPLOADED', 'STATUS_CHANGED', 'SETTINGS_UPDATED',
    'HIRED_LIST_VIEWED', 'HR_NAME_UPDATED', 'HR_PROFILE_UPDATED', 'HR_REQUEST_SUBMITTED',
    'HR_REQUEST_APPROVED', 'HR_REQUEST_REJECTED', 'USER_ROLE_CHANGED', 'USER_ACTIVATED', 'USER_DEACTIVATED'];
  jobs: Job[] = [];
  jobsFailed = false;
  jobSearch = '';
  jobSkillFilter = '';
  selectedJobId: string | null = null;
  showReviewOrder = false;
  reviewOrder: ReviewOrder | null = null;
  reviewOrderLoading = false;
  reviewOrderFailed = false;
  private reviewOrderRequest = 0;
  jobFormOpen = false;
  savedJobs: Job[] = [];
  savedLoading = false;
  savedFailed = false;
  private savedRequest = 0;
  editingId: string | null = null;
  editingVersion = 0;
  draft: JobDraft = this.emptyDraft();
  applications: Application[] = [];
  allApplications: Application[] = [];
  personalAnalytics: PersonalAnalytics | null = null;
  personalLoading = false;
  personalFailed = false;
  private personalRequest = 0;
  section: Section = 'dashboard';
  adminSection: AdminSection = 'overview';
  menuOpen = false;
  theme: Theme = this.readTheme();
  overviewLoading = false;
  overviewFailed = false;
  private overviewLoaded = false;
  private overviewRequest = 0;
  applicationsLoading = false;
  applicationsFailed = false;
  private applicationsRequest = 0;
  private appliedFilters: ApplicationFilters = this.emptyFilters();
  filterJobId = '';
  filterStatus = '';
  filterExperience = '';
  filterSkillDraft: SelectedSkill[] = [];
  selectedApplication: Application | null = null;
  reviewOpen = false;
  reviewLoading = false;
  reviewRecordLoading = false;
  reviewRecordFailed = false;
  private reviewRequest = 0;
  private applicationsScroll = 0;
  private restoreApplicationsScroll = false;
  uploadQueue: UploadRow[] = [];
  queueRunning = false;
  private queueStopRequested = false;
  queueJobId = '';
  uploadJobId = '';
  profileDraft: ProfileDraft = this.emptyProfileDraft();
  staleProfile = false;
  readonly statuses = ['New', 'In Review', 'Shortlisted', 'Interview', 'Offer', 'Hired', 'Not Proceeding'];
  readonly experienceLabels = ['Within range', 'Below range', 'Above range', 'Not stated / not comparable'];
  statusDraft = 'New';
  statusReasonDraft = '';
  readonly uploadStatuses: UploadStatus[] = ['Waiting', 'Uploading', 'Done', 'Needs details',
    'Extraction failed', 'Matching failed', 'Needs comparison', 'Blocked', 'Rejected'];

  constructor() {
    const onThemeChange = (event: MediaQueryListEvent) => {
      this.systemDark = event.matches;
      this.changeDetector.markForCheck();
    };
    this.themeMedia?.addEventListener('change', onThemeChange);
    inject(DestroyRef).onDestroy(() => this.themeMedia?.removeEventListener('change', onThemeChange));
  }

  @HostListener('window:beforeunload', ['$event'])
  warnBeforeUnload(event: BeforeUnloadEvent): void {
    if (this.queueRunning) {
      event.preventDefault();
      event.returnValue = '';
    }
  }

  ngOnInit(): void {
    this.http.get<User>('/api/auth/me').subscribe({
      next: (user) => {
        this.changeDetector.markForCheck();
        this.user = user;
        this.applyDefaultTheme(user.default_theme);
        this.loading = false;
        this.loadWorkspace();
      },
      error: (error: HttpErrorResponse) => {
        this.changeDetector.markForCheck();
        this.loading = false;
        if (error.status !== 401) this.showError(error);
      },
    });
  }

  signIn(): void {
    this.begin();
    this.http.post<User>('/api/auth/login', {
      login_name: this.loginName,
      password: this.loginPassword,
    }).subscribe({
      next: (user) => {
        this.changeDetector.markForCheck();
        this.user = user;
        this.applyDefaultTheme(user.default_theme);
        this.loginPassword = '';
        this.busy = false;
        this.loadWorkspace();
      },
      error: (error: HttpErrorResponse) => this.showError(error),
    });
  }

  private emptyAccessRequest(): AccessRequestForm {
    return {
      full_name: '', work_email: '', phone: '', employee_id: '', department: '', designation: '',
      manager_name: '', manager_email: '', office_location: '', reason: '', password: '',
      password_confirmation: '',
    };
  }

  openAccessRequest(): void {
    this.accessRequestOpen = true;
    this.error = '';
    this.success = '';
    this.loadAccessRequestConfig();
  }

  loadAccessRequestConfig(): void {
    const version = ++this.accessRequestConfigVersion;
    this.accessRequestMode = 'loading';
    this.http.get<{ shared_demo_limit: boolean }>('/api/access-request-config').subscribe({
      next: (config) => {
        if (version !== this.accessRequestConfigVersion) return;
        this.accessRequestMode = typeof config?.shared_demo_limit === 'boolean'
          ? (config.shared_demo_limit ? 'shared' : 'standard') : 'error';
        this.changeDetector.markForCheck();
      },
      error: () => {
        if (version !== this.accessRequestConfigVersion) return;
        this.accessRequestMode = 'error';
        this.changeDetector.markForCheck();
      },
    });
  }

  submitAccessRequest(): void {
    if (this.accessRequestMode !== 'shared' && this.accessRequestMode !== 'standard') return;
    this.begin();
    this.http.post<{ message: string }>('/api/access-requests', this.accessRequestForm).subscribe({
      next: (result) => {
        this.accessRequestForm = this.emptyAccessRequest();
        this.accessRequestOpen = false;
        this.busy = false;
        this.success = result.message;
        this.changeDetector.markForCheck();
      },
      error: (error: HttpErrorResponse) => this.showError(error),
    });
  }

  cancelAccessRequest(): void {
    this.accessRequestConfigVersion++;
    this.accessRequestForm = this.emptyAccessRequest();
    this.accessRequestOpen = false;
    this.error = '';
  }

  signOut(): void {
    if (this.queueRunning) return;
    this.cancelRoleChange();
    this.begin();
    this.http.post('/api/auth/logout', {}).subscribe({
      next: () => {
        this.changeDetector.markForCheck();
        this.user = null;
        this.hrUsers = [];
        this.hrUsersVersion++;
        this.adminOverview = null;
        this.adminOverviewRequest++;
        this.adminOverviewLoading = false;
        this.adminOverviewFailed = false;
        this.adminReports = null;
        this.reportsRequest++;
        this.reportsLoading = false;
        this.reportsFailed = false;
        this.hrSearch = '';
        this.accessRequests = [];
        this.accessRequestsVersion++;
        this.pendingRequestCount = 0;
        this.requestDomainsConfigured = null;
        this.requestStatus = 'Pending';
        this.editingHrId = null;
        this.editingHrDraft = this.emptyHrDetails();
        this.ownHrProfile = null;
        this.ownHrProfileVersion++;
        this.hrPhoneDraft = '';
        this.hrOfficeDraft = '';
        this.adminJobs = [];
        this.adminJobsLoading = false;
        this.adminJobsFailed = false;
        this.auditEvents = [];
        this.auditRequest++;
        this.auditLoading = false;
        this.auditFailed = false;
        this.auditActor = '';
        this.auditAction = '';
        this.auditFrom = '';
        this.auditTo = '';
        this.jobs = [];
        this.jobsFailed = false;
        this.jobSearch = '';
        this.jobSkillFilter = '';
        this.selectedJobId = null;
        this.resetReviewOrder();
        this.savedJobs = [];
        this.savedRequest++;
        this.savedLoading = false;
        this.savedFailed = false;
        this.applications = [];
        this.allApplications = [];
        this.personalAnalytics = null;
        this.personalRequest++;
        this.personalLoading = false;
        this.personalFailed = false;
        this.section = 'dashboard';
        this.adminSection = 'overview';
        this.menuOpen = false;
        this.overviewRequest++;
        this.overviewLoading = false;
        this.overviewFailed = false;
        this.overviewLoaded = false;
        this.applicationsRequest++;
        this.applicationsLoading = false;
        this.applicationsFailed = false;
        this.resetFilters();
        this.reviewRequest++;
        this.reviewOpen = false;
        this.reviewLoading = false;
        this.reviewRecordLoading = false;
        this.reviewRecordFailed = false;
        this.selectedApplication = null;
        this.clearUploadQueue();
        this.cancelEdit();
        this.busy = false;
        this.success = 'Signed out.';
      },
      error: (error: HttpErrorResponse) => this.showError(error),
    });
  }

  loadWorkspace(): void {
    if (this.user?.role === 'admin') {
      this.loadHR();
      this.loadAdminOverview();
      this.loadAccessRequests();
    }
    if (this.user?.role === 'hr') {
      this.loadJobs();
      this.loadApplications();
      this.loadPersonalAnalytics();
    }
  }

  navigateAdmin(section: AdminSection): void {
    this.cancelRoleChange();
    this.adminSection = section;
    this.menuOpen = false;
    if (section === 'overview') this.loadAdminOverview();
    if (section === 'jobs') this.loadAdminJobs();
    if (section === 'audit') this.loadAudit();
    if (section === 'reports') this.loadReports();
  }

  loadReports(): void {
    const requestId = ++this.reportsRequest;
    this.reportsLoading = true;
    this.reportsFailed = false;
    this.http.get<AdminReports>('/api/admin/reports').subscribe({
      next: (reports) => {
        if (requestId !== this.reportsRequest) return;
        this.adminReports = reports;
        this.reportsLoading = false;
        this.changeDetector.markForCheck();
      },
      error: (error: HttpErrorResponse) => {
        if (requestId !== this.reportsRequest) return;
        this.reportsLoading = false;
        this.reportsFailed = true;
        this.showError(error);
      },
    });
  }

  loadPersonalAnalytics(): void {
    const requestId = ++this.personalRequest;
    this.personalLoading = true;
    this.personalFailed = false;
    this.http.get<PersonalAnalytics>('/api/me/recruitment-analytics').subscribe({
      next: (analytics) => {
        if (requestId !== this.personalRequest) return;
        this.personalAnalytics = analytics;
        this.personalLoading = false;
        this.changeDetector.markForCheck();
      },
      error: (error: HttpErrorResponse) => {
        if (requestId !== this.personalRequest) return;
        this.personalLoading = false;
        this.personalFailed = true;
        this.showError(error);
      },
    });
  }

  retryPersonalAnalytics(): void {
    this.error = '';
    this.loadPersonalAnalytics();
  }

  reviewDashboardApplication(id: string): void {
    this.openApplication(id);
  }

  dashboardSessionExpired(error: HttpErrorResponse): void {
    this.showError(error);
  }

  loadAdminOverview(): void {
    const requestId = ++this.adminOverviewRequest;
    this.adminOverviewLoading = true;
    this.adminOverviewFailed = false;
    this.http.get<AdminOverview>('/api/admin/overview').subscribe({
      next: (overview) => {
        if (requestId !== this.adminOverviewRequest) return;
        this.adminOverview = overview;
        this.adminOverviewLoading = false;
        this.changeDetector.markForCheck();
      },
      error: (error: HttpErrorResponse) => {
        if (requestId !== this.adminOverviewRequest) return;
        this.adminOverviewLoading = false;
        this.adminOverviewFailed = true;
        this.showError(error);
      },
    });
  }

  loadAudit(resetPage = true): void {
    if (resetPage) this.auditPage = 0;
    let params = new HttpParams();
    params = params.set('limit', this.auditPageSize + 1).set('offset', this.auditPage * this.auditPageSize);
    if (this.auditActor) params = params.set('actor_id', this.auditActor);
    if (this.auditAction) params = params.set('action', this.auditAction);
    if (this.auditFrom) params = params.set('date_from', this.auditFrom);
    if (this.auditTo) params = params.set('date_to', this.auditTo);
    const requestId = ++this.auditRequest;
    this.error = '';
    this.auditLoading = true;
    this.auditFailed = false;
    this.http.get<AuditEvent[]>('/api/admin/audit', { params }).subscribe({
      next: (events) => {
        if (requestId !== this.auditRequest) return;
        this.auditHasNext = events.length > this.auditPageSize;
        this.auditEvents = events.slice(0, this.auditPageSize);
        this.auditLoading = false;
        this.changeDetector.markForCheck();
      },
      error: (error: HttpErrorResponse) => {
        if (requestId !== this.auditRequest) return;
        this.auditLoading = false;
        this.auditFailed = true;
        this.showError(error);
      },
    });
  }

  clearAuditFilters(): void {
    this.auditActor = '';
    this.auditAction = '';
    this.auditFrom = '';
    this.auditTo = '';
    this.loadAudit();
  }

  changeAuditPage(delta: number): void {
    this.auditPage += delta;
    this.loadAudit(false);
  }

  actionLabel(action: string): string {
    return action.toLowerCase().replaceAll('_', ' ');
  }

  loadAdminJobs(): void {
    this.error = '';
    this.stale = false;
    this.adminJobsLoading = true;
    this.adminJobsFailed = false;
    this.http.get<AdminJob[]>('/api/admin/jobs').subscribe({
      next: (jobs) => {
        this.adminJobs = jobs;
        this.adminJobsLoading = false;
        this.changeDetector.markForCheck();
      },
      error: (error: HttpErrorResponse) => {
        this.adminJobsLoading = false;
        this.adminJobsFailed = true;
        this.showError(error);
      },
    });
  }

  setArchived(job: AdminJob): void {
    this.begin();
    this.http.patch<AdminJob>(`/api/admin/jobs/${job.id}/archive`, {
      is_archived: !job.is_archived, expected_version: job.version,
    }).subscribe({
      next: (updated) => {
        this.adminJobs = this.adminJobs.map((item) => item.id === updated.id ? updated : item);
        this.busy = false;
        this.success = updated.is_archived ? 'Job archived.' : 'Job restored.';
        this.changeDetector.markForCheck();
      },
      error: (error: HttpErrorResponse) => this.showError(error),
    });
  }

  loadHR(): void {
    const version = ++this.hrUsersVersion;
    this.workspaceLoading = true;
    this.hrUsersFailed = false;
    this.http.get<HRUser[]>('/api/admin/users').subscribe({
      next: (users) => {
        if (version !== this.hrUsersVersion) return;
        this.changeDetector.markForCheck(); this.hrUsers = users; this.workspaceLoading = false;
      },
      error: (error: HttpErrorResponse) => {
        if (version !== this.hrUsersVersion) return;
        this.workspaceLoading = false; this.hrUsersFailed = true; this.showError(error);
      },
    });
  }

  loadAccessRequests(status: AccessRequestStatus = this.requestStatus): void {
    this.requestStatus = status;
    const version = ++this.accessRequestsVersion;
    this.accessRequestsLoading = true;
    this.accessRequestsFailed = false;
    this.http.get<AccessRequestList>('/api/admin/access-requests', {
      params: new HttpParams().set('status', status),
    }).subscribe({
      next: (result) => {
        if (version !== this.accessRequestsVersion) return;
        this.accessRequests = result.requests;
        this.pendingRequestCount = result.pending_count;
        this.requestDomainsConfigured = result.domains_configured;
        this.accessRequestsLoading = false;
        this.changeDetector.markForCheck();
      },
      error: (error: HttpErrorResponse) => {
        if (version !== this.accessRequestsVersion) return;
        this.accessRequestsLoading = false;
        this.accessRequestsFailed = true;
        this.requestDomainsConfigured = null;
        this.showError(error);
      },
    });
  }

  decideAccessRequest(request: Pick<AccessRequest, 'id' | 'full_name'>, decision: 'Approve' | 'Reject'): void {
    if (!window.confirm(`Have you verified ${request.full_name}? ${decision} this request?`)) return;
    this.begin();
    this.http.post(`/api/admin/access-requests/${request.id}/decision`, { decision, verified: true }).subscribe({
      next: () => {
        this.busy = false;
        this.success = `Request ${decision === 'Approve' ? 'approved' : 'rejected'}.`;
        this.loadAccessRequests();
        this.loadHR();
        this.changeDetector.markForCheck();
      },
      error: (error: HttpErrorResponse) => this.showError(error),
    });
  }

  setActive(account: HRUser, active: boolean): void {
    if (!active && account.id === this.user?.id) return;
    if (!active && !window.confirm(`Deactivate ${account.real_name || account.login_name}?`)) return;
    this.begin();
    this.http.patch(`/api/admin/users/${account.id}/active`, { is_active: active }).subscribe({
      next: () => {
        this.changeDetector.markForCheck();
        this.busy = false;
        this.success = active ? 'Account activated.' : 'Account deactivated.';
        this.loadHR();
      },
      error: (error: HttpErrorResponse) => this.showError(error),
    });
  }

  get filteredHrUsers(): HRUser[] {
    const search = this.hrSearch.trim().toLocaleLowerCase();
    return this.hrUsers.filter((account) =>
      (this.userTab === 'All' || (this.userTab === 'Admins' && account.role === 'admin')
        || (this.userTab === 'HR' && account.role === 'hr'))
      && (account.real_name || '').toLocaleLowerCase().includes(search));
  }

  startRoleChange(account: HRUser): void {
    if (account.id === this.user?.id || (account.role === 'hr' && !account.is_active)) return;
    this.rolePassword = '';
    this.roleTarget = account;
    this.error = '';
  }

  cancelRoleChange(): void {
    this.rolePassword = '';
    this.roleTarget = null;
  }

  confirmRoleChange(): void {
    const target = this.roleTarget;
    if (!target || !this.rolePassword) return;
    const password = this.rolePassword;
    this.rolePassword = '';
    this.begin();
    this.http.patch(`/api/admin/users/${target.id}/role`, {
      role: target.role === 'hr' ? 'admin' : 'hr', password, confirmed: true,
    }).subscribe({
      next: () => {
        this.cancelRoleChange();
        this.busy = false;
        this.success = 'Account role changed; its sessions have ended.';
        this.loadHR();
        this.changeDetector.markForCheck();
      },
      error: (error: HttpErrorResponse) => {
        this.cancelRoleChange();
        if (error.status === 401 && error.error?.error?.code === 'INVALID_CREDENTIALS') {
          this.busy = false;
          this.error = 'Incorrect password. The role was not changed.';
          this.changeDetector.markForCheck();
        } else {
          this.showError(error);
        }
      },
    });
  }

  initials(name: string | null): string {
    return name ? name.trim().split(/\s+/).slice(0, 2).map((part) => part[0]).join('').toUpperCase() : '?';
  }

  private emptyHrDetails(): HrEditableDetails {
    return {
      real_name: '', work_email: '', phone: '', employee_id: '', department: '', designation: '',
      manager_name: '', manager_email: '', office_location: '',
    };
  }

  editHrDetails(account: HRUser): void {
    this.editingHrId = account.id;
    this.editingHrDraft = {
      real_name: account.real_name ?? '', work_email: account.work_email ?? '', phone: account.phone ?? '',
      employee_id: account.employee_id ?? '', department: account.department ?? '',
      designation: account.designation ?? '', manager_name: account.manager_name ?? '',
      manager_email: account.manager_email ?? '', office_location: account.office_location ?? '',
    };
  }

  saveHrDetails(account: HRUser): void {
    const fields: (keyof HrEditableDetails)[] = [
      'real_name', 'work_email', 'phone', 'employee_id', 'department', 'designation',
      'manager_name', 'manager_email', 'office_location',
    ];
    const changes: Partial<Record<keyof HrEditableDetails, string | null>> = {};
    for (const field of fields) {
      const value = this.editingHrDraft[field].trim();
      if (value !== (account[field] ?? '')) changes[field] = field === 'office_location' && !value ? null : value;
    }
    if (!Object.keys(changes).length) {
      this.editingHrId = null;
      return;
    }
    this.begin();
    this.http.patch(`/api/admin/hr-users/${account.id}`, changes).subscribe({
      next: () => {
        this.editingHrId = null;
        this.editingHrDraft = this.emptyHrDetails();
        this.busy = false;
        this.success = 'HR details updated.';
        this.loadHR();
        this.changeDetector.markForCheck();
      },
      error: (error: HttpErrorResponse) => this.showError(error),
    });
  }

  loadOwnHrProfile(): void {
    const version = ++this.ownHrProfileVersion;
    this.ownHrProfileLoading = true;
    this.ownHrProfileFailed = false;
    this.http.get<OwnHrProfile>('/api/me/hr-profile').subscribe({
      next: (profile) => {
        if (version !== this.ownHrProfileVersion) return;
        this.ownHrProfile = profile;
        this.hrPhoneDraft = profile.phone ?? '';
        this.hrOfficeDraft = profile.office_location ?? '';
        this.ownHrProfileLoading = false;
        this.changeDetector.markForCheck();
      },
      error: (error: HttpErrorResponse) => {
        if (version !== this.ownHrProfileVersion) return;
        this.ownHrProfileLoading = false;
        this.ownHrProfileFailed = true;
        this.showError(error);
      },
    });
  }

  saveOwnHrProfile(): void {
    this.begin();
    this.http.patch<OwnHrProfile>('/api/me/hr-profile', {
      phone: this.hrPhoneDraft, office_location: this.hrOfficeDraft,
    }).subscribe({
      next: (profile) => {
        this.ownHrProfile = profile;
        this.hrPhoneDraft = profile.phone ?? '';
        this.hrOfficeDraft = profile.office_location ?? '';
        this.busy = false;
        this.success = 'Profile updated.';
        this.changeDetector.markForCheck();
      },
      error: (error: HttpErrorResponse) => this.showError(error),
    });
  }

  loadJobs(updateEditingVersion = false): void {
    this.workspaceLoading = true;
    this.jobsFailed = false;
    this.http.get<Job[]>('/api/jobs').subscribe({
      next: (jobs) => {
        this.changeDetector.markForCheck();
        this.jobs = jobs;
        this.workspaceLoading = false;
        if (updateEditingVersion && this.editingId) {
          const current = jobs.find((job) => job.id === this.editingId);
          if (current) {
            this.editingVersion = current.version;
            this.stale = false;
            this.error = '';
            this.success = 'Latest job loaded below. Your unsaved form is preserved; review it before saving.';
          } else {
            this.error = 'This job no longer exists. Your unsaved form is preserved.';
          }
        } else if (updateEditingVersion) {
          this.stale = false;
          this.error = '';
          this.success = 'Latest jobs loaded.';
        }
      },
      error: (error: HttpErrorResponse) => {
        this.workspaceLoading = false;
        this.jobsFailed = true;
        this.showError(error);
      },
    });
  }

  get jobSkillOptions(): { id: string; name: string }[] {
    const skills = new Map<string, string>();
    for (const job of this.jobs) {
      for (const skill of job.skills) skills.set(skill.catalog_skill_id, skill.display_name);
    }
    return Array.from(skills, ([id, name]) => ({ id, name })).sort((a, b) => a.name.localeCompare(b.name));
  }

  get filteredJobs(): Job[] {
    const search = this.jobSearch.trim().toLocaleLowerCase();
    return this.jobs.filter((job) =>
      job.title.toLocaleLowerCase().includes(search)
      && (!this.jobSkillFilter || job.skills.some((skill) => skill.catalog_skill_id === this.jobSkillFilter)),
    );
  }

  get selectedJob(): Job | undefined {
    return this.jobs.find((job) => job.id === this.selectedJobId);
  }

  get jobFiltersActive(): boolean {
    return !!(this.jobSearch.trim() || this.jobSkillFilter);
  }

  get applicationCountsUnavailable(): boolean {
    return this.overviewFailed || !this.overviewLoaded;
  }

  applicationCount(jobId: string): number {
    return this.personalAnalytics?.applications_by_job.find((item) => item.job_id === jobId)?.count ?? 0;
  }

  clearJobFilters(): void {
    this.jobSearch = '';
    this.jobSkillFilter = '';
  }

  selectJob(job: Job): void {
    this.resetReviewOrder();
    this.selectedJobId = job.id;
  }

  toggleReviewOrder(): void {
    if (this.showReviewOrder) {
      this.resetReviewOrder();
      return;
    }
    this.showReviewOrder = true;
    this.loadReviewOrder();
  }

  loadReviewOrder(): void {
    const jobId = this.selectedJobId;
    if (!jobId || !this.showReviewOrder) return;
    const requestId = ++this.reviewOrderRequest;
    this.reviewOrder = null;
    this.reviewOrderLoading = true;
    this.reviewOrderFailed = false;
    this.error = '';
    this.http.get<ReviewOrder>(`/api/jobs/${jobId}/review-order`).subscribe({
      next: (result) => {
        if (requestId !== this.reviewOrderRequest) return;
        this.reviewOrder = result;
        this.reviewOrderLoading = false;
        this.changeDetector.markForCheck();
      },
      error: (error: HttpErrorResponse) => {
        if (requestId !== this.reviewOrderRequest) return;
        this.reviewOrderLoading = false;
        this.reviewOrderFailed = true;
        this.showError(error);
      },
    });
  }

  private resetReviewOrder(): void {
    this.reviewOrderRequest++;
    this.showReviewOrder = false;
    this.reviewOrder = null;
    this.reviewOrderLoading = false;
    this.reviewOrderFailed = false;
  }

  createJob(): void {
    this.cancelEdit();
    this.resetReviewOrder();
    this.selectedJobId = null;
    this.jobFormOpen = true;
  }

  edit(job: Job): void {
    this.resetReviewOrder();
    this.jobSkillsPicker?.resetSearch();
    this.jobFormOpen = true;
    this.editingId = job.id;
    this.editingVersion = job.version;
    this.draft = {
      title: job.title,
      skills: job.skills.map((skill) => ({
        catalogSkillId: skill.catalog_skill_id, displayName: skill.display_name,
        requirementType: skill.requirement_type, weight: skill.weight,
      })),
      minimum: job.min_experience_years,
      maximum: job.max_experience_years,
      vacancies: job.vacancies ?? null,
    };
    this.error = '';
    this.success = '';
    this.stale = false;
  }

  cancelEdit(): void {
    this.jobSkillsPicker?.resetSearch();
    this.editingId = null;
    this.editingVersion = 0;
    this.draft = this.emptyDraft();
    this.jobFormOpen = false;
    this.stale = false;
  }

  saveJob(): void {
    this.begin();
    if (this.jobSkillsPicker?.hasUnconfirmedInput) {
      this.busy = false;
      this.error = 'Select or clear the typed skill before saving.';
      return;
    }
    if (!this.draft.skills.length) {
      this.busy = false;
      this.error = 'Select at least one skill.';
      return;
    }
    if (this.draft.skills.some((skill) => !skill.catalogSkillId)) {
      this.busy = false;
      this.error = 'Select each required skill from the catalog.';
      return;
    }
    if (this.draft.skills.some((skill) => skill.weight === null || !Number.isFinite(skill.weight) || skill.weight <= 0)) {
      this.busy = false;
      this.error = 'Each skill must have a positive weight.';
      return;
    }
    if (this.draft.vacancies !== null
      && (!Number.isSafeInteger(this.draft.vacancies) || this.draft.vacancies <= 0)) {
      this.busy = false;
      this.error = 'Vacancies must be a positive whole number no greater than 9007199254740991.';
      return;
    }
    const body = {
      title: this.draft.title,
      skills: this.draft.skills.map((skill) => ({
        catalog_skill_id: skill.catalogSkillId, requirement_type: skill.requirementType, weight: skill.weight,
      })),
      min_experience_years: this.draft.minimum,
      max_experience_years: this.draft.maximum,
      vacancies: this.draft.vacancies,
    };
    const request = this.editingId
      ? this.http.patch(`/api/jobs/${this.editingId}`, { ...body, expected_version: this.editingVersion })
      : this.http.post('/api/jobs', body);
    request.subscribe({
      next: () => {
        this.changeDetector.markForCheck();
        this.busy = false;
        this.success = this.editingId ? 'Job updated.' : 'Job created.';
        this.cancelEdit();
        this.loadJobs();
        this.loadPersonalAnalytics();
      },
      error: (error: HttpErrorResponse) => this.showError(error),
    });
  }

  deleteJob(job: Job): void {
    if (!window.confirm(`Delete "${job.title}"? This is only allowed if it has no applications.`)) return;
    this.begin();
    this.http.delete(`/api/jobs/${job.id}`, { body: { expected_version: job.version } }).subscribe({
      next: () => {
        this.changeDetector.markForCheck();
        this.busy = false;
        this.success = 'Job deleted.';
        if (this.selectedJobId === job.id) this.selectedJobId = null;
        this.savedJobs = this.savedJobs.filter((saved) => saved.id !== job.id);
        if (this.editingId === job.id) this.cancelEdit();
        this.loadJobs();
        this.loadPersonalAnalytics();
      },
      error: (error: HttpErrorResponse) => this.showError(error),
    });
  }

  selectFiles(event: Event): void {
    const input = event.target;
    if (input instanceof HTMLInputElement) {
      this.addFiles(Array.from(input.files ?? []));
      input.value = '';
    }
  }

  dropFiles(event: DragEvent): void {
    event.preventDefault();
    if (!this.queueRunning) this.addFiles(Array.from(event.dataTransfer?.files ?? []));
  }

  addFiles(files: File[]): void {
    if (this.queueRunning) return;
    this.error = '';
    let omitted = 0;
    for (const file of files) {
      if (this.uploadQueue.some((row) => row.file.name === file.name && row.file.size === file.size
          && row.file.lastModified === file.lastModified)) continue;
      if (this.uploadQueue.length >= 10) { omitted++; continue; }
      let reason = '';
      if (!file.name.toLowerCase().endsWith('.pdf') || (file.type && file.type !== 'application/pdf')) {
        reason = 'Choose a PDF file.';
      } else if (file.size === 0) {
        reason = 'The PDF is empty.';
      } else if (file.size > 20 * 1024 * 1024) {
        reason = 'The PDF must be no larger than 20 MB.';
      }
      this.uploadQueue.push({ file, status: reason ? 'Rejected' : 'Waiting', reason,
        application: null, retry: null, checked: false });
    }
    if (omitted) this.error = `Up to 10 files are allowed. ${omitted} file(s) were not added.`;
  }

  get processedUploads(): number {
    return this.uploadQueue.filter((row) => row.status !== 'Waiting' && row.status !== 'Uploading').length;
  }

  uploadCount(status: UploadStatus): number {
    return this.uploadQueue.filter((row) => row.status === status).length;
  }

  fileSize(bytes: number): string {
    if (bytes < 1024) return `${bytes} B`;
    if (bytes < 1024 * 1024) return `${(bytes / 1024).toFixed(1)} KB`;
    return `${(bytes / (1024 * 1024)).toFixed(1)} MB`;
  }

  clearUploadQueue(): void {
    if (this.queueRunning) return;
    this.uploadQueue = [];
    this.queueJobId = '';
    this.queueStopRequested = false;
  }

  uploadResume(): void {
    if (this.queueRunning) return;
    if (!this.uploadJobId || !this.uploadQueue.some((row) => row.status === 'Waiting')) {
      this.error = 'Choose a job and at least one valid PDF file.';
      return;
    }
    this.queueJobId = this.uploadJobId;
    this.queueRunning = true;
    this.queueStopRequested = false;
    this.error = '';
    this.success = '';
    this.processNextUpload();
  }

  private processNextUpload(): void {
    const row = this.queueStopRequested ? undefined : this.uploadQueue.find((item) => item.status === 'Waiting');
    if (!row) {
      this.queueRunning = false;
      this.queueStopRequested = false;
      this.changeDetector.markForCheck();
      if (this.user && this.uploadQueue.some((item) => item.application)) {
        this.loadApplications();
        if (this.section === 'dashboard' || this.section === 'jobs') this.loadPersonalAnalytics();
      }
      return;
    }
    row.status = 'Uploading';
    row.reason = '';
    const applicationId = row.application?.id;
    const retry = row.retry;
    const form = new FormData();
    const file = row.file.type ? row.file : new File([row.file], row.file.name, {
      type: 'application/pdf', lastModified: row.file.lastModified,
    });
    form.append('file', file);
    const request = applicationId
      ? this.http.post<Application>(retry === 'matching'
        ? `/api/applications/${applicationId}/matching`
        : `/api/applications/${applicationId}/extraction/retry`, {})
      : this.http.post<Application>(`/api/jobs/${this.queueJobId}/applications`, form);
    request.subscribe({
      next: (application) => {
        this.changeDetector.markForCheck();
        row.application = application;
        row.retry = null;
        if (application.processing_state === 'COMPLETED') {
          if (application.automatic_matching?.state === 'failed') {
            row.status = 'Matching failed';
            row.retry = 'matching';
            row.reason = application.automatic_matching.error?.message ?? 'Skill comparison failed. Retry comparison.';
          } else if (retry === 'extraction' && application.has_readable_text
              && (!application.matches?.length || application.matches.some((match) => match.freshness === 'Outdated'))) {
            row.status = 'Needs comparison';
            row.retry = 'matching';
            row.reason = 'Extraction changed. Retry skill comparison.';
          } else {
            row.status = application.missing.length ? 'Needs details' : 'Done';
            row.reason = application.missing.length ? `Missing: ${application.missing.join(', ')}.` : '';
          }
        } else if (application.processing_state === 'NO_READABLE_TEXT') {
          row.status = 'Needs details';
          row.reason = 'No readable text; the PDF may be scanned. Enter details manually.';
        } else {
          row.status = 'Extraction failed';
          row.retry = 'extraction';
          const reasons: Record<string, string> = {
            AI_QUOTA: 'The AI service quota or rate limit was reached. Retry extraction later.',
            AI_ACCESS: 'AI access failed. Check Gemini configuration and retry extraction.',
            AI_NOT_CONFIGURED: 'Gemini is not configured. Configure it and retry extraction.',
            EXTRACTION_FAILED: 'Extraction failed. Retry extraction or enter details manually.',
          };
          row.reason = reasons[application.failure_code ?? application.processing_state]
            ?? `Extraction could not complete (${application.processing_state}). Review or retry.`;
        }
        this.processNextUpload();
      },
      error: (error: HttpErrorResponse) => {
        this.changeDetector.markForCheck();
        if (error.status === 401) {
          row.status = applicationId ? (retry === 'matching' ? 'Matching failed' : 'Extraction failed') : 'Waiting';
          row.retry = applicationId ? (retry === 'matching' ? 'matching' : 'extraction') : null;
          row.reason = 'Session expired. Sign in to continue.';
          this.queueRunning = false;
          this.queueStopRequested = false;
          this.showError(error);
          return;
        }
        const detail: unknown = error.error?.error;
        const code = typeof detail === 'object' && detail !== null && 'code' in detail ? detail.code : null;
        const message = typeof detail === 'object' && detail !== null && 'message' in detail
          && typeof detail.message === 'string' ? detail.message : 'The request could not be completed.';
        if (error.status === 409 && (code === 'DUPLICATE_APPLICATION' || code === 'ACTIVE_APPLICATION'
            || code === 'JOB_ARCHIVED'
            || code === 'EMAIL_ALREADY_IN_USE')) {
          row.status = 'Blocked';
          row.reason = message;
          row.retry = null;
        } else if (error.status === 0 || error.status === 429 || error.status >= 500) {
          row.status = applicationId ? (retry === 'matching' ? 'Matching failed' : 'Extraction failed') : 'Blocked';
          row.retry = applicationId ? (retry === 'matching' ? 'matching' : 'extraction') : 'unknown';
          row.checked = false;
          row.reason = applicationId
            ? `The ${retry === 'matching' ? 'comparison' : 'extraction'} request did not complete. Review or retry the saved application.`
            : 'Upload outcome unknown. Check Applications for this job before retrying.';
        } else if (applicationId && retry === 'matching') {
          row.status = 'Matching failed';
          row.reason = message;
          row.retry = 'matching';
        } else {
          row.status = 'Rejected';
          row.reason = message;
          row.retry = applicationId ? (retry === 'matching' ? 'matching' : 'extraction') : null;
        }
        this.processNextUpload();
      },
    });
  }

  checkUploadApplications(row: UploadRow): void {
    if (this.queueRunning) return;
    this.navigate('applications');
    this.resetFilters();
    this.filterJobId = this.queueJobId;
    this.appliedFilters = { ...this.emptyFilters(), jobId: this.queueJobId };
    this.success = 'Check all applications for this job. If the application exists, review it and retry extraction there.';
    this.loadApplications(() => { row.checked = true; });
  }

  retryUpload(row: UploadRow): void {
    if (this.queueRunning || !row.retry) return;
    if (row.retry === 'unknown') {
      if (!row.checked || !window.confirm('Have you checked Applications and confirmed no application was created?')) return;
    }
    row.status = 'Waiting';
    row.reason = '';
    this.uploadResume();
  }

  reviewUpload(row: UploadRow): void {
    if (!row.application || this.queueRunning) return;
    this.openApplication(row.application.id);
  }

  loadApplications(onSuccess?: () => void): void {
    let params = new HttpParams();
    if (this.appliedFilters.jobId) params = params.set('job_id', this.appliedFilters.jobId);
    if (this.appliedFilters.status) params = params.set('status', this.appliedFilters.status);
    if (this.appliedFilters.experience) params = params.set('experience', this.appliedFilters.experience);
    for (const id of this.appliedFilters.skillIds) params = params.append('skill_id', id);
    const requestId = ++this.applicationsRequest;
    this.applicationsLoading = true;
    this.applicationsFailed = false;
    this.http.get<Application[]>('/api/applications', { params }).subscribe({
      next: (applications) => {
        if (requestId !== this.applicationsRequest) return;
        this.changeDetector.markForCheck();
        this.applications = applications;
        if (!this.filtersActive) {
          this.overviewRequest++;
          this.allApplications = applications;
          this.overviewLoading = false;
          this.overviewFailed = false;
          this.overviewLoaded = true;
        }
        this.applicationsLoading = false;
        this.restoreListScroll();
        onSuccess?.();
      },
      error: (error: HttpErrorResponse) => {
        if (requestId !== this.applicationsRequest) return;
        this.applicationsLoading = false;
        this.applicationsFailed = true;
        if (!this.filtersActive) this.overviewFailed = true;
        this.showError(error);
        this.restoreListScroll();
      },
    });
  }

  get filtersActive(): boolean {
    const filters = this.appliedFilters;
    return !!(filters.jobId || filters.status || filters.experience || filters.skillIds.length);
  }

  navigate(section: Section): void {
    if (this.section === 'upload' && section !== 'upload' && this.queueRunning) {
      if (!window.confirm('Leave upload? The queue will stop after the current file finishes.')) return;
      this.queueStopRequested = true;
    }
    if (this.reviewOpen) {
      if (section === 'applications') {
        this.backToApplications();
        return;
      }
      if (this.busy || !this.confirmLeaveReview()) return;
      this.reviewRequest++;
      this.reviewOpen = false;
      this.reviewLoading = false;
      this.selectedApplication = null;
    }
    if (section !== 'jobs') this.resetReviewOrder();
    this.section = section;
    this.menuOpen = false;
    if (section === 'dashboard' || section === 'jobs' || section === 'profile') this.loadPersonalAnalytics();
    if (section === 'profile') this.loadOwnHrProfile();
    if (section === 'jobs' || section === 'saved') this.loadSavedJobs();
    if (section === 'jobs') this.loadJobs();
    if (section === 'jobs' || ((section === 'dashboard' || section === 'status') && this.filtersActive)) {
      const requestId = ++this.overviewRequest;
      this.overviewLoading = true;
      this.overviewFailed = false;
      this.http.get<Application[]>('/api/applications').subscribe({
        next: (applications) => {
          if (requestId !== this.overviewRequest) return;
          this.allApplications = applications;
          this.overviewLoading = false;
          this.overviewLoaded = true;
          this.changeDetector.markForCheck();
        },
        error: (error: HttpErrorResponse) => {
          if (requestId !== this.overviewRequest) return;
          this.overviewLoading = false;
          this.overviewFailed = true;
          this.showError(error);
        },
      });
    }
  }

  loadSavedJobs(): void {
    const requestId = ++this.savedRequest;
    this.savedLoading = true;
    this.savedFailed = false;
    this.http.get<Job[]>('/api/jobs/saved').subscribe({
      next: (jobs) => {
        if (requestId !== this.savedRequest) return;
        this.savedJobs = jobs;
        this.savedLoading = false;
        this.changeDetector.markForCheck();
      },
      error: (error: HttpErrorResponse) => {
        if (requestId !== this.savedRequest) return;
        this.savedLoading = false;
        this.savedFailed = true;
        this.showError(error);
      },
    });
  }

  isSaved(job: Job): boolean {
    return this.savedJobs.some((saved) => saved.id === job.id);
  }

  toggleSaved(job: Job): void {
    const saved = this.isSaved(job);
    this.begin();
    const url = `/api/jobs/${job.id}/saved`;
    const request = saved ? this.http.delete(url) : this.http.put(url, {});
    request.subscribe({
      next: () => {
        this.busy = false;
        this.savedRequest++;
        this.savedLoading = false;
        this.savedFailed = false;
        this.savedJobs = saved ? this.savedJobs.filter((item) => item.id !== job.id) : [job, ...this.savedJobs];
        this.success = saved ? 'Job removed from saved jobs.' : 'Job saved.';
        this.changeDetector.markForCheck();
      },
      error: (error: HttpErrorResponse) => this.showError(error),
    });
  }

  applicationsForStatus(status: string): Application[] {
    return this.allApplications.filter((application) => application.status === status);
  }

  private readTheme(): Theme {
    const theme = document.documentElement.dataset['theme'];
    return theme === 'light' || theme === 'dark' ? theme : 'system';
  }

  private applyDefaultTheme(theme: Theme | undefined): void {
    if (!theme) return;
    try {
      const saved = localStorage.getItem('resume-screening-theme');
      if (saved === 'light' || saved === 'dark' || saved === 'system') return;
      this.theme = theme;
      document.documentElement.dataset['theme'] = theme;
    } catch {
      this.error = 'Could not load the theme preference in this browser.';
    }
  }

  setTheme(theme: Theme): void {
    try {
      localStorage.setItem('resume-screening-theme', theme);
      this.theme = theme;
      document.documentElement.dataset['theme'] = theme;
      this.error = '';
      this.success = 'Theme saved in this browser.';
    } catch {
      this.success = '';
      this.error = 'Could not save the theme in this browser.';
    }
  }

  toggleTheme(): void {
    this.setTheme(this.isDarkTheme ? 'light' : 'dark');
  }

  get isDarkTheme(): boolean {
    return this.theme === 'dark' || (this.theme === 'system' && this.systemDark);
  }

  applyFilters(): void {
    if (this.filterSkillsPicker?.hasUnconfirmedInput) {
      this.error = 'Select or clear the typed skill before filtering.';
      return;
    }
    if (this.filterSkillDraft.some((skill) => !skill.catalogSkillId)) {
      this.error = 'Select filter skills from the catalog.';
      return;
    }
    this.error = '';
    this.appliedFilters = {
      jobId: this.filterJobId,
      status: this.filterStatus,
      experience: this.filterExperience,
      skillIds: this.filterSkillDraft.flatMap((skill) => skill.catalogSkillId ? [skill.catalogSkillId] : []),
    };
    this.loadApplications();
  }

  clearFilters(): void {
    this.resetFilters();
    this.error = '';
    this.loadApplications();
  }

  openApplication(id: string): void {
    if (this.reviewOpen && (this.busy || !this.confirmLeaveReview())) return;
    if (this.section === 'applications' && !this.reviewOpen) this.applicationsScroll = window.scrollY;
    const requestId = ++this.reviewRequest;
    this.restoreApplicationsScroll = false;
    this.resetReviewOrder();
    this.section = 'applications';
    this.menuOpen = false;
    this.reviewOpen = true;
    this.reviewLoading = true;
    this.reviewRecordLoading = false;
    this.reviewRecordFailed = false;
    this.selectedApplication = null;
    this.error = '';
    this.success = '';
    setTimeout(() => {
      if (this.reviewOpen && requestId === this.reviewRequest) window.scrollTo(0, 0);
    });
    this.http.get<Application>(`/api/applications/${id}`).subscribe({
      next: (application) => {
        if (requestId !== this.reviewRequest) return;
        this.reviewLoading = false;
        this.showApplication(application);
        this.recordReview(application.id, requestId);
        this.changeDetector.markForCheck();
      },
      error: (error: HttpErrorResponse) => {
        if (requestId !== this.reviewRequest) return;
        this.reviewLoading = false;
        this.showError(error);
      },
    });
  }

  backToApplications(): void {
    if (this.busy || !this.confirmLeaveReview()) return;
    this.reviewRequest++;
    this.reviewOpen = false;
    this.reviewLoading = false;
    this.reviewRecordLoading = false;
    this.reviewRecordFailed = false;
    this.selectedApplication = null;
    this.error = '';
    this.success = '';
    this.restoreApplicationsScroll = true;
    this.restoreListScroll();
  }

  retryRecordReview(): void {
    if (this.selectedApplication) this.recordReview(this.selectedApplication.id, this.reviewRequest);
  }

  private recordReview(applicationId: string, requestId: number): void {
    if (this.reviewRecordLoading) return;
    this.reviewRecordLoading = true;
    this.reviewRecordFailed = false;
    this.http.post<void>(`/api/applications/${applicationId}/review`, {}).subscribe({
      next: () => {
        if (requestId !== this.reviewRequest || this.selectedApplication?.id !== applicationId) return;
        this.reviewRecordLoading = false;
        this.changeDetector.markForCheck();
      },
      error: (error: HttpErrorResponse) => {
        if (requestId !== this.reviewRequest || this.selectedApplication?.id !== applicationId) return;
        this.reviewRecordLoading = false;
        if (error.status === 401) this.showError(error);
        else {
          this.reviewRecordFailed = true;
          this.changeDetector.markForCheck();
        }
      },
    });
  }

  private restoreListScroll(): void {
    if (!this.restoreApplicationsScroll || this.applicationsLoading) return;
    this.restoreApplicationsScroll = false;
    setTimeout(() => {
      if (this.section === 'applications' && !this.reviewOpen) window.scrollTo(0, this.applicationsScroll);
    });
  }

  private confirmLeaveReview(): boolean {
    const application = this.selectedApplication;
    if (!application) return true;
    const values = application.effective;
    const dirty = this.statusDraft !== application.status
      || this.profileDraft.name !== (values.name ?? '')
      || this.profileDraft.email !== (values.email ?? '')
      || this.profileDraft.phone !== (values.phone ?? '')
      || this.profileDraft.experience !== (values.total_experience_years ?? null)
      || JSON.stringify(this.profileDraft.skills.map((skill) => skill.displayName)) !== JSON.stringify(values.skills ?? [])
      || !!this.profileSkillsPicker?.hasUnconfirmedInput;
    return !dirty || window.confirm('Discard unsaved changes and leave this review?');
  }

  showApplication(application: Application): void {
    this.section = 'applications';
    this.reviewOpen = true;
    this.profileSkillsPicker?.resetSearch();
    this.selectedApplication = application;
    this.statusDraft = application.status;
    this.statusReasonDraft = '';
    const values = application.effective;
    this.profileDraft = {
      name: values.name ?? '', email: values.email ?? '', phone: values.phone ?? '',
      experience: values.total_experience_years ?? null,
      skills: (values.skills ?? []).map((name) => ({
        catalogSkillId: null, displayName: name, requirementType: 'must_have', weight: 1,
      })),
    };
    this.staleProfile = false;
  }

  reloadProfile(): void {
    if (!this.selectedApplication) return;
    const id = this.selectedApplication.id;
    const requestId = this.reviewRequest;
    this.http.get<Application>(`/api/applications/${id}`).subscribe({
      next: (application) => {
        if (requestId !== this.reviewRequest || this.selectedApplication?.id !== id) return;
        this.changeDetector.markForCheck();
        this.selectedApplication = application;
        this.staleProfile = false;
        this.stale = false;
        this.error = '';
        this.success = 'Latest profile loaded. Your unsaved form is preserved; review it before saving.';
      },
      error: (error: HttpErrorResponse) => {
        if (requestId === this.reviewRequest && this.selectedApplication?.id === id) this.showError(error);
      },
    });
  }

  saveProfile(): void {
    const application = this.selectedApplication;
    if (!application) return;
    if (this.profileSkillsPicker?.hasUnconfirmedInput) {
      this.success = '';
      this.error = 'Select or clear the typed skill before saving.';
      return;
    }
    const original = application.effective;
    const skills = this.profileDraft.skills.map((skill) => skill.displayName.trim()).filter(Boolean);
    const body: {
      expected_version: number;
      candidate_expected_version?: number;
      name?: string | null;
      email?: string | null;
      phone?: string | null;
      total_experience_years?: number | null;
      skills?: string[];
    } = { expected_version: application.correction_version };
    const name = this.profileDraft.name.trim() || null;
    const email = this.profileDraft.email.trim() || null;
    const phone = this.profileDraft.phone.trim() || null;
    if (name !== (original.name ?? null)) body.name = name;
    if (email !== (original.email ?? null)) {
      body.email = email;
      body.candidate_expected_version = application.candidate_version;
    }
    if (phone !== (original.phone ?? null)) body.phone = phone;
    if (this.profileDraft.experience !== (original.total_experience_years ?? null)) {
      body.total_experience_years = this.profileDraft.experience;
    }
    if (JSON.stringify(skills) !== JSON.stringify(original.skills ?? [])) body.skills = skills;
    if (Object.keys(body).length === 1) {
      this.error = 'There are no changes to save.';
      return;
    }
    const pendingStatus = this.statusDraft !== application.status ? this.statusDraft : null;
    const pendingReason = this.statusReasonDraft;
    this.begin();
    this.http.patch<Application>(`/api/applications/${application.id}/details`, body).subscribe({
      next: (updated) => {
        this.changeDetector.markForCheck();
        this.busy = false;
        this.success = 'Corrections saved.';
        if (this.selectedApplication?.id === application.id) {
          this.showApplication(updated);
          if (pendingStatus !== null) {
            this.statusDraft = pendingStatus;
            this.statusReasonDraft = pendingReason;
          }
        }
        this.loadApplications();
      },
      error: (error: HttpErrorResponse) => {
        this.showError(error);
        this.staleProfile = this.stale;
      },
    });
  }

  retryExtraction(): void {
    if (!this.selectedApplication) return;
    const id = this.selectedApplication.id;
    const pendingStatus = this.statusDraft !== this.selectedApplication.status ? this.statusDraft : null;
    const pendingReason = this.statusReasonDraft;
    this.begin();
    this.http.post<Application>(`/api/applications/${id}/extraction/retry`, {}).subscribe({
      next: (application) => {
        this.changeDetector.markForCheck();
        this.busy = false;
        this.success = 'Extraction retry completed. Review the result.';
        if (this.selectedApplication?.id === id) {
          this.showApplication(application);
          if (pendingStatus !== null) {
            this.statusDraft = pendingStatus;
            this.statusReasonDraft = pendingReason;
          }
        }
        this.loadApplications();
      },
      error: (error: HttpErrorResponse) => {
        this.showError(error);
        this.staleProfile = this.stale;
      },
    });
  }

  runMatching(): void {
    if (!this.selectedApplication) return;
    const applicationId = this.selectedApplication.id;
    this.begin();
    this.http.post<Application>(`/api/applications/${applicationId}/matching`, {}).subscribe({
      next: (application) => {
        this.changeDetector.markForCheck();
        this.busy = false;
        this.success = application.matches?.some((match) => match.freshness === 'Outdated')
          ? 'Inputs changed during comparison. The result is Outdated; run it again.'
          : 'Skill comparison completed.';
        if (this.selectedApplication?.id === applicationId) {
          this.selectedApplication = application;
        }
        this.loadApplications();
      },
      error: (error: HttpErrorResponse) => this.showError(error),
    });
  }

  canSummarize(application: Application): boolean {
    return application.missing.length === 0 && !!application.matches?.length
      && application.matches.every((match) => match.freshness === 'Current');
  }

  runSummary(): void {
    const application = this.selectedApplication;
    if (!application || !this.canSummarize(application)) return;
    this.begin();
    this.http.post<Application>(`/api/applications/${application.id}/summary`, {}).subscribe({
      next: (updated) => {
        this.changeDetector.markForCheck();
        this.busy = false;
        this.success = updated.summary?.freshness === 'Outdated'
          ? 'Inputs changed during summary generation. The result is Outdated; run it again.'
          : 'Summary generated.';
        if (this.selectedApplication?.id === application.id) this.selectedApplication = updated;
        this.loadApplications();
      },
      error: (error: HttpErrorResponse) => this.showError(error),
    });
  }

  saveStatus(): void {
    const application = this.selectedApplication;
    if (!application || this.statusDraft === application.status) return;
    const notProceeding = this.statusDraft === 'Not Proceeding';
    const reason = this.statusReasonDraft.trim();
    if (notProceeding && !reason) {
      this.error = 'Enter a reason for Not Proceeding.';
      return;
    }
    if (notProceeding && !window.confirm('Mark this application Not Proceeding?')) return;
    this.begin();
    this.http.patch<Application>(`/api/applications/${application.id}/status`, {
      status: this.statusDraft,
      expected_version: application.version,
      ...(notProceeding ? { confirmed: true, reason } : {}),
    }).subscribe({
      next: (updated) => {
        this.changeDetector.markForCheck();
        this.busy = false;
        this.success = 'Status updated.';
        if (this.selectedApplication?.id === application.id) {
          this.selectedApplication = updated;
          this.statusDraft = updated.status;
          this.statusReasonDraft = '';
          this.staleProfile = false;
        }
        this.loadApplications();
      },
      error: (error: HttpErrorResponse) => {
        this.showError(error);
        this.staleProfile = this.stale;
      },
    });
  }

  isCorrected(field: keyof ProfileValues): boolean {
    return !!this.selectedApplication && Object.prototype.hasOwnProperty.call(this.selectedApplication.corrections, field);
  }

  private emptyDraft(): JobDraft {
    return { title: '', skills: [], minimum: null, maximum: null, vacancies: null };
  }

  private emptyFilters(): ApplicationFilters {
    return { jobId: '', status: '', experience: '', skillIds: [] };
  }

  private resetFilters(): void {
    this.filterJobId = '';
    this.filterStatus = '';
    this.filterExperience = '';
    this.filterSkillDraft = [];
    this.appliedFilters = this.emptyFilters();
    this.filterSkillsPicker?.resetSearch();
  }

  private emptyProfileDraft(): ProfileDraft {
    return { name: '', email: '', phone: '', experience: null, skills: [] };
  }

  private begin(): void {
    this.busy = true;
    this.error = '';
    this.success = '';
    this.stale = false;
  }

  private showError(error: HttpErrorResponse): void {
    this.changeDetector.markForCheck();
    this.busy = false;
    if (error.status === 401 && this.user) {
      this.cancelRoleChange();
      this.accessRequests = [];
      this.accessRequestsVersion++;
      this.pendingRequestCount = 0;
      this.requestDomainsConfigured = null;
      this.hrUsers = [];
      this.hrUsersVersion++;
      this.editingHrId = null;
      this.editingHrDraft = this.emptyHrDetails();
      this.ownHrProfile = null;
      this.ownHrProfileVersion++;
      this.hrPhoneDraft = '';
      this.hrOfficeDraft = '';
      this.user = null;
      this.error = 'Your session has ended. Please sign in again.';
      return;
    }
    const body: unknown = error.error;
    if (typeof body === 'object' && body !== null && 'error' in body) {
      const detail: unknown = body.error;
      if (typeof detail === 'object' && detail !== null) {
        if ('code' in detail) this.stale = detail.code === 'STALE_VERSION';
        if ('message' in detail && typeof detail.message === 'string') {
          this.error = detail.message;
          if ('existing_candidate' in detail && typeof detail.existing_candidate === 'object'
              && detail.existing_candidate !== null && 'display_name' in detail.existing_candidate
              && typeof detail.existing_candidate.display_name === 'string') {
            this.error += ` Existing candidate: ${detail.existing_candidate.display_name}.`;
          }
          return;
        }
      }
    }
    this.error = 'The request failed. Check that the backend is running and try again.';
  }
}

import { HttpResponse, provideHttpClient, withInterceptors } from '@angular/common/http';
import { HttpTestingController, provideHttpClientTesting } from '@angular/common/http/testing';
import { TestBed } from '@angular/core/testing';
import { of } from 'rxjs';
import { vi } from 'vitest';
import { App } from './app';

vi.mock('chart.js', () => ({
  ArcElement: {}, DoughnutController: {}, Tooltip: {},
  Chart: class {
    static register() {}
    data: unknown;
    constructor(_context: unknown, config: { data: unknown }) { this.data = config.data; }
    update() {}
    destroy() {}
  },
}));

describe('App', () => {
  let http: HttpTestingController;
  let stubPersonal: boolean;
  let stubReview: boolean;
  let stubAccessRequests: boolean;
  let stubHrProfile: boolean;
  let dashboardRecent: { id: string; name: string; job_title: string; status: string }[];
  let personalResponse: {
    jobs: number; applications: number; jobs_without_my_uploads: number;
    applications_by_status: Record<string, number>;
    applications_by_job: { job_id: string; count: number }[]; recent_application_ids: string[];
    reviews: number; pending_reviews: number; status_changes: number;
    recent_activity: {
      kind: 'job_created' | 'resume_uploaded' | 'status_changed' | 'reviewed';
      target_id: string; job_title: string; old_status: string | null;
      new_status: string | null; occurred_at: string;
    }[];
  };

  beforeEach(async () => {
    vi.spyOn(HTMLCanvasElement.prototype, 'getContext').mockReturnValue(null);
    vi.spyOn(window, 'scrollTo').mockImplementation(() => {});
    stubPersonal = true;
    stubReview = true;
    stubAccessRequests = true;
    stubHrProfile = true;
    dashboardRecent = [];
    personalResponse = { jobs: 0, applications: 0, jobs_without_my_uploads: 0,
      applications_by_status: { New: 0, 'In Review': 0, Shortlisted: 0, Interview: 0,
        Offer: 0, Hired: 0, 'Not Proceeding': 0 },
      applications_by_job: [], recent_application_ids: [], reviews: 0, pending_reviews: 0,
      status_changes: 0, recent_activity: [] };
    await TestBed.configureTestingModule({
      imports: [App],
      providers: [provideHttpClient(withInterceptors([(request, next) => {
        if (stubHrProfile && request.method === 'GET' && request.url === '/api/me/hr-profile') {
          return of(new HttpResponse({ status: 200, body: {
            id: 'hr', login_name: 'hr', full_name: 'Synthetic HR', work_email: null, phone: null,
            employee_id: null, department: null, designation: null, manager_name: null,
            manager_email: null, office_location: null, reason: null, request_status: null,
            requested_at: null, decided_at: null,
          } }));
        }
        if (stubAccessRequests && request.method === 'GET' && request.url === '/api/admin/access-requests') {
          return of(new HttpResponse({ status: 200, body: {
            requests: [], pending_count: 0, domains_configured: true,
          } }));
        }
        if (request.url === '/api/dashboard') return of(new HttpResponse({ status: 200, body: {
          jobs: personalResponse.jobs, applications_by_status: personalResponse.applications_by_status,
          recent_applications: dashboardRecent,
        } }));
        if (stubReview && request.method === 'POST' && /^\/api\/applications\/[^/]+\/review$/.test(request.url)) {
          return of(new HttpResponse({ status: 204 }));
        }
        return request.url === '/api/me/recruitment-analytics' && stubPersonal
          ? of(new HttpResponse({ status: 200, body: personalResponse })) : next(request);
      }])), provideHttpClientTesting()],
    }).compileComponents();
    http = TestBed.inject(HttpTestingController);
  });

  describe('resume upload queue', () => {
    function setup() {
      const fixture = TestBed.createComponent(App);
      fixture.detectChanges();
      http.expectOne('/api/auth/me').flush({ id: 'hr', login_name: 'hr', role: 'hr' });
      http.expectOne('/api/jobs').flush([]);
      http.expectOne('/api/applications').flush([]);
      const app = fixture.componentInstance;
      app.navigate('upload');
      app.uploadJobId = 'job';
      return app;
    }

    function pdf(name: string): File {
      return new File(['pdf'], name, { type: 'application/pdf', lastModified: 1 });
    }

    function result(id: string, state: string, missing: string[] = []) {
      return { id, job_id: 'job', job_title: 'Engineer', status: 'New', version: 1,
        candidate_version: 1, correction_version: 1, processing_state: state,
        failure_code: state === 'COMPLETED' ? null : state, original: {}, effective: {},
        corrections: {}, verification: {}, missing };
    }

    it('deduplicates selections, rejects invalid files and limits the queue to ten', () => {
      const app = setup();
      const first = pdf('one.pdf');
      app.addFiles([first, pdf('one.pdf'), new File(['x'], 'bad.txt', { type: 'text/plain' }),
        new File([], 'empty.pdf', { type: 'application/pdf' }),
        new File([new Uint8Array(20 * 1024 * 1024 + 1)], 'large.pdf', { type: 'application/pdf' })]);
      expect(app.uploadQueue.map((row) => row.status)).toEqual(['Waiting', 'Rejected', 'Rejected', 'Rejected']);
      app.addFiles(Array.from({ length: 8 }, (_, index) => pdf(`extra-${index}.pdf`)));
      expect(app.uploadQueue).toHaveLength(10);
      expect(app.error).toContain('2 file(s) were not added');
      expect(app.fileSize(1024 * 1024)).toBe('1.0 MB');
    });

    it('uploads sequentially despite blocked and rejected files and retries saved extraction', () => {
      const app = setup();
      app.addFiles([pdf('blocked.pdf'), pdf('scan.pdf'), pdf('encrypted.pdf'), pdf('quota.pdf')]);
      app.uploadResume();
      expect(app.uploadQueue[0].status).toBe('Uploading');
      expect(app.uploadQueue[1].status).toBe('Waiting');
      http.expectOne('/api/jobs/job/applications').flush(
        { error: { code: 'DUPLICATE_APPLICATION', message: 'Already applied.' } },
        { status: 409, statusText: 'Conflict' },
      );
      expect(app.uploadQueue[0].reason).toBe('Already applied.');
      http.expectOne('/api/jobs/job/applications').flush(result('scan', 'NO_READABLE_TEXT', ['name']));
      expect(app.uploadQueue[1].status).toBe('Needs details');
      http.expectOne('/api/jobs/job/applications').flush(
        { error: { code: 'ENCRYPTED_PDF', message: 'This PDF is encrypted.' } },
        { status: 422, statusText: 'Unprocessable Entity' },
      );
      expect(app.uploadQueue[2].reason).toBe('This PDF is encrypted.');
      http.expectOne('/api/jobs/job/applications').flush(result('quota', 'AI_QUOTA'));
      http.expectOne('/api/applications').flush([]);
      expect(app.uploadQueue[3].status).toBe('Extraction failed');
      expect(app.processedUploads).toBe(4);
      expect(app.uploadCount('Blocked')).toBe(1);
      expect(app.uploadCount('Needs details')).toBe(1);
      expect(app.uploadCount('Rejected')).toBe(1);
      expect(app.uploadCount('Extraction failed')).toBe(1);
      expect(app.queueRunning).toBe(false);
      app.retryUpload(app.uploadQueue[3]);
      http.expectOne('/api/applications/quota/extraction/retry').error(new ProgressEvent('error'));
      http.expectOne('/api/applications').flush([]);
      expect(app.uploadQueue[3].retry).toBe('extraction');
      app.retryUpload(app.uploadQueue[3]);
      http.expectOne('/api/applications/quota/extraction/retry').flush(result('quota', 'COMPLETED'));
      http.expectOne('/api/applications').flush([]);
      expect(app.uploadQueue[3].status).toBe('Done');
      app.reviewUpload(app.uploadQueue[1]);
      http.expectOne('/api/applications/scan').flush(result('scan', 'NO_READABLE_TEXT', ['name']));
      expect(app.selectedApplication?.id).toBe('scan');
    });

    it('keeps processing after matching fails and retries the saved application', () => {
      const app = setup();
      app.addFiles([pdf('one.pdf'), pdf('two.pdf')]);
      app.uploadResume();
      http.expectOne('/api/jobs/job/applications').flush({
        ...result('one', 'COMPLETED'), must_have_result: 'Cannot verify',
        automatic_matching: { state: 'failed', error: { code: 'AI_QUOTA', message: 'Try again later.' } },
      });
      expect(app.uploadQueue[0].status).toBe('Matching failed');
      expect(app.uploadQueue[0].retry).toBe('matching');
      expect(app.uploadQueue[1].status).toBe('Uploading');
      http.expectOne('/api/jobs/job/applications').flush({
        ...result('two', 'COMPLETED'), must_have_result: 'All must-haves found',
        automatic_matching: { state: 'completed' },
      });
      http.expectOne('/api/applications').flush([]);
      app.retryUpload(app.uploadQueue[0]);
      http.expectOne('/api/applications/one/matching').flush({
        ...result('one', 'COMPLETED'), must_have_result: 'All must-haves found',
      });
      http.expectOne('/api/applications').flush([]);
      http.expectNone('/api/jobs/job/applications');
      expect(app.uploadQueue[0].status).toBe('Done');
      expect(app.uploadQueue[0].retry).toBeNull();
    });

    it('offers comparison retry when an extraction retry leaves results outdated', () => {
      const app = setup();
      app.addFiles([pdf('one.pdf')]);
      app.uploadResume();
      http.expectOne('/api/jobs/job/applications').flush(result('one', 'AI_QUOTA'));
      http.expectOne('/api/applications').flush([]);
      app.retryUpload(app.uploadQueue[0]);
      http.expectOne('/api/applications/one/extraction/retry').flush({
        ...result('one', 'COMPLETED'), has_readable_text: true,
        matches: [{ freshness: 'Outdated' }],
      });
      http.expectOne('/api/applications').flush([]);
      expect(app.uploadQueue[0].status).toBe('Needs comparison');
      expect(app.uploadQueue[0].retry).toBe('matching');
    });

    it('shows an archived-job upload conflict as blocked', () => {
      const app = setup();
      app.addFiles([pdf('one.pdf')]);
      app.uploadResume();
      http.expectOne('/api/jobs/job/applications').flush(
        { error: { code: 'JOB_ARCHIVED', message: 'This job is archived.' } },
        { status: 409, statusText: 'Conflict' },
      );
      expect(app.uploadQueue[0].status).toBe('Blocked');
      expect(app.uploadQueue[0].reason).toBe('This job is archived.');
    });

    it('requires an applications check and confirmation before retrying an unknown upload', () => {
      const app = setup();
      app.addFiles([pdf('unknown.pdf')]);
      app.uploadResume();
      http.expectOne('/api/jobs/job/applications').error(new ProgressEvent('error'));
      const row = app.uploadQueue[0];
      expect(row.status).toBe('Blocked');
      expect(row.retry).toBe('unknown');
      app.retryUpload(row);
      http.expectNone('/api/jobs/job/applications');
      app.checkUploadApplications(row);
      const requestForJob = (request: { url: string; params: { get(name: string): string | null } }) =>
        request.url === '/api/applications' && request.params.get('job_id') === 'job';
      http.expectOne(requestForJob).flush({}, { status: 500, statusText: 'Server Error' });
      expect(row.checked).toBe(false);
      app.retryUpload(row);
      http.expectNone('/api/jobs/job/applications');
      app.checkUploadApplications(row);
      http.expectOne(requestForJob).flush([]);
      expect(row.checked).toBe(true);
      app.navigate('upload');
      const confirm = vi.spyOn(window, 'confirm').mockReturnValue(true);
      app.retryUpload(row);
      http.expectOne('/api/jobs/job/applications').flush(result('new', 'COMPLETED'));
      http.expectOne(requestForJob).flush([]);
      confirm.mockRestore();
      expect(row.status).toBe('Done');
    });

    it('pauses on session expiry and resumes sequentially after sign-in', () => {
      const app = setup();
      app.addFiles([pdf('one.pdf'), pdf('two.pdf')]);
      app.uploadResume();
      http.expectOne('/api/jobs/job/applications').flush({}, { status: 401, statusText: 'Unauthorized' });
      expect(app.queueRunning).toBe(false);
      expect(app.user).toBeNull();
      expect(app.uploadQueue.map((row) => row.status)).toEqual(['Waiting', 'Waiting']);
      expect(app.error).toContain('sign in');
      app.signIn();
      http.expectOne('/api/auth/login').flush({ id: 'hr', login_name: 'hr', role: 'hr' });
      http.expectOne('/api/jobs').flush([]);
      http.expectOne('/api/applications').flush([]);
      app.uploadResume();
      http.expectOne('/api/jobs/job/applications').flush(result('one', 'COMPLETED'));
      http.expectOne('/api/jobs/job/applications').flush(
        { error: { code: 'CORRUPT_PDF', message: 'This PDF could not be read.' } },
        { status: 422, statusText: 'Unprocessable Entity' },
      );
      http.expectOne('/api/applications').flush([]);
      expect(app.uploadQueue.map((row) => row.status)).toEqual(['Done', 'Rejected']);
    });

    it('warns before navigation and stops after the in-flight file when leaving', () => {
      const app = setup();
      app.addFiles([pdf('one.pdf'), pdf('two.pdf')]);
      app.uploadResume();
      const request = http.expectOne('/api/jobs/job/applications');
      const event = new Event('beforeunload', { cancelable: true }) as BeforeUnloadEvent;
      app.warnBeforeUnload(event);
      expect(event.defaultPrevented).toBe(true);
      const confirm = vi.spyOn(window, 'confirm').mockReturnValueOnce(false).mockReturnValueOnce(true);
      app.navigate('dashboard');
      expect(app.section).toBe('upload');
      app.navigate('dashboard');
      expect(app.section).toBe('dashboard');
      request.flush({ error: { code: 'INVALID_PDF', message: 'Choose a PDF.' } },
        { status: 415, statusText: 'Unsupported Media Type' });
      expect(app.queueRunning).toBe(false);
      expect(app.uploadQueue[1].status).toBe('Waiting');
      confirm.mockRestore();
    });
  });

  afterEach(() => {
    http.verify();
    vi.restoreAllMocks();
    vi.unstubAllGlobals();
  });

  it('submits HR access requests and shows generic success or errors', () => {
    const fixture = TestBed.createComponent(App);
    fixture.detectChanges();
    http.expectOne('/api/auth/me').flush({}, { status: 401, statusText: 'Unauthorized' });
    const app = fixture.componentInstance;
    app.openAccessRequest();
    http.expectOne('/api/access-request-config').flush({ shared_demo_limit: false });
    fixture.detectChanges();
    const page = fixture.nativeElement as HTMLElement;
    expect(page.textContent).toContain('Request HR access');
    expect(page.textContent).toContain('Reporting manager email');
    expect(page.querySelector<HTMLInputElement>('input[name="full_name"]')?.required).toBe(true);
    expect(page.querySelector<HTMLInputElement>('input[name="office_location"]')?.required).toBe(false);
    app.accessRequestForm = {
      full_name: 'Synthetic Person', work_email: 'person@example.test', phone: '+1 555 010 1234',
      employee_id: 'EMP-1', department: 'Recruitment', designation: 'HR',
      manager_name: 'Synthetic Manager', manager_email: 'manager@example.test',
      office_location: '', reason: '', password: 'synthetic-password', password_confirmation: 'synthetic-password',
    };
    app.submitAccessRequest();
    expect(app.busy).toBe(true);
    const request = http.expectOne('/api/access-requests');
    expect(request.request.body).toEqual(app.accessRequestForm);
    request.flush({ message: 'If your request is eligible, it will be reviewed by an administrator.' });
    expect(app.success).toContain('reviewed');
    expect(app.accessRequestForm.password).toBe('');
    app.openAccessRequest();
    http.expectOne('/api/access-request-config').flush({ shared_demo_limit: false });
    app.accessRequestForm.password = 'synthetic-password';
    app.accessRequestForm.password_confirmation = 'synthetic-password';
    app.submitAccessRequest();
    http.expectOne('/api/access-requests').flush(
      { error: { code: 'REQUESTS_UNAVAILABLE', message: 'Access requests are unavailable.' } },
      { status: 503, statusText: 'Unavailable' },
    );
    expect(app.error).toContain('unavailable');
  });

  it('discloses demo limits and blocks submission until configuration loads', () => {
    const fixture = TestBed.createComponent(App);
    fixture.detectChanges();
    http.expectOne('/api/auth/me').flush({}, { status: 401, statusText: 'Unauthorized' });
    const app = fixture.componentInstance;
    app.openAccessRequest();
    app.submitAccessRequest();
    http.expectNone('/api/access-requests');
    http.expectOne('/api/access-request-config').flush({}, { status: 503, statusText: 'Unavailable' });
    fixture.detectChanges();
    const page = fixture.nativeElement as HTMLElement;
    expect(page.textContent).toContain('settings could not be loaded');
    app.submitAccessRequest();
    http.expectNone('/api/access-requests');
    app.loadAccessRequestConfig();
    http.expectOne('/api/access-request-config').flush({ shared_demo_limit: true });
    fixture.detectChanges();
    expect(page.textContent).toContain('access requests share one rate limit');
    expect(page.textContent).toContain('not production-ready');
    app.openAccessRequest();
    http.expectOne('/api/access-request-config').flush({ shared_demo_limit: false });
    fixture.detectChanges();
    expect(page.textContent).not.toContain('access requests share one rate limit');
  });

  it('lets Admin review access requests only after confirmation', () => {
    stubAccessRequests = false;
    const fixture = TestBed.createComponent(App);
    fixture.detectChanges();
    http.expectOne('/api/auth/me').flush({ id: 'admin', login_name: 'admin', role: 'admin' });
    http.expectOne('/api/admin/users').flush([]);
    http.expectOne('/api/admin/overview').flush({
      counts: { active_hr: 0, inactive_hr: 0, jobs: 0, applications: 0 }, hr_candidates: [], recent_activity: [],
    });
    const pending = {
      id: 'request', full_name: 'Synthetic Person', work_email: 'person@example.test',
      phone: '+1 555 010 1234', employee_id: 'EMP-1', department: 'Recruitment',
      designation: 'HR', manager_name: 'Synthetic Manager', manager_email: 'manager@example.test',
      office_location: null, reason: null, status: 'Pending', created_at: '2026-01-01T00:00:00Z',
      decided_at: null, decided_by: null, approved_user_id: null,
    };
    http.expectOne((request) => request.url === '/api/admin/access-requests').flush({
      requests: [pending], pending_count: 1, domains_configured: false,
    });
    const app = fixture.componentInstance;
    app.navigateAdmin('users');
    app.userTab = 'Pending';
    fixture.detectChanges();
    const page = fixture.nativeElement as HTMLElement;
    expect(page.textContent).toContain('Synthetic Person');
    expect(page.textContent).toContain('ALLOWED_EMAIL_DOMAINS');
    expect(page.textContent).not.toContain('Add HR user');
    expect(app.pendingRequestCount).toBe(1);
    const confirm = vi.spyOn(window, 'confirm').mockReturnValueOnce(false).mockReturnValueOnce(true);
    app.decideAccessRequest(pending, 'Approve');
    http.expectNone('/api/admin/access-requests/request/decision');
    app.decideAccessRequest(pending, 'Approve');
    const decision = http.expectOne('/api/admin/access-requests/request/decision');
    expect(decision.request.body).toEqual({ decision: 'Approve', verified: true });
    decision.flush({ message: 'Access request decision saved.' });
    http.expectOne((request) => request.url === '/api/admin/access-requests').flush({
      requests: [], pending_count: 0, domains_configured: true,
    });
    http.expectOne('/api/admin/users').flush([]);
    expect(app.pendingRequestCount).toBe(0);
    app.loadAccessRequests('Rejected');
    http.expectOne((request) => request.url === '/api/admin/access-requests'
      && request.params.get('status') === 'Rejected').flush({
        requests: [{ ...pending, status: 'Rejected' }], pending_count: 0, domains_configured: true,
      });
    fixture.detectChanges();
    expect(page.textContent).toContain('Rejected');
    expect(page.textContent).toContain('Synthetic Person');
    app.loadAccessRequests('Approved');
    http.expectOne((request) => request.url === '/api/admin/access-requests'
      && request.params.get('status') === 'Approved').flush({
        requests: [], pending_count: 0, domains_configured: true,
      });
    fixture.detectChanges();
    expect(page.textContent).toContain('No approved requests');
    app.loadAccessRequests();
    http.expectOne((request) => request.url === '/api/admin/access-requests').flush(
      { error: { code: 'FAILED', message: 'Please retry.' } }, { status: 500, statusText: 'Error' },
    );
    fixture.detectChanges();
    expect(page.textContent).toContain('Requests could not be loaded');
    confirm.mockRestore();
  });

  it('lets HR view their profile and edit only phone and location', () => {
    stubHrProfile = false;
    const fixture = TestBed.createComponent(App);
    fixture.detectChanges();
    http.expectOne('/api/auth/me').flush({ id: 'hr', login_name: 'legacy', role: 'hr' });
    http.expectOne('/api/jobs').flush([]);
    http.expectOne('/api/applications').flush([]);
    const app = fixture.componentInstance;
    app.navigate('profile');
    const profile = {
      id: 'hr', login_name: 'legacy', full_name: 'Synthetic HR', work_email: 'hr@example.test',
      phone: '+1 555 010 1234', employee_id: 'EMP-1', department: 'Recruitment', designation: 'HR',
      manager_name: 'Synthetic Manager', manager_email: 'manager@example.test', office_location: null,
      reason: null, request_status: null, requested_at: null, decided_at: null,
    };
    http.expectOne('/api/me/hr-profile').flush(profile);
    fixture.detectChanges();
    expect((fixture.nativeElement as HTMLElement).textContent).toContain('Synthetic HR');
    app.hrPhoneDraft = '+1 555 010 9999';
    app.hrOfficeDraft = 'Main office';
    app.saveOwnHrProfile();
    const update = http.expectOne('/api/me/hr-profile');
    expect(update.request.method).toBe('PATCH');
    expect(update.request.body).toEqual({ phone: '+1 555 010 9999', office_location: 'Main office' });
    update.flush({ ...profile, phone: '+1 555 010 9999', office_location: 'Main office' });
    expect(app.ownHrProfile?.office_location).toBe('Main office');
  });

  it('lets Admin complete legacy details without changing the login', () => {
    const fixture = TestBed.createComponent(App);
    fixture.detectChanges();
    http.expectOne('/api/auth/me').flush({ id: 'admin', login_name: 'admin', role: 'admin' });
    const legacy = { id: 'legacy', login_name: 'legacy-login', real_name: 'Legacy HR',
      is_active: true, role: 'hr', last_activity: null };
    http.expectOne('/api/admin/users').flush([legacy]);
    http.expectOne('/api/admin/overview').flush({
      counts: { active_hr: 1, inactive_hr: 0, jobs: 0, applications: 0 }, hr_candidates: [], recent_activity: [],
    });
    const app = fixture.componentInstance;
    app.editHrDetails(app.hrUsers[0]);
    app.editingHrDraft.work_email = 'legacy@example.test';
    app.editingHrDraft.employee_id = 'EMP-1';
    app.saveHrDetails(app.hrUsers[0]);
    const update = http.expectOne('/api/admin/hr-users/legacy');
    expect(update.request.body).toEqual({ work_email: 'legacy@example.test', employee_id: 'EMP-1' });
    update.flush({ id: 'legacy', is_active: true, real_name: 'Legacy HR' });
    http.expectOne('/api/admin/users').flush([legacy]);
    expect(app.editingHrId).toBeNull();
  });

  it('shows upload comparison evidence and experience', async () => {
    const fixture = TestBed.createComponent(App);
    fixture.detectChanges();
    http.expectOne('/api/auth/me').flush({ id: 'hr', login_name: 'hr', role: 'hr' });
    http.expectOne('/api/jobs').flush([]);
    http.expectOne('/api/applications').flush([]);
    const app = fixture.componentInstance;
    app.navigate('upload');
    app.uploadJobId = 'job';
    app.addFiles([new File(['pdf'], 'one.pdf', { type: 'application/pdf' })]);
    app.uploadResume();
    http.expectOne('/api/jobs/job/applications').flush({
      id: 'one', job_id: 'job', job_title: 'Engineer', status: 'New', version: 1,
      candidate_version: 1, correction_version: 1, processing_state: 'COMPLETED', failure_code: null,
      original: {}, effective: {}, corrections: {}, verification: {}, missing: [],
      must_have_result: 'All must-haves found', automatic_matching: { state: 'completed' },
      experience: { label: 'Within range', source_line: 'Total experience: 4 years' },
      matches: [{ job_skill_id: 'python', skill_name: 'Python', status: 'matched',
        freshness: 'Current', verification: 'verified', source_line: 'Skills: Python' }],
    });
    http.expectOne('/api/applications').flush([]);
    await fixture.whenStable();
    fixture.detectChanges();
    const content = (fixture.nativeElement as HTMLElement).textContent;
    expect(content).toContain('All must-haves found');
    expect(content).toContain('Skills: Python');
    expect(content).toContain('Within range');
    expect(content).toContain('Total experience: 4 years');
  });

  it('shows real Admin overview counts and an error instead of fabricated values', () => {
    const fixture = TestBed.createComponent(App);
    fixture.detectChanges();
    http.expectOne('/api/auth/me').flush({ id: 'admin', login_name: 'admin', role: 'admin' });
    http.expectOne('/api/admin/users').flush([]);
    http.expectOne('/api/admin/overview').flush({
      counts: { active_hr: 2, inactive_hr: 1, jobs: 3, applications: 4 }, hr_candidates: [], recent_activity: [],
    });
    fixture.detectChanges();
    const page = fixture.nativeElement as HTMLElement;
    expect(page.textContent).toContain('Active HR accounts');
    expect(page.textContent).toContain('No recorded activity yet');
    expect(page.querySelectorAll('.job-stats strong')[2]?.textContent).toBe('4');
    expect(page.textContent).not.toContain('Inactive HR accounts');
    fixture.componentInstance.loadAdminOverview();
    http.expectOne('/api/admin/overview').flush({}, { status: 500, statusText: 'Server Error' });
    fixture.detectChanges();
    expect(page.textContent).toContain('Overview could not be loaded');
    expect(page.querySelector('.job-stats')).toBeNull();
  });

  it('lets Admin manage HR accounts and view a read-only profile', async () => {
    const fixture = TestBed.createComponent(App);
    fixture.detectChanges();
    http.expectOne('/api/auth/me').flush({ id: 'admin', login_name: 'admin', role: 'admin' });
    http.expectOne('/api/admin/users').flush([{ id: 'hr', login_name: 'hr', real_name: 'Synthetic HR', is_active: true }]);
    http.expectOne('/api/admin/overview').flush({
      counts: { active_hr: 1, inactive_hr: 0, jobs: 0, applications: 0 }, hr_candidates: [], recent_activity: [],
    });
    fixture.componentInstance.navigateAdmin('users');
    await fixture.whenStable();
    fixture.detectChanges();
    const page = fixture.nativeElement as HTMLElement;
    expect(page.textContent).toContain('Users & Roles');
    expect(page.textContent).toContain('Synthetic HR');
    expect(page.textContent).toContain('Active');
    const profile = Array.from(page.querySelectorAll<HTMLButtonElement>('nav button')).find((button) =>
      button.textContent?.includes('Admin Profile'));
    expect(profile).toBeDefined();
    profile!.click();
    fixture.detectChanges();
    expect(page.textContent).toContain('Login name: admin');
    expect(page.textContent).toContain('Role: admin');
    expect(page.textContent).not.toContain('Initial password');
  });

  it('searches names and confirms HR deactivation', () => {
    const fixture = TestBed.createComponent(App);
    fixture.detectChanges();
    http.expectOne('/api/auth/me').flush({ id: 'admin', login_name: 'admin', role: 'admin' });
    http.expectOne('/api/admin/users').flush([
      { id: 'hr', login_name: 'login', real_name: 'Synthetic HR', is_active: true, role: 'hr', last_activity: null },
      { id: 'other', login_name: 'other', real_name: 'Another Person', is_active: false, role: 'hr', last_activity: null },
    ]);
    http.expectOne('/api/admin/overview').flush({
      counts: { active_hr: 1, inactive_hr: 1, jobs: 0, applications: 0 }, hr_candidates: [], recent_activity: [],
    });
    const app = fixture.componentInstance;
    app.navigateAdmin('users');
    app.hrSearch = 'synthetic';
    fixture.detectChanges();
    expect((fixture.nativeElement as HTMLElement).textContent).toContain('Synthetic HR');
    expect((fixture.nativeElement as HTMLElement).textContent).not.toContain('Another Person');
    const confirm = vi.spyOn(window, 'confirm').mockReturnValueOnce(false).mockReturnValueOnce(true);
    app.setActive(app.hrUsers[0], false);
    http.expectNone('/api/admin/users/hr/active');
    app.setActive(app.hrUsers[0], false);
    const request = http.expectOne('/api/admin/users/hr/active');
    expect(request.request.body).toEqual({ is_active: false });
    request.flush({ id: 'hr', is_active: false });
    http.expectOne('/api/admin/users').flush([]);
    confirm.mockRestore();
  });

  it('filters account roles and confirms role changes with a masked password', () => {
    const fixture = TestBed.createComponent(App);
    fixture.detectChanges();
    http.expectOne('/api/auth/me').flush({ id: 'admin', login_name: 'admin', role: 'admin' });
    const accounts = [
      { id: 'admin', login_name: 'admin', real_name: 'Admin Person', is_active: true, role: 'admin', last_activity: null },
      { id: 'hr', login_name: 'hr', real_name: 'HR Person', is_active: true, role: 'hr', last_activity: null },
      { id: 'inactive', login_name: 'inactive', real_name: 'Inactive Person', is_active: false, role: 'hr', last_activity: null },
    ];
    http.expectOne('/api/admin/users').flush(accounts);
    http.expectOne('/api/admin/overview').flush({
      counts: { active_hr: 1, inactive_hr: 1, jobs: 0, applications: 0 }, hr_candidates: [], recent_activity: [],
    });
    const app = fixture.componentInstance;
    app.navigateAdmin('users');
    fixture.detectChanges();
    const page = fixture.nativeElement as HTMLElement;
    expect(page.textContent).toContain('Admins');
    expect(page.textContent).toContain('Pending');
    Array.from(page.querySelectorAll<HTMLButtonElement>('button'))
      .find((button) => button.textContent?.trim() === 'Admins')!.click();
    fixture.detectChanges();
    expect(page.textContent).toContain('Admin Person');
    expect(page.textContent).not.toContain('HR Person');
    app.startRoleChange(app.hrUsers[0]);
    expect(app.roleTarget).toBeNull();
    app.startRoleChange(app.hrUsers[2]);
    expect(app.roleTarget).toBeNull();
    Array.from(page.querySelectorAll<HTMLButtonElement>('button'))
      .find((button) => button.textContent?.trim() === 'HR')!.click();
    app.startRoleChange(app.hrUsers[1]);
    fixture.detectChanges();
    expect(page.textContent).toContain('lose candidate and resume access');
    expect(page.querySelector<HTMLInputElement>('input[name="rolePassword"]')?.type).toBe('password');
    app.rolePassword = 'synthetic-password';
    app.confirmRoleChange();
    const request = http.expectOne('/api/admin/users/hr/role');
    expect(request.request.body).toEqual({ role: 'admin', password: 'synthetic-password', confirmed: true });
    expect(app.rolePassword).toBe('');
    request.flush({ error: { code: 'INVALID_CREDENTIALS', message: 'Invalid credentials.' } },
      { status: 401, statusText: 'Unauthorized' });
    expect(app.user?.role).toBe('admin');
    expect(app.roleTarget).toBeNull();
    expect(app.error).toContain('Incorrect password');
    app.startRoleChange(app.hrUsers[1]);
    app.rolePassword = 'synthetic-password';
    app.cancelRoleChange();
    expect(app.rolePassword).toBe('');
    app.startRoleChange(app.hrUsers[1]);
    app.rolePassword = 'synthetic-password';
    app.confirmRoleChange();
    http.expectOne('/api/admin/users/hr/role').flush({ id: 'hr', role: 'admin', is_active: true });
    http.expectOne('/api/admin/users').flush(accounts);
    expect(app.roleTarget).toBeNull();
    expect(app.success).toContain('sessions have ended');
    app.startRoleChange(app.hrUsers[1]);
    app.rolePassword = 'synthetic-password';
    app.signOut();
    expect(app.rolePassword).toBe('');
    http.expectOne('/api/auth/logout').flush({});
    expect(app.user).toBeNull();
  });

  it('ignores stale account-list responses', () => {
    const fixture = TestBed.createComponent(App);
    fixture.detectChanges();
    http.expectOne('/api/auth/me').flush({ id: 'admin', login_name: 'admin', role: 'admin' });
    const first = http.expectOne('/api/admin/users');
    http.expectOne('/api/admin/overview').flush({
      counts: { active_hr: 0, inactive_hr: 0, jobs: 0, applications: 0 }, hr_candidates: [], recent_activity: [],
    });
    const app = fixture.componentInstance;
    app.loadHR();
    const second = http.expectOne('/api/admin/users');
    second.flush([{ id: 'new', login_name: 'new', real_name: 'New Person', role: 'hr', is_active: true, last_activity: null }]);
    first.flush([{ id: 'old', login_name: 'old', real_name: 'Old Person', role: 'hr', is_active: true, last_activity: null }]);
    expect(app.hrUsers.map((user) => user.id)).toEqual(['new']);
  });

  it('lets Admin archive and restore jobs using their current version', async () => {
    const fixture = TestBed.createComponent(App);
    fixture.detectChanges();
    http.expectOne('/api/auth/me').flush({ id: 'admin', login_name: 'admin', role: 'admin' });
    http.expectOne('/api/admin/users').flush([]);
    http.expectOne('/api/admin/overview').flush({
      counts: { active_hr: 0, inactive_hr: 0, jobs: 0, applications: 0 }, hr_candidates: [], recent_activity: [],
    });
    fixture.componentInstance.navigateAdmin('jobs');
    const job = { id: 'job', title: 'Engineer', created_by: null, creator_login: null,
      is_archived: false, version: 1, application_count: 2, hired_count: 1, vacancies: null };
    http.expectOne('/api/admin/jobs').flush([job]);
    fixture.detectChanges();
    expect((fixture.nativeElement as HTMLElement).textContent).toContain('Unknown');
    expect((fixture.nativeElement as HTMLElement).textContent).toContain('1 / Not specified');
    fixture.componentInstance.setArchived(job);
    const archive = http.expectOne('/api/admin/jobs/job/archive');
    expect(archive.request.body).toEqual({ is_archived: true, expected_version: 1 });
    archive.flush({ ...job, is_archived: true, version: 2 });
    fixture.detectChanges();
    expect((fixture.nativeElement as HTMLElement).textContent).toContain('Archived');
    fixture.componentInstance.setArchived(fixture.componentInstance.adminJobs[0]);
    const restore = http.expectOne('/api/admin/jobs/job/archive');
    expect(restore.request.body).toEqual({ is_archived: false, expected_version: 2 });
    restore.flush({ ...job, is_archived: false, version: 3 });
  });

  it('filters Admin audit events by user, action and date', () => {
    const fixture = TestBed.createComponent(App);
    fixture.detectChanges();
    http.expectOne('/api/auth/me').flush({ id: 'admin', login_name: 'admin', role: 'admin' });
    http.expectOne('/api/admin/users').flush([{ id: 'hr', login_name: 'hr', is_active: true }]);
    http.expectOne('/api/admin/overview').flush({
      counts: { active_hr: 1, inactive_hr: 0, jobs: 0, applications: 0 }, hr_candidates: [], recent_activity: [],
    });
    const app = fixture.componentInstance;
    app.navigateAdmin('audit');
    http.expectOne((req) => req.url === '/api/admin/audit').flush([]);
    app.auditActor = 'hr';
    app.auditAction = 'JOB_UPDATED';
    app.auditFrom = '2026-01-01';
    app.auditTo = '2026-01-31';
    app.loadAudit();
    const request = http.expectOne((req) => req.url === '/api/admin/audit'
      && req.params.get('actor_id') === 'hr' && req.params.get('action') === 'JOB_UPDATED'
      && req.params.get('date_from') === '2026-01-01' && req.params.get('date_to') === '2026-01-31');
    request.flush([{ id: 'event', actor_user_id: 'hr', action: 'JOB_UPDATED', target_type: 'job',
      target_id: 'job', changes: { fields: ['title'] }, created_at: '2026-01-10T00:00:00Z',
      person: 'Synthetic HR', action_label: 'Updated job', item: 'Engineer', change_label: '—' },
      { id: 'role-event', actor_user_id: 'admin', action: 'USER_ROLE_CHANGED', target_type: 'user',
        target_id: 'hr', changes: { old_role: 'hr', new_role: 'admin' }, created_at: '2026-01-10T00:00:00Z',
        person: 'Synthetic Admin', action_label: 'Changed account role', item: 'Synthetic HR',
        change_label: 'Changed role: HR → Admin' }]);
    fixture.detectChanges();
    expect((fixture.nativeElement as HTMLElement).textContent).toContain('Updated job');
    expect((fixture.nativeElement as HTMLElement).textContent).toContain('Engineer');
    expect((fixture.nativeElement as HTMLElement).textContent).toContain('Changed role: HR → Admin');
    expect((fixture.nativeElement as HTMLElement).textContent).not.toContain('JOB_UPDATED');
  });

  it('requests the next audit page without displaying raw IDs', () => {
    const fixture = TestBed.createComponent(App);
    fixture.detectChanges();
    http.expectOne('/api/auth/me').flush({ id: 'admin', login_name: 'admin', role: 'admin' });
    http.expectOne('/api/admin/users').flush([]);
    http.expectOne('/api/admin/overview').flush({
      counts: { active_hr: 0, inactive_hr: 0, jobs: 0, applications: 0 }, hr_candidates: [], recent_activity: [],
    });
    const app = fixture.componentInstance;
    app.navigateAdmin('audit');
    const row = { id: 'raw-event', actor_user_id: 'raw-actor', action: 'STATUS_CHANGED',
      target_type: 'application', target_id: 'raw-target', changes: {}, created_at: '2026-01-01T00:00:00Z',
      person: 'Synthetic HR', action_label: 'Changed status', item: 'Application #1 – Engineer',
      change_label: 'Changed status: New → Shortlisted' };
    http.expectOne((req) => req.url === '/api/admin/audit' && req.params.get('offset') === '0')
      .flush(Array.from({ length: 26 }, (_, index) => ({ ...row, id: `raw-event-${index}` })));
    fixture.detectChanges();
    expect(app.auditHasNext).toBe(true);
    expect((fixture.nativeElement as HTMLElement).textContent).toContain('Application #1 – Engineer');
    expect((fixture.nativeElement as HTMLElement).textContent).not.toContain('raw-target');
    app.changeAuditPage(1);
    http.expectOne((req) => req.url === '/api/admin/audit' && req.params.get('offset') === '25').flush([]);
    expect(app.auditHasNext).toBe(false);
  });

  it('shows aggregate Admin reports and unknown historical attribution', () => {
    const fixture = TestBed.createComponent(App);
    fixture.detectChanges();
    http.expectOne('/api/auth/me').flush({ id: 'admin', login_name: 'admin', role: 'admin' });
    http.expectOne('/api/admin/users').flush([]);
    http.expectOne('/api/admin/overview').flush({
      counts: { active_hr: 1, inactive_hr: 0, jobs: 1, applications: 2 }, hr_candidates: [], recent_activity: [],
    });
    fixture.componentInstance.navigateAdmin('reports');
    http.expectOne('/api/admin/reports').flush({
      jobs_per_day: [{ day: '2026-01-01', count: 1 }],
      applications_per_day: [{ day: '2026-01-01', count: 2 }],
      hr_activity: [{ user_id: 'hr', login_name: 'hr', count: 3 }],
      unknown_attribution: { jobs: 1, applications: 0 },
      hr_recruitment: [{ user_id: 'hr', login_name: 'hr', jobs_created: 2, uploads: 3, reviews: 4, current_hires: 1 }],
      unknown_hire_attribution: 1,
    });
    fixture.detectChanges();
    const text = (fixture.nativeElement as HTMLElement).textContent;
    expect(text).toContain('2026-01-01: 2');
    expect(text).toContain('hr: 3 events');
    expect(text).toContain('Unknown historical attribution: 1 jobs');
    expect(text).toContain('Recruitment counts per current or former HR user');
    expect(text).toContain('1 current hires');
    http.expectNone('/api/admin/reports/hired');
  });

  it('does not expose a hired-list control in aggregate reports', () => {
    const fixture = TestBed.createComponent(App);
    fixture.detectChanges();
    http.expectOne('/api/auth/me').flush({ id: 'admin', login_name: 'admin', role: 'admin' });
    http.expectOne('/api/admin/users').flush([]);
    http.expectOne('/api/admin/overview').flush({
      counts: { active_hr: 0, inactive_hr: 0, jobs: 0, applications: 0 }, hr_candidates: [], recent_activity: [],
    });
    fixture.componentInstance.navigateAdmin('reports');
    http.expectOne('/api/admin/reports').flush({
      jobs_per_day: [], applications_per_day: [], hr_activity: [],
      unknown_attribution: { jobs: 0, applications: 0 }, hr_recruitment: [], unknown_hire_attribution: 0,
    });
    fixture.detectChanges();
    expect((fixture.nativeElement as HTMLElement).textContent).not.toContain('View hired list');
    http.expectNone('/api/admin/reports/hired');
  });

  it('does not show removed settings or notifications', () => {
    const fixture = TestBed.createComponent(App);
    fixture.detectChanges();
    http.expectOne('/api/auth/me').flush({ id: 'admin', login_name: 'admin', role: 'admin' });
    http.expectOne('/api/admin/users').flush([]);
    http.expectOne('/api/admin/overview').flush({
      counts: { active_hr: 0, inactive_hr: 0, jobs: 0, applications: 0 }, hr_candidates: [], recent_activity: [],
    });
    fixture.detectChanges();
    const text = (fixture.nativeElement as HTMLElement).textContent;
    expect(text).not.toContain('System Settings');
    expect(text).not.toContain('Notifications');
  });

  it('uses the platform theme only when no browser preference exists', () => {
    localStorage.removeItem('resume-screening-theme');
    const fixture = TestBed.createComponent(App);
    fixture.detectChanges();
    http.expectOne('/api/auth/me').flush({ id: 'hr', login_name: 'hr', role: 'hr', default_theme: 'dark' });
    http.expectOne('/api/jobs').flush([]);
    http.expectOne('/api/applications').flush([]);
    expect(document.documentElement.dataset['theme']).toBe('dark');
    expect(localStorage.getItem('resume-screening-theme')).toBeNull();
    localStorage.setItem('resume-screening-theme', 'light');
    document.documentElement.dataset['theme'] = 'light';
    const another = TestBed.createComponent(App);
    another.detectChanges();
    http.expectOne('/api/auth/me').flush({ id: 'hr', login_name: 'hr', role: 'hr', default_theme: 'dark' });
    http.expectOne('/api/jobs').flush([]);
    http.expectOne('/api/applications').flush([]);
    expect(document.documentElement.dataset['theme']).toBe('light');
    localStorage.removeItem('resume-screening-theme');
    delete document.documentElement.dataset['theme'];
  });

  it('disables archived jobs in the HR upload selector', () => {
    const fixture = TestBed.createComponent(App);
    fixture.detectChanges();
    http.expectOne('/api/auth/me').flush({ id: 'hr', login_name: 'hr', role: 'hr' });
    http.expectOne('/api/jobs').flush([{ id: 'job', title: 'Engineer', is_archived: true, skills: [],
      min_experience_years: 0, max_experience_years: 1, version: 1 }]);
    http.expectOne('/api/applications').flush([]);
    fixture.componentInstance.navigate('upload');
    fixture.detectChanges();
    const option = (fixture.nativeElement as HTMLElement)
      .querySelector<HTMLOptionElement>('select[name="uploadJob"] option[value="job"]');
    expect(option?.disabled).toBe(true);
    expect(option?.textContent).toContain('Archived');
  });

  it('shows sign in after an unauthenticated session check', async () => {
    const fixture = TestBed.createComponent(App);
    fixture.detectChanges();
    http.expectOne('/api/auth/me').flush({}, { status: 401, statusText: 'Unauthorized' });
    await fixture.whenStable();
    fixture.detectChanges();
    expect((fixture.nativeElement as HTMLElement).textContent).toContain('Sign in');
    expect(fixture.nativeElement.querySelector('nav')).toBeNull();
  });

  it('opens the selected recent application from the dashboard', () => {
    dashboardRecent = [{ id: 'one', name: 'Synthetic', job_title: 'Engineer', status: 'New' }];
    const fixture = TestBed.createComponent(App);
    fixture.detectChanges();
    http.expectOne('/api/auth/me').flush({ id: 'hr', login_name: 'hr', role: 'hr' });
    http.expectOne('/api/jobs').flush([]);
    http.expectOne('/api/applications').flush([]);
    fixture.detectChanges();
    (fixture.nativeElement as HTMLElement).querySelector<HTMLButtonElement>('.recent-list button')!.click();
    http.expectOne('/api/applications/one').flush({
      id: 'one', job_id: 'job', job_title: 'Engineer', status: 'New',
      effective: { name: 'Synthetic', skills: [] },
    });
    expect(fixture.componentInstance.section).toBe('applications');
    expect(fixture.componentInstance.selectedApplication?.id).toBe('one');
    fixture.destroy();
  });

  it('navigates the protected sections and groups unfiltered status history', async () => {
    personalResponse = { ...personalResponse, applications: 1,
      applications_by_status: { ...personalResponse.applications_by_status, 'In Review': 1 },
      recent_application_ids: ['one'] };
    const fixture = TestBed.createComponent(App);
    fixture.detectChanges();
    http.expectOne('/api/auth/me').flush({ id: '1', login_name: 'hr', role: 'hr' });
    http.expectOne('/api/jobs').flush([]);
    const application = {
      id: 'one', job_id: 'job', job_title: 'Engineer', status: 'In Review', version: 1,
      effective: { name: 'Synthetic' }, original: {}, corrections: {}, verification: {}, missing: [],
      candidate_version: 1, correction_version: 1, processing_state: 'COMPLETED', failure_code: null,
      status_history: [{ old_status: 'New', new_status: 'In Review', changed_by: 'hr',
        changed_by_login: 'hr', changed_at: '2026-12-26T00:00:00Z' }],
    };
    http.expectOne('/api/applications').flush([application]);
    fixture.detectChanges();
    expect((fixture.nativeElement as HTMLElement).textContent).toContain('In Review1');
    const nav = fixture.nativeElement.querySelector('nav') as HTMLElement;
    const clickNav = (label: string) => {
      Array.from(nav.querySelectorAll('button')).find((button) => button.textContent?.includes(label))?.click();
    };
    clickNav('Job Openings');
    http.expectOne('/api/jobs/saved').flush([]);
    http.expectOne('/api/jobs').flush([]);
    http.expectOne('/api/applications').flush([application]);
    await fixture.whenStable();
    fixture.detectChanges();
    expect((fixture.nativeElement as HTMLElement).textContent).toContain('Existing job openings');
    clickNav('Upload Resume');
    await fixture.whenStable();
    fixture.detectChanges();
    expect((fixture.nativeElement as HTMLElement).textContent).toContain('Upload and extract');
    clickNav('Status');
    await fixture.whenStable();
    fixture.detectChanges();
    expect((fixture.nativeElement as HTMLElement).textContent).toContain('New → In Review');
    (fixture.nativeElement.querySelector('.workspace button.secondary') as HTMLButtonElement).click();
    http.expectOne('/api/applications/one').flush(application);
    await fixture.whenStable();
    fixture.detectChanges();
    expect((fixture.nativeElement as HTMLElement).textContent).toContain('Change status');
  });

  it('replaces the filtered list with a review and restores its scroll after confirming unsaved edits', async () => {
    const fixture = TestBed.createComponent(App);
    fixture.detectChanges();
    http.expectOne('/api/auth/me').flush({ id: 'hr', login_name: 'hr', role: 'hr' });
    http.expectOne('/api/jobs').flush([]);
    http.expectOne('/api/applications').flush([]);
    const app = fixture.componentInstance;
    app.navigate('applications');
    app.filterStatus = 'New';
    app.applyFilters();
    const application = {
      id: 'one', job_id: 'job', job_title: 'Engineer', status: 'New', version: 1,
      candidate_version: 1, correction_version: 1, processing_state: 'COMPLETED', failure_code: null,
      original: {}, effective: { name: 'Synthetic' }, corrections: {}, verification: {}, missing: [],
    };
    http.expectOne((request) => request.url === '/api/applications' && request.params.get('status') === 'New')
      .flush([application]);
    fixture.detectChanges();
    vi.spyOn(window, 'scrollY', 'get').mockReturnValue(420);
    const review = Array.from(fixture.nativeElement.querySelectorAll('button') as NodeListOf<HTMLButtonElement>)
      .find((button) => button.textContent?.trim() === 'Review')!;
    review.click();
    fixture.detectChanges();
    expect(fixture.nativeElement.textContent).toContain('Loading candidate');
    expect(fixture.nativeElement.querySelector('select[name="filterStatus"]')).toBeNull();
    http.expectOne('/api/applications/one').flush(application);
    await fixture.whenStable();
    fixture.detectChanges();
    expect(window.scrollTo).toHaveBeenCalledWith(0, 0);
    expect(fixture.nativeElement.textContent).toContain('Review candidate');
    app.profileDraft.name = 'Edited';
    const confirm = vi.spyOn(window, 'confirm').mockReturnValueOnce(false).mockReturnValueOnce(true);
    const back = Array.from(fixture.nativeElement.querySelectorAll('button') as NodeListOf<HTMLButtonElement>)
      .find((button) => button.textContent?.trim() === 'Back to Applications')!;
    back.click();
    expect(app.reviewOpen).toBe(true);
    back.click();
    fixture.detectChanges();
    await fixture.whenStable();
    await new Promise((resolve) => setTimeout(resolve, 0));
    fixture.detectChanges();
    expect(confirm).toHaveBeenCalledTimes(2);
    expect(app.filterStatus).toBe('New');
    expect(app.applications[0].id).toBe('one');
    expect(fixture.nativeElement.querySelector('select[name="filterStatus"]')).not.toBeNull();
    expect(window.scrollTo).toHaveBeenLastCalledWith(0, 420);
  });

  it('does not display an earlier candidate when review requests finish out of order', () => {
    stubReview = false;
    const fixture = TestBed.createComponent(App);
    fixture.detectChanges();
    http.expectOne('/api/auth/me').flush({ id: 'hr', login_name: 'hr', role: 'hr' });
    http.expectOne('/api/jobs').flush([]);
    http.expectOne('/api/applications').flush([]);
    const app = fixture.componentInstance;
    app.navigate('applications');
    app.openApplication('one');
    const first = http.expectOne('/api/applications/one');
    app.openApplication('two');
    const second = http.expectOne('/api/applications/two');
    const application = {
      id: 'two', job_id: 'job', job_title: 'Engineer', status: 'New', version: 1,
      candidate_version: 1, correction_version: 1, processing_state: 'COMPLETED', failure_code: null,
      original: {}, effective: { name: 'Second' }, corrections: {}, verification: {}, missing: [],
    };
    second.flush(application);
    const recorded = http.expectOne('/api/applications/two/review');
    expect(recorded.request.body).toEqual({});
    recorded.flush(null);
    first.flush({ ...application, id: 'one', effective: { name: 'First' } });
    http.expectNone('/api/applications/one/review');
    expect(app.selectedApplication?.id).toBe('two');
    fixture.detectChanges();
    expect(fixture.nativeElement.textContent).not.toContain('First');
  });

  it('shows HR jobs after sign in', async () => {
    const fixture = TestBed.createComponent(App);
    fixture.detectChanges();
    http.expectOne('/api/auth/me').flush({}, { status: 401, statusText: 'Unauthorized' });
    const app = fixture.componentInstance;
    app.loginName = 'hr';
    app.loginPassword = 'synthetic-password';
    app.signIn();
    http.expectOne('/api/auth/login').flush({ id: '1', login_name: 'hr', role: 'hr' });
    http.expectOne('/api/jobs').flush([]);
    http.expectOne('/api/applications').flush([]);
    await fixture.whenStable();
    fixture.detectChanges();
    expect((fixture.nativeElement as HTMLElement).textContent).toContain('No jobs yet');
  });

  it('shows the signed-in HR profile without editable credentials', async () => {
    personalResponse = { ...personalResponse, jobs: 2, applications: 4, reviews: 3,
      pending_reviews: 1, status_changes: 5, recent_activity: [{
        kind: 'status_changed', target_id: 'a', job_title: 'Synthetic job',
        old_status: 'New', new_status: 'In Review', occurred_at: '2026-01-01T10:00:00.000Z',
      }] };
    const fixture = TestBed.createComponent(App);
    fixture.detectChanges();
    http.expectOne('/api/auth/me').flush({ id: '1', login_name: 'hr-test', role: 'hr' });
    http.expectOne('/api/jobs').flush([]);
    http.expectOne('/api/applications').flush([]);
    fixture.detectChanges();
    const nav = fixture.nativeElement.querySelector('nav') as HTMLElement;
    Array.from(nav.querySelectorAll('button')).find((button) => button.textContent?.includes('My Profile'))?.click();
    await fixture.whenStable();
    fixture.detectChanges();
    const workspace = fixture.nativeElement.querySelector('.workspace') as HTMLElement;
    expect(workspace.textContent).toContain('Login name: hr-test');
    expect(workspace.textContent).toContain('Role: hr');
    expect(workspace.textContent).toContain('Jobs created: 2');
    expect(workspace.textContent).toContain('Resumes uploaded: 4');
    expect(workspace.textContent).toContain('Status changes: 5');
    expect(workspace.textContent).toContain('Applications reviewed: 3');
    expect(workspace.textContent).toContain('My uploads pending my review: 1');
    expect(workspace.textContent).toContain('earlier reviews cannot be recovered');
    expect(workspace.textContent).toContain('New → In Review');
    expect(workspace.textContent).toContain('Synthetic job');
    expect(Array.from(workspace.querySelectorAll('input')).map((input) => input.name))
      .toEqual(['hrPhone', 'hrOffice']);
  });

  it('records a review only after loading it and offers retry on failure', () => {
    stubReview = false;
    const fixture = TestBed.createComponent(App);
    fixture.detectChanges();
    http.expectOne('/api/auth/me').flush({ id: 'hr', login_name: 'hr', role: 'hr' });
    http.expectOne('/api/jobs').flush([]);
    http.expectOne('/api/applications').flush([]);
    const app = fixture.componentInstance;
    app.openApplication('one');
    http.expectNone('/api/applications/one/review');
    http.expectOne('/api/applications/one').flush({}, { status: 500, statusText: 'Server Error' });
    http.expectNone('/api/applications/one/review');
    app.openApplication('one');
    http.expectOne('/api/applications/one').flush({
      id: 'one', job_id: 'job', job_title: 'Engineer', status: 'New', version: 1,
      candidate_version: 1, correction_version: 1, processing_state: 'COMPLETED', failure_code: null,
      original: {}, effective: {}, corrections: {}, verification: {}, missing: [],
    });
    http.expectOne('/api/applications/one/review').flush({}, { status: 500, statusText: 'Server Error' });
    fixture.detectChanges();
    expect(app.reviewRecordFailed).toBe(true);
    expect((fixture.nativeElement as HTMLElement).textContent).toContain('Review could not be recorded');
    app.retryRecordReview();
    http.expectOne('/api/applications/one/review').flush(null);
    expect(app.reviewRecordFailed).toBe(false);
    expect(app.selectedApplication?.id).toBe('one');
  });

  it('ignores a review-recording failure after another candidate is opened', () => {
    stubReview = false;
    const fixture = TestBed.createComponent(App);
    fixture.detectChanges();
    http.expectOne('/api/auth/me').flush({ id: 'hr', login_name: 'hr', role: 'hr' });
    http.expectOne('/api/jobs').flush([]);
    http.expectOne('/api/applications').flush([]);
    const app = fixture.componentInstance;
    const application = {
      id: 'one', job_id: 'job', job_title: 'Engineer', status: 'New', version: 1,
      candidate_version: 1, correction_version: 1, processing_state: 'COMPLETED', failure_code: null,
      original: {}, effective: {}, corrections: {}, verification: {}, missing: [],
    };
    app.openApplication('one');
    http.expectOne('/api/applications/one').flush(application);
    const oldRequest = http.expectOne('/api/applications/one/review');
    app.openApplication('two');
    http.expectOne('/api/applications/two').flush({ ...application, id: 'two' });
    const currentRequest = http.expectOne('/api/applications/two/review');
    oldRequest.flush({}, { status: 500, statusText: 'Server Error' });
    expect(app.reviewRecordFailed).toBe(false);
    currentRequest.flush(null);
    expect(app.selectedApplication?.id).toBe('two');
    expect(app.reviewRecordLoading).toBe(false);
  });

  it('shows a retry instead of stale profile activity when loading fails', () => {
    stubPersonal = false;
    const fixture = TestBed.createComponent(App);
    fixture.detectChanges();
    http.expectOne('/api/auth/me').flush({ id: 'hr', login_name: 'hr', role: 'hr' });
    http.expectOne('/api/jobs').flush([]);
    http.expectOne('/api/applications').flush([]);
    http.expectOne('/api/me/recruitment-analytics').flush(personalResponse);
    const app = fixture.componentInstance;
    app.navigate('profile');
    http.expectOne('/api/me/recruitment-analytics').flush({}, { status: 500, statusText: 'Server Error' });
    fixture.detectChanges();
    expect((fixture.nativeElement as HTMLElement).textContent).toContain('Activity could not be loaded');
    app.retryPersonalAnalytics();
    http.expectOne('/api/me/recruitment-analytics').flush(personalResponse);
    fixture.detectChanges();
    expect((fixture.nativeElement as HTMLElement).textContent).toContain('No recorded activity yet');
    expect(app.error).toBe('');
  });

  it('saves and restores browser theme settings', async () => {
    localStorage.removeItem('resume-screening-theme');
    document.documentElement.dataset['theme'] = 'light';
    const fixture = TestBed.createComponent(App);
    fixture.detectChanges();
    http.expectOne('/api/auth/me').flush({ id: '1', login_name: 'hr', role: 'hr' });
    http.expectOne('/api/jobs').flush([]);
    http.expectOne('/api/applications').flush([]);
    fixture.detectChanges();
    const element = fixture.nativeElement as HTMLElement;
    const toggle = element.querySelector<HTMLButtonElement>('.app-rail [role="switch"]')!;
    expect(toggle.getAttribute('aria-checked')).toBe('false');
    toggle.click();
    await fixture.whenStable();
    fixture.detectChanges();
    expect(localStorage.getItem('resume-screening-theme')).toBe('dark');
    expect(document.documentElement.dataset['theme']).toBe('dark');
    expect(toggle.getAttribute('aria-checked')).toBe('true');
    const restored = TestBed.createComponent(App);
    expect(restored.componentInstance.theme).toBe('dark');
    restored.destroy();
    element.querySelector<HTMLButtonElement>('.theme-system')!.click();
    fixture.detectChanges();
    expect(localStorage.getItem('resume-screening-theme')).toBe('system');
    expect(element.querySelector('.theme-system')?.getAttribute('aria-pressed')).toBe('true');
    expect(element.querySelector('.workspace [role="switch"]')).toBeNull();
    expect(element.querySelector('nav')?.textContent).not.toContain('Settings');
    localStorage.removeItem('resume-screening-theme');
    delete document.documentElement.dataset['theme'];
  });

  it('shows personal theme controls for Admin without changing platform settings', () => {
    const fixture = TestBed.createComponent(App);
    fixture.detectChanges();
    http.expectOne('/api/auth/me').flush({ id: 'admin', login_name: 'admin', role: 'admin' });
    http.expectOne('/api/admin/users').flush([]);
    http.expectOne('/api/admin/overview').flush({
      counts: { active_hr: 0, inactive_hr: 0, jobs: 0, applications: 0 }, hr_candidates: [], recent_activity: [],
    });
    fixture.detectChanges();
    const element = fixture.nativeElement as HTMLElement;
    expect(element.querySelector('#admin-navigation [role="switch"]')).not.toBeNull();
    element.querySelector<HTMLButtonElement>('.theme-system')!.click();
    expect(localStorage.getItem('resume-screening-theme')).toBe('system');
    http.expectNone('/api/admin/settings');
    localStorage.removeItem('resume-screening-theme');
    delete document.documentElement.dataset['theme'];
  });

  it('updates the switch when the system theme changes', () => {
    localStorage.removeItem('resume-screening-theme');
    document.documentElement.dataset['theme'] = 'system';
    const media = new EventTarget();
    const add = vi.spyOn(media, 'addEventListener');
    const remove = vi.spyOn(media, 'removeEventListener');
    vi.stubGlobal('matchMedia', vi.fn(() => Object.assign(media, { matches: false })));
    const fixture = TestBed.createComponent(App);
    fixture.detectChanges();
    http.expectOne('/api/auth/me').flush({ id: 'hr', login_name: 'hr', role: 'hr' });
    http.expectOne('/api/jobs').flush([]);
    http.expectOne('/api/applications').flush([]);
    fixture.detectChanges();
    const toggle = (fixture.nativeElement as HTMLElement).querySelector('[role="switch"]')!;
    expect(toggle.getAttribute('aria-checked')).toBe('false');
    media.dispatchEvent(Object.assign(new Event('change'), { matches: true }));
    fixture.detectChanges();
    expect(toggle.getAttribute('aria-checked')).toBe('true');
    fixture.destroy();
    expect(remove).toHaveBeenCalledWith('change', add.mock.calls[0][1]);
    delete document.documentElement.dataset['theme'];
  });

  it('saves and removes a job using the signed-in user endpoint', async () => {
    const fixture = TestBed.createComponent(App);
    fixture.detectChanges();
    http.expectOne('/api/auth/me').flush({ id: '1', login_name: 'hr', role: 'hr' });
    const job = { id: 'job', title: 'Engineer', skills: [], min_experience_years: 0,
      max_experience_years: 3, vacancies: null, version: 1 };
    http.expectOne('/api/jobs').flush([job]);
    http.expectOne('/api/applications').flush([]);
    fixture.detectChanges();
    const nav = fixture.nativeElement.querySelector('nav') as HTMLElement;
    Array.from(nav.querySelectorAll('button')).find((button) => button.textContent?.includes('Job Openings'))?.click();
    http.expectOne('/api/jobs/saved').flush([]);
    http.expectOne('/api/jobs').flush([job]);
    http.expectOne('/api/applications').flush([]);
    await fixture.whenStable();
    fixture.detectChanges();
    const app = fixture.componentInstance;
    app.toggleSaved(job);
    const save = http.expectOne('/api/jobs/job/saved');
    expect(save.request.method).toBe('PUT');
    save.flush(null);
    expect(app.isSaved(job)).toBe(true);
    app.toggleSaved(job);
    const remove = http.expectOne('/api/jobs/job/saved');
    expect(remove.request.method).toBe('DELETE');
    remove.flush(null);
    expect(app.isSaved(job)).toBe(false);
  });

  it('shows real job statistics, filters and details with existing edit controls', async () => {
    personalResponse = { ...personalResponse, jobs: 3, applications: 3, jobs_without_my_uploads: 1,
      applications_by_job: [{ job_id: '1', count: 2 }, { job_id: '2', count: 1 }] };
    const fixture = TestBed.createComponent(App);
    fixture.detectChanges();
    http.expectOne('/api/auth/me').flush({ id: '1', login_name: 'hr', role: 'hr' });
    const skill = (id: string, name: string) => ({
      id, catalog_skill_id: id, display_name: name, requirement_type: 'must_have' as const, weight: 1,
    });
    const jobs = [
      { id: '1', title: 'Python Engineer', skills: [skill('p', 'Python')], min_experience_years: 1, max_experience_years: 4, version: 1 },
      { id: '2', title: 'Data Engineer', skills: [skill('s', 'SQL')], min_experience_years: 0, max_experience_years: 2, version: 1 },
      { id: '3', title: 'Analyst', skills: [skill('s', 'SQL')], min_experience_years: 0, max_experience_years: 3, version: 1 },
    ];
    const applications = [
      { id: 'a', job_id: '1', effective: {}, status: 'New' },
      { id: 'b', job_id: '1', effective: {}, status: 'New' },
      { id: 'c', job_id: '2', effective: {}, status: 'New' },
    ];
    http.expectOne('/api/jobs').flush(jobs);
    http.expectOne('/api/applications').flush(applications);
    fixture.detectChanges();
    const nav = fixture.nativeElement.querySelector('nav') as HTMLElement;
    Array.from(nav.querySelectorAll('button')).find((button) => button.textContent?.includes('Job Openings'))?.click();
    http.expectOne('/api/jobs/saved').flush([]);
    http.expectOne('/api/jobs').flush(jobs);
    http.expectOne('/api/applications').flush(applications);
    await fixture.whenStable();
    fixture.detectChanges();
    const element = fixture.nativeElement as HTMLElement;
    expect(Array.from(element.querySelectorAll('.stat strong')).map((item) => item.textContent?.trim())).toEqual(['3', '3', '1']);
    const rows = element.querySelectorAll('tbody tr');
    expect(rows).toHaveLength(3);
    expect(rows[0].querySelectorAll('td')[3].textContent?.trim()).toBe('2');
    expect(rows[2].querySelectorAll('td')[3].textContent?.trim()).toBe('0');
    const search = element.querySelector('input[type="search"]') as HTMLInputElement;
    search.value = 'ENGINEER';
    search.dispatchEvent(new Event('input'));
    const select = element.querySelector('.job-filters select') as HTMLSelectElement;
    select.value = 's';
    select.dispatchEvent(new Event('change'));
    await fixture.whenStable();
    fixture.detectChanges();
    expect(element.querySelectorAll('tbody tr')).toHaveLength(1);
    expect(element.querySelector('tbody')?.textContent).toContain('Data Engineer');
    search.value = 'missing';
    search.dispatchEvent(new Event('input'));
    await fixture.whenStable();
    fixture.detectChanges();
    expect(element.textContent).toContain('No jobs match these filters');
    (element.querySelector('.job-filters button') as HTMLButtonElement).click();
    await fixture.whenStable();
    fixture.detectChanges();
    expect(element.querySelectorAll('tbody tr')).toHaveLength(3);
    (element.querySelector('tbody button') as HTMLButtonElement).click();
    await fixture.whenStable();
    fixture.detectChanges();
    expect(element.querySelector('.job-details')?.textContent).toContain('Python Engineer');
    (element.querySelector('.job-details button') as HTMLButtonElement).click();
    await fixture.whenStable();
    fixture.detectChanges();
    expect((element.querySelector('input[name="title"]') as HTMLInputElement).value).toBe('Python Engineer');
    (element.querySelector('.job-form button.secondary') as HTMLButtonElement).click();
    await fixture.whenStable();
    fixture.detectChanges();
    const confirm = vi.spyOn(window, 'confirm').mockReturnValue(true);
    const deleteButton = Array.from(element.querySelectorAll('.job-details button'))
      .find((button) => button.textContent?.trim() === 'Delete') as HTMLButtonElement;
    deleteButton.click();
    const deletion = http.expectOne('/api/jobs/1');
    expect(deletion.request.method).toBe('DELETE');
    expect(deletion.request.body).toEqual({ expected_version: 1 });
    deletion.flush({ error: { code: 'JOB_HAS_APPLICATIONS', message: 'This job has applications and cannot be deleted.' } },
      { status: 409, statusText: 'Conflict' });
    confirm.mockRestore();
    await fixture.whenStable();
    fixture.detectChanges();
    expect(element.textContent).toContain('This job has applications and cannot be deleted.');
    (Array.from(element.querySelectorAll('.jobs-heading button'))
      .find((button) => button.textContent?.includes('Create Job')) as HTMLButtonElement).click();
    await fixture.whenStable();
    fixture.detectChanges();
    expect(element.querySelector('.job-form')?.textContent).toContain('Create job');
    (element.querySelector('.job-form button.secondary') as HTMLButtonElement).click();
    expect(element.querySelector('.jobs-heading [role="switch"]')).toBeNull();
    expect(element.querySelectorAll('.quick-grid button')).toHaveLength(4);
    (element.querySelector('.quick-grid button') as HTMLButtonElement).click();
    await fixture.whenStable();
    fixture.detectChanges();
    expect(element.textContent).toContain('Upload and extract');
  });

  it('does not present fabricated personal counts when analytics fail', async () => {
    stubPersonal = false;
    const fixture = TestBed.createComponent(App);
    fixture.detectChanges();
    http.expectOne('/api/auth/me').flush({ id: '1', login_name: 'hr', role: 'hr' });
    http.expectOne('/api/me/recruitment-analytics').flush({ ...personalResponse, jobs: 1 });
    const jobs = [{ id: '1', title: 'Engineer', skills: [], min_experience_years: 0, max_experience_years: 1, version: 1 }];
    http.expectOne('/api/jobs').flush(jobs);
    http.expectOne('/api/applications').flush([{ id: 'a', job_id: '1', effective: {}, status: 'New' }]);
    fixture.detectChanges();
    const nav = fixture.nativeElement.querySelector('nav') as HTMLElement;
    Array.from(nav.querySelectorAll('button')).find((button) => button.textContent?.includes('Job Openings'))?.click();
    http.expectOne('/api/jobs/saved').flush([]);
    http.expectOne('/api/jobs').flush(jobs);
    http.expectOne('/api/applications').flush({}, { status: 500, statusText: 'Server Error' });
    http.expectOne('/api/me/recruitment-analytics').flush({}, { status: 500, statusText: 'Server Error' });
    await fixture.whenStable();
    fixture.detectChanges();
    const element = fixture.nativeElement as HTMLElement;
    expect(Array.from(element.querySelectorAll('.stat strong')).map((item) => item.textContent?.trim()))
      .toEqual(['Unavailable', 'Unavailable', 'Unavailable']);
    expect(element.querySelector('tbody tr td:nth-child(4)')?.textContent?.trim()).toBe('Unavailable');
  });

  it('uses personal analytics for job statistics despite shared application filters', async () => {
    personalResponse = { ...personalResponse, jobs: 1, applications: 2, jobs_without_my_uploads: 0,
      applications_by_job: [{ job_id: '1', count: 2 }] };
    const fixture = TestBed.createComponent(App);
    fixture.detectChanges();
    http.expectOne('/api/auth/me').flush({ id: '1', login_name: 'hr', role: 'hr' });
    const jobs = [{ id: '1', title: 'Engineer', skills: [], min_experience_years: 0, max_experience_years: 1, version: 1 }];
    http.expectOne('/api/jobs').flush(jobs);
    http.expectOne('/api/applications').flush({}, { status: 500, statusText: 'Server Error' });
    const app = fixture.componentInstance;
    app.filterStatus = 'Hired';
    app.applyFilters();
    http.expectOne((req) => req.url === '/api/applications' && req.params.get('status') === 'Hired').flush([]);
    app.navigate('jobs');
    http.expectOne('/api/jobs/saved').flush([]);
    http.expectOne('/api/jobs').flush(jobs);
    const all = http.expectOne('/api/applications');
    expect(all.request.params.keys()).toHaveLength(0);
    all.flush([{ id: 'a', job_id: '1' }, { id: 'b', job_id: '1' }]);
    await fixture.whenStable();
    fixture.detectChanges();
    expect(Array.from((fixture.nativeElement as HTMLElement).querySelectorAll('.stat strong'))
      .map((item) => item.textContent?.trim())).toEqual(['1', '2', '0']);
  });

  it('creates a job through the existing validated form', async () => {
    const fixture = TestBed.createComponent(App);
    fixture.detectChanges();
    http.expectOne('/api/auth/me').flush({ id: '1', login_name: 'hr', role: 'hr' });
    http.expectOne('/api/jobs').flush([]);
    http.expectOne('/api/applications').flush([]);
    fixture.componentInstance.navigate('jobs');
    http.expectOne('/api/jobs/saved').flush([]);
    http.expectOne('/api/jobs').flush([]);
    http.expectOne('/api/applications').flush([]);
    await fixture.whenStable();
    fixture.detectChanges();
    const element = fixture.nativeElement as HTMLElement;
    (Array.from(element.querySelectorAll('.jobs-heading button'))
      .find((button) => button.textContent?.includes('Create Job')) as HTMLButtonElement).click();
    await fixture.whenStable();
    fixture.detectChanges();
    const app = fixture.componentInstance;
    app.draft = { title: 'Engineer', minimum: 1, maximum: 3, vacancies: 2,
      skills: [{ catalogSkillId: 'p', displayName: 'Python', requirementType: 'must_have', weight: 1 }] };
    app.saveJob();
    const request = http.expectOne('/api/jobs');
    expect(request.request.method).toBe('POST');
    expect(request.request.body).toEqual({ title: 'Engineer', min_experience_years: 1, max_experience_years: 3, vacancies: 2,
      skills: [{ catalog_skill_id: 'p', requirement_type: 'must_have', weight: 1 }] });
    request.flush({ id: 'job' });
    http.expectOne('/api/jobs').flush([{ id: 'job', title: 'Engineer', skills: [],
      min_experience_years: 1, max_experience_years: 3, version: 1 }]);
    await fixture.whenStable();
    fixture.detectChanges();
    expect(element.querySelector('tbody')?.textContent).toContain('Engineer');
    expect(element.querySelector('.job-form')).toBeNull();
  });

  it('keeps review order off until requested and displays ties, inputs and unresolved applications', async () => {
    const fixture = TestBed.createComponent(App);
    fixture.detectChanges();
    http.expectOne('/api/auth/me').flush({ id: '1', login_name: 'hr', role: 'hr' });
    const job = { id: 'job', title: 'Engineer', skills: [], min_experience_years: 0,
      max_experience_years: 3, vacancies: 2, version: 1 };
    http.expectOne('/api/jobs').flush([job]);
    http.expectOne('/api/applications').flush([]);
    const app = fixture.componentInstance;
    app.navigate('jobs');
    http.expectOne('/api/jobs/saved').flush([]);
    http.expectOne('/api/jobs').flush([job]);
    http.expectOne('/api/applications').flush([]);
    app.selectJob(job);
    fixture.detectChanges();
    http.expectNone('/api/jobs/job/review-order');
    expect(app.showReviewOrder).toBe(false);
    expect((fixture.nativeElement as HTMLElement).textContent).toContain('Vacancies: 2');
    app.toggleReviewOrder();
    http.expectOne('/api/jobs/job/review-order').flush({
      formula: 'Verified matched skill weights / all job skill weights × 100',
      ordered: [
        { application_id: 'a', display_name: 'Synthetic A', matched_weight: '2', total_weight: '3',
          percentage: 66.67, rank: 1, tied: true },
        { application_id: 'b', display_name: 'Synthetic B', matched_weight: '2', total_weight: '3',
          percentage: 66.67, rank: 1, tied: true },
      ],
      needs_review: [{ application_id: 'c', display_name: 'Synthetic C', reason: 'Skill results are outdated.' }],
    });
    await fixture.whenStable();
    fixture.detectChanges();
    const text = (fixture.nativeElement as HTMLElement).querySelector('.job-details')?.textContent || '';
    expect(text).toContain('2 / 3 weight');
    expect(text).toContain('tied');
    expect(text).toContain('Synthetic C');
    expect(text).toContain('outdated');
    expect(text).toContain('experience is not');
    app.loadReviewOrder();
    http.expectOne('/api/jobs/job/review-order').flush({}, { status: 500, statusText: 'Server Error' });
    expect(app.reviewOrderFailed).toBe(true);
    app.loadReviewOrder();
    http.expectOne('/api/jobs/job/review-order').flush({ formula: 'Formula', ordered: [], needs_review: [] });
    fixture.detectChanges();
    expect((fixture.nativeElement as HTMLElement).textContent).toContain('No applications for this job yet.');
    expect(app.error).toBe('');
    app.loadReviewOrder();
    http.expectOne('/api/jobs/job/review-order').flush({
      formula: 'Formula', ordered: [],
      needs_review: [{ application_id: 'c', display_name: 'Synthetic C', reason: 'Missing results.' }],
    });
    fixture.detectChanges();
    const review = (fixture.nativeElement as HTMLElement).querySelector('.job-details .list button') as HTMLButtonElement;
    review.click();
    http.expectOne('/api/applications/c').flush({
      id: 'c', job_id: 'job', job_title: 'Engineer', status: 'New', version: 1,
      candidate_version: 1, correction_version: 1, processing_state: 'COMPLETED', failure_code: null,
      original: {}, effective: {}, corrections: {}, verification: {}, missing: [],
    });
    expect(app.reviewOpen).toBe(true);
    expect(app.selectedApplication?.id).toBe('c');
    expect(app.showReviewOrder).toBe(false);
  });

  it('does not display an earlier job order after switching jobs', () => {
    const fixture = TestBed.createComponent(App);
    fixture.detectChanges();
    http.expectOne('/api/auth/me').flush({ id: '1', login_name: 'hr', role: 'hr' });
    const first = { id: 'first', title: 'First', skills: [], min_experience_years: 0,
      max_experience_years: 1, vacancies: null, version: 1 };
    const second = { ...first, id: 'second', title: 'Second' };
    http.expectOne('/api/jobs').flush([first, second]);
    http.expectOne('/api/applications').flush([]);
    const app = fixture.componentInstance;
    app.selectJob(first);
    app.toggleReviewOrder();
    const oldRequest = http.expectOne('/api/jobs/first/review-order');
    app.selectJob(second);
    expect(app.showReviewOrder).toBe(false);
    app.toggleReviewOrder();
    const newRequest = http.expectOne('/api/jobs/second/review-order');
    oldRequest.flush({ formula: 'Old job', ordered: [], needs_review: [] });
    expect(app.reviewOrder).toBeNull();
    newRequest.flush({ formula: 'Current job', ordered: [], needs_review: [] });
    expect(app.reviewOrder?.formula).toBe('Current job');
  });

  it('keeps unsaved job edits on a version conflict and reloads the latest version', async () => {
    const fixture = TestBed.createComponent(App);
    fixture.detectChanges();
    http.expectOne('/api/auth/me').flush({ id: '1', login_name: 'hr', role: 'hr' });
    const job = {
      id: 'job', title: 'Engineer', skills: [{
        id: 'skill', catalog_skill_id: 'catalog-skill', display_name: 'Python',
        requirement_type: 'must_have' as const, weight: 1,
      }],
      min_experience_years: 1, max_experience_years: 4, vacancies: null, version: 1,
    };
    http.expectOne('/api/jobs').flush([job]);
    http.expectOne('/api/applications').flush([]);
    const app = fixture.componentInstance;
    app.edit(job);
    app.draft.title = 'Unsaved change';
    app.draft.vacancies = 0;
    app.saveJob();
    expect(app.error).toContain('positive whole number');
    http.expectNone('/api/jobs/job');
    app.draft.vacancies = 5;
    app.saveJob();
    http.expectOne('/api/jobs/job').flush(
      { error: { code: 'STALE_VERSION', message: 'Someone else updated this record. Reload and try again.' } },
      { status: 409, statusText: 'Conflict' },
    );
    expect(app.stale).toBe(true);
    expect(app.draft.title).toBe('Unsaved change');
    expect(app.draft.vacancies).toBe(5);
    app.loadJobs(true);
    http.expectOne('/api/jobs').flush([{ ...job, title: 'Latest', version: 2 }]);
    await fixture.whenStable();
    expect(app.draft.title).toBe('Unsaved change');
    expect(app.editingVersion).toBe(2);
  });

  it('shows extraction evidence and saves only edited profile fields', async () => {
    const fixture = TestBed.createComponent(App);
    fixture.detectChanges();
    http.expectOne('/api/auth/me').flush({ id: '1', login_name: 'hr', role: 'hr' });
    http.expectOne('/api/jobs').flush([]);
    http.expectOne('/api/applications').flush([]);
    const application = {
      id: 'application', job_id: 'job', job_title: 'Engineer', status: 'New', version: 1,
      candidate_version: 1, correction_version: 1, processing_state: 'COMPLETED', failure_code: null,
      original: { name: 'Synthetic Candidate', email: 'person@example.test', skills: ['Python'] },
      effective: { name: 'Synthetic Candidate', email: 'person@example.test', skills: ['Python'] },
      corrections: {},
      verification: {
        name: { state: 'verified' as const, source_line: 'Synthetic Candidate' },
        skills: [{ value: 'Python', state: 'verified' as const, source_line: 'Skills: Python' }],
      },
      missing: [],
    };
    const app = fixture.componentInstance;
    app.showApplication(application);
    fixture.detectChanges();
    expect((fixture.nativeElement as HTMLElement).textContent).toContain('Skills: Python');
    app.profileDraft.name = 'Corrected name';
    app.statusDraft = 'In Review';
    app.saveProfile();
    const request = http.expectOne('/api/applications/application/details');
    expect(request.request.body).toEqual({ expected_version: 1, name: 'Corrected name' });
    request.flush({ ...application, effective: { ...application.effective, name: 'Corrected name' },
      corrections: { name: 'Corrected name' }, correction_version: 2 });
    http.expectOne('/api/applications').flush([]);
    await fixture.whenStable();
    fixture.detectChanges();
    expect((fixture.nativeElement as HTMLElement).textContent).toContain('HR corrected');
    expect(app.statusDraft).toBe('In Review');
  });

  it('runs matching and shows verified evidence, missing skills and experience', async () => {
    const fixture = TestBed.createComponent(App);
    fixture.detectChanges();
    http.expectOne('/api/auth/me').flush({ id: '1', login_name: 'hr', role: 'hr' });
    http.expectOne('/api/jobs').flush([]);
    http.expectOne('/api/applications').flush([]);
    const application = {
      id: 'application', job_id: 'job', job_title: 'Engineer', status: 'New', version: 1,
      candidate_version: 1, correction_version: 1, processing_state: 'COMPLETED', failure_code: null,
      original: {}, effective: { name: 'Synthetic', phone: '555-0101', skills: ['Python'] },
      corrections: {}, verification: {}, missing: [], has_readable_text: true,
      experience: { label: 'Within range', source_line: 'Total experience: 4 years' },
      matches: [],
    };
    const app = fixture.componentInstance;
    app.showApplication(application);
    app.runMatching();
    http.expectOne('/api/applications/application/matching').flush({
      ...application, matches: [
        { job_skill_id: 'one', skill_name: 'Python', status: 'matched', verification: 'verified',
          source_line: 'Skills: Python', evidence_quote: 'Python', freshness: 'Current' },
        { job_skill_id: 'two', skill_name: 'SQL', status: 'not_found', verification: null,
          source_line: null, evidence_quote: null, freshness: 'Current' },
      ],
    });
    http.expectOne('/api/applications').flush([]);
    await fixture.whenStable();
    fixture.detectChanges();
    const content = (fixture.nativeElement as HTMLElement).textContent;
    expect(content).toContain('Matched (verified)');
    expect(content).toContain('Skills: Python');
    expect(content).toContain('Not found in resume');
    expect(content).toContain('Within range');
  });

  it('allows comparison of readable resumes with incomplete profiles', async () => {
    const fixture = TestBed.createComponent(App);
    fixture.detectChanges();
    http.expectOne('/api/auth/me').flush({ id: '1', login_name: 'hr', role: 'hr' });
    http.expectOne('/api/jobs').flush([]);
    http.expectOne('/api/applications').flush([]);
    const app = fixture.componentInstance;
    app.showApplication({
      id: 'application', job_id: 'job', job_title: 'Engineer', status: 'New', version: 1,
      candidate_version: 1, correction_version: 1, processing_state: 'COMPLETED', failure_code: null,
      original: {}, effective: {}, corrections: {}, verification: {}, missing: ['name'],
      has_readable_text: true,
    });
    await fixture.whenStable();
    fixture.detectChanges();
    const buttons = Array.from(fixture.nativeElement.querySelectorAll('button')) as HTMLButtonElement[];
    expect(buttons.find((button) => button.textContent?.includes('Run skill comparison'))?.disabled).toBe(false);
  });

  it('labels outdated and unverified evidence and explains unreadable resumes', async () => {
    const fixture = TestBed.createComponent(App);
    fixture.detectChanges();
    http.expectOne('/api/auth/me').flush({ id: '1', login_name: 'hr', role: 'hr' });
    http.expectOne('/api/jobs').flush([]);
    http.expectOne('/api/applications').flush([]);
    fixture.componentInstance.showApplication({
      id: 'application', job_id: 'job', job_title: 'Engineer', status: 'New', version: 1,
      candidate_version: 1, correction_version: 1, processing_state: 'NO_READABLE_TEXT', failure_code: null,
      original: {}, effective: {}, corrections: {}, verification: {}, missing: [], has_readable_text: false,
      matches: [{ job_skill_id: 'one', skill_name: 'Python', status: 'unverified', verification: 'unverified',
        source_line: null, evidence_quote: 'invented text', freshness: 'Outdated' }],
    });
    await fixture.whenStable();
    fixture.detectChanges();
    const content = (fixture.nativeElement as HTMLElement).textContent;
    expect(content).toContain('Outdated');
    expect(content).toContain('Unverified quote: invented text');
    expect(content).toContain('Cannot verify - no readable text');
  });

  it('saves an explicit status change and shows its actor and history', async () => {
    const fixture = TestBed.createComponent(App);
    fixture.detectChanges();
    http.expectOne('/api/auth/me').flush({ id: '1', login_name: 'hr', role: 'hr' });
    http.expectOne('/api/jobs').flush([]);
    http.expectOne('/api/applications').flush([]);
    const application = {
      id: 'application', job_id: 'job', job_title: 'Engineer', status: 'New', version: 1,
      candidate_version: 1, correction_version: 1, processing_state: 'COMPLETED', failure_code: null,
      original: {}, effective: { name: 'Synthetic' }, corrections: {}, verification: {}, missing: [],
      status_history: [],
    };
    const app = fixture.componentInstance;
    app.showApplication(application);
    app.profileDraft.name = 'Unsaved name';
    fixture.detectChanges();
    await fixture.whenStable();
    fixture.detectChanges();
    const select = fixture.nativeElement.querySelector('select[name="applicationStatus"]') as HTMLSelectElement;
    select.value = 'In Review';
    select.dispatchEvent(new Event('change'));
    await fixture.whenStable();
    fixture.detectChanges();
    expect(app.statusDraft).toBe('In Review');
    select.form?.dispatchEvent(new Event('submit', { bubbles: true, cancelable: true }));
    const request = http.expectOne('/api/applications/application/status');
    expect(request.request.body).toEqual({ status: 'In Review', expected_version: 1 });
    request.flush({ ...application, status: 'In Review', version: 2, status_history: [
      { old_status: 'New', new_status: 'In Review', changed_by: 'hr-id',
        changed_by_login: 'hr', changed_at: '2026-12-26T00:00:00+00:00' },
    ] });
    http.expectOne('/api/applications').flush([]);
    await fixture.whenStable();
    fixture.detectChanges();
    expect(app.profileDraft.name).toBe('Unsaved name');
    const content = (fixture.nativeElement as HTMLElement).textContent;
    expect(content).toContain('New → In Review');
    expect(content).toContain('hr');
  });

  it('requires a reason and confirmation for Not Proceeding and preserves a stale draft', async () => {
    const fixture = TestBed.createComponent(App);
    fixture.detectChanges();
    http.expectOne('/api/auth/me').flush({ id: '1', login_name: 'hr', role: 'hr' });
    http.expectOne('/api/jobs').flush([]);
    http.expectOne('/api/applications').flush([]);
    const application = {
      id: 'application', job_id: 'job', job_title: 'Engineer', status: 'New', version: 1,
      candidate_version: 1, correction_version: 1, processing_state: 'COMPLETED', failure_code: null,
      original: {}, effective: {}, corrections: {}, verification: {}, missing: [],
    };
    const app = fixture.componentInstance;
    app.showApplication(application);
    app.statusDraft = 'Not Proceeding';
    app.saveStatus();
    expect(app.error).toContain('Enter a reason');
    http.expectNone('/api/applications/application/status');
    app.statusReasonDraft = 'Synthetic reason';
    const confirm = vi.spyOn(window, 'confirm').mockReturnValueOnce(false).mockReturnValue(true);
    app.saveStatus();
    http.expectNone('/api/applications/application/status');
    app.saveStatus();
    const request = http.expectOne('/api/applications/application/status');
    expect(request.request.body).toEqual({
      status: 'Not Proceeding', expected_version: 1, confirmed: true, reason: 'Synthetic reason',
    });
    request.flush({ error: { code: 'STALE_VERSION', message: 'Reload.' } },
      { status: 409, statusText: 'Conflict' });
    expect(app.statusReasonDraft).toBe('Synthetic reason');
    expect(app.statusDraft).toBe('Not Proceeding');
    app.reloadProfile();
    http.expectOne('/api/applications/application').flush({ ...application, version: 2 });
    app.saveStatus();
    const retry = http.expectOne('/api/applications/application/status');
    expect(retry.request.body).toEqual({
      status: 'Not Proceeding', expected_version: 2, confirmed: true, reason: 'Synthetic reason',
    });
    retry.flush({ ...application, status: 'Not Proceeding', version: 3, status_history: [
      { old_status: 'New', new_status: 'Not Proceeding', changed_by: 'hr',
        changed_by_login: 'hr', changed_at: '2026-12-27T00:00:00+00:00', reason: 'Synthetic reason' },
    ] });
    http.expectOne('/api/applications').flush([]);
    await fixture.whenStable();
    fixture.detectChanges();
    expect((fixture.nativeElement as HTMLElement).textContent).toContain('Reason: Synthetic reason');
    confirm.mockRestore();
  });

  it('preserves the selected status and profile draft on a stale status update', async () => {
    const fixture = TestBed.createComponent(App);
    fixture.detectChanges();
    http.expectOne('/api/auth/me').flush({ id: '1', login_name: 'hr', role: 'hr' });
    http.expectOne('/api/jobs').flush([]);
    http.expectOne('/api/applications').flush([]);
    const application = {
      id: 'application', job_id: 'job', job_title: 'Engineer', status: 'New', version: 1,
      candidate_version: 1, correction_version: 1, processing_state: 'COMPLETED', failure_code: null,
      original: {}, effective: { name: 'Synthetic' }, corrections: {}, verification: {}, missing: [],
    };
    const app = fixture.componentInstance;
    app.showApplication(application);
    app.profileDraft.name = 'Unsaved name';
    app.statusDraft = 'Interview';
    app.saveStatus();
    http.expectOne('/api/applications/application/status').flush(
      { error: { code: 'STALE_VERSION', message: 'Someone else updated this record. Reload and try again.' } },
      { status: 409, statusText: 'Conflict' },
    );
    expect(app.staleProfile).toBe(true);
    app.reloadProfile();
    http.expectOne('/api/applications/application').flush({ ...application, status: 'In Review', version: 2 });
    await fixture.whenStable();
    expect(app.statusDraft).toBe('Interview');
    expect(app.profileDraft.name).toBe('Unsaved name');
    expect(app.selectedApplication?.version).toBe(2);
  });

  it('generates a summary with evidence without changing the status or drafts', async () => {
    const fixture = TestBed.createComponent(App);
    fixture.detectChanges();
    http.expectOne('/api/auth/me').flush({ id: '1', login_name: 'hr', role: 'hr' });
    http.expectOne('/api/jobs').flush([]);
    http.expectOne('/api/applications').flush([]);
    const application = {
      id: 'application', job_id: 'job', job_title: 'Engineer', status: 'New', version: 1,
      candidate_version: 1, correction_version: 1, processing_state: 'COMPLETED', failure_code: null,
      original: {}, effective: { name: 'Synthetic' }, corrections: {}, verification: {}, missing: [],
      matches: [{ job_skill_id: 'one', skill_name: 'Python', status: 'matched' as const,
        verification: 'verified' as const, source_line: 'Skills: Python', evidence_quote: 'Python',
        freshness: 'Current' as const }],
    };
    const app = fixture.componentInstance;
    app.showApplication(application);
    app.profileDraft.name = 'Unsaved name';
    app.statusDraft = 'Interview';
    app.runSummary();
    http.expectOne('/api/applications/application/summary').flush({
      ...application, summary: { summary_text: 'Experience: Within range.\nPython: Matched (verified).', freshness: 'Current', format: 'deterministic', evidence: [
        { id: 'one', skill_name: 'Python', source_line: 'Skills: Python' },
      ] },
    });
    http.expectOne('/api/applications').flush([]);
    await fixture.whenStable();
    fixture.detectChanges();
    const content = (fixture.nativeElement as HTMLElement).textContent;
    expect(content).toContain('Experience: Within range.');
    expect(content).toContain('Python: Matched (verified).');
    expect(content).toContain('Skills: Python');
    expect(content).toContain('Decision support only');
    expect(app.selectedApplication?.status).toBe('New');
    expect(app.statusDraft).toBe('Interview');
    expect(app.profileDraft.name).toBe('Unsaved name');
  });

  it('marks an old summary outdated and blocks regeneration from outdated matches', async () => {
    const fixture = TestBed.createComponent(App);
    fixture.detectChanges();
    http.expectOne('/api/auth/me').flush({ id: '1', login_name: 'hr', role: 'hr' });
    http.expectOne('/api/jobs').flush([]);
    http.expectOne('/api/applications').flush([]);
    fixture.componentInstance.showApplication({
      id: 'application', job_id: 'job', job_title: 'Engineer', status: 'New', version: 1,
      candidate_version: 1, correction_version: 1, processing_state: 'COMPLETED', failure_code: null,
      original: {}, effective: {}, corrections: {}, verification: {}, missing: [],
      matches: [{ job_skill_id: 'one', skill_name: 'Python', status: 'matched', verification: 'verified',
        source_line: 'Python', evidence_quote: 'Python', freshness: 'Outdated' }],
      summary: { summary_text: 'Old summary', freshness: 'Outdated', format: 'legacy_ai', evidence: [] },
    });
    await fixture.whenStable();
    fixture.detectChanges();
    expect((fixture.nativeElement as HTMLElement).textContent).toContain('Outdated — rerun the comparison and summary.');
    expect((fixture.nativeElement as HTMLElement).textContent).toContain('Earlier AI-generated summary');
    const buttons = Array.from(fixture.nativeElement.querySelectorAll('button')) as HTMLButtonElement[];
    expect(buttons.find((button) => button.textContent?.includes('Generate summary'))?.disabled).toBe(true);
  });

  it('shows a completed in-flight comparison as outdated and keeps the unsaved draft', async () => {
    const fixture = TestBed.createComponent(App);
    fixture.detectChanges();
    http.expectOne('/api/auth/me').flush({ id: '1', login_name: 'hr', role: 'hr' });
    http.expectOne('/api/jobs').flush([]);
    http.expectOne('/api/applications').flush([]);
    const application = {
      id: 'application', job_id: 'job', job_title: 'Engineer', status: 'New', version: 1,
      candidate_version: 1, correction_version: 1, processing_state: 'COMPLETED', failure_code: null,
      original: {}, effective: { name: 'Synthetic' }, corrections: {}, verification: {}, missing: [],
    };
    const app = fixture.componentInstance;
    app.showApplication(application);
    app.profileDraft.name = 'Unsaved name';
    app.runMatching();
    http.expectOne('/api/applications/application/matching').flush({
      ...application, matches: [{ job_skill_id: 'removed', skill_name: 'Python', status: 'matched',
        verification: 'verified', source_line: 'Skills: Python', evidence_quote: 'Python', freshness: 'Outdated' }],
    });
    http.expectOne('/api/applications').flush([]);
    await fixture.whenStable();
    fixture.detectChanges();
    const content = (fixture.nativeElement as HTMLElement).textContent;
    expect(content).toContain('Inputs changed during comparison. The result is Outdated');
    expect(content.replace(/\s+/g, ' ')).toContain('Python — Outdated');
    expect(app.profileDraft.name).toBe('Unsaved name');
  });

  it('warns when a just-generated summary is outdated', async () => {
    const fixture = TestBed.createComponent(App);
    fixture.detectChanges();
    http.expectOne('/api/auth/me').flush({ id: '1', login_name: 'hr', role: 'hr' });
    http.expectOne('/api/jobs').flush([]);
    http.expectOne('/api/applications').flush([]);
    const application = {
      id: 'application', job_id: 'job', job_title: 'Engineer', status: 'New', version: 1,
      candidate_version: 1, correction_version: 1, processing_state: 'COMPLETED', failure_code: null,
      original: {}, effective: {}, corrections: {}, verification: {}, missing: [],
      matches: [{ job_skill_id: 'one', skill_name: 'Python', status: 'matched' as const,
        verification: 'verified' as const, source_line: 'Python', evidence_quote: 'Python',
        freshness: 'Current' as const }],
    };
    const app = fixture.componentInstance;
    app.showApplication(application);
    app.runSummary();
    http.expectOne('/api/applications/application/summary').flush({
      ...application, summary: { summary_text: 'Python: Matched (verified).', freshness: 'Outdated',
        format: 'deterministic', evidence: [] },
    });
    http.expectOne('/api/applications').flush([]);
    await fixture.whenStable();
    fixture.detectChanges();
    expect((fixture.nativeElement as HTMLElement).textContent).toContain(
      'Inputs changed during summary generation. The result is Outdated',
    );
    expect((fixture.nativeElement as HTMLElement).textContent).toContain('Outdated — rerun the comparison and summary.');
  });

  it('applies combined filters, shows selected profile skills and clears filters', async () => {
    const fixture = TestBed.createComponent(App);
    fixture.detectChanges();
    http.expectOne('/api/auth/me').flush({ id: '1', login_name: 'hr', role: 'hr' });
    http.expectOne('/api/jobs').flush([]);
    http.expectOne('/api/applications').flush([]);
    const app = fixture.componentInstance;
    app.navigate('applications');
    app.filterJobId = 'job-one';
    app.filterStatus = 'In Review';
    app.filterExperience = 'Within range';
    app.filterSkillDraft = [
      { catalogSkillId: 'js', displayName: 'JavaScript', requirementType: 'must_have', weight: 1 },
      { catalogSkillId: 'sql', displayName: 'SQL', requirementType: 'must_have', weight: 1 },
    ];
    app.applyFilters();
    const request = http.expectOne((req) => req.url === '/api/applications');
    expect(request.request.params.get('job_id')).toBe('job-one');
    expect(request.request.params.get('status')).toBe('In Review');
    expect(request.request.params.get('experience')).toBe('Within range');
    expect(request.request.params.getAll('skill_id')).toEqual(['js', 'sql']);
    request.flush([{
      id: 'application', job_id: 'job-one', job_title: 'Engineer', status: 'In Review', version: 1,
      effective: { name: 'Synthetic' }, filter_skill_matches: ['JavaScript'],
      filter_skill_evidence: [{ name: 'JavaScript', source_line: 'Used JS', verification: 'verified' }],
    }]);
    await fixture.whenStable();
    fixture.detectChanges();
    expect((fixture.nativeElement as HTMLElement).textContent).toContain('JavaScript — Verified');
    expect((fixture.nativeElement as HTMLElement).textContent).toContain('Source: Used JS');
    app.clearFilters();
    const unfiltered = http.expectOne('/api/applications');
    expect(unfiltered.request.params.keys()).toHaveLength(0);
    unfiltered.flush([]);
    await fixture.whenStable();
    fixture.detectChanges();
    expect(app.filterSkillDraft).toHaveLength(0);
    expect((fixture.nativeElement as HTMLElement).textContent).toContain('No applications yet.');
  });

  it('shows an explicit empty state for active filters', async () => {
    const fixture = TestBed.createComponent(App);
    fixture.detectChanges();
    http.expectOne('/api/auth/me').flush({ id: '1', login_name: 'hr', role: 'hr' });
    http.expectOne('/api/jobs').flush([]);
    http.expectOne('/api/applications').flush([]);
    const app = fixture.componentInstance;
    app.navigate('applications');
    app.filterStatus = 'Hired';
    app.applyFilters();
    http.expectOne((req) => req.url === '/api/applications' && req.params.get('status') === 'Hired').flush([]);
    await fixture.whenStable();
    fixture.detectChanges();
    expect((fixture.nativeElement as HTMLElement).textContent).toContain('No applications match these filters.');
  });

  it('does not present old results or a no-match message when filtering fails', async () => {
    const fixture = TestBed.createComponent(App);
    fixture.detectChanges();
    http.expectOne('/api/auth/me').flush({ id: '1', login_name: 'hr', role: 'hr' });
    http.expectOne('/api/jobs').flush([]);
    http.expectOne('/api/applications').flush([{
      id: 'application', job_id: 'job', job_title: 'Engineer', status: 'New',
      effective: { name: 'Synthetic' },
    }]);
    const app = fixture.componentInstance;
    app.navigate('applications');
    app.filterStatus = 'Hired';
    app.applyFilters();
    http.expectOne((req) => req.url === '/api/applications' && req.params.get('status') === 'Hired')
      .flush({}, { status: 500, statusText: 'Server Error' });
    await fixture.whenStable();
    fixture.detectChanges();
    const content = (fixture.nativeElement as HTMLElement).textContent;
    expect(content).toContain('Applications could not be loaded');
    expect(content).not.toContain('Synthetic');
    expect(content).not.toContain('No applications match these filters.');
  });

  it('ignores a filter response that arrives after a newer request', async () => {
    const fixture = TestBed.createComponent(App);
    fixture.detectChanges();
    http.expectOne('/api/auth/me').flush({ id: '1', login_name: 'hr', role: 'hr' });
    http.expectOne('/api/jobs').flush([]);
    http.expectOne('/api/applications').flush([]);
    const app = fixture.componentInstance;
    app.navigate('applications');
    app.filterStatus = 'New';
    app.applyFilters();
    const oldRequest = http.expectOne((req) => req.params.get('status') === 'New');
    app.filterStatus = 'Hired';
    app.applyFilters();
    http.expectOne((req) => req.params.get('status') === 'Hired').flush([]);
    oldRequest.flush([{ id: 'old', effective: { name: 'Old result' } }]);
    await fixture.whenStable();
    fixture.detectChanges();
    expect((fixture.nativeElement as HTMLElement).textContent).not.toContain('Old result');
    expect((fixture.nativeElement as HTMLElement).textContent).toContain('No applications match these filters.');
  });
});

import { provideHttpClient } from '@angular/common/http';
import { HttpTestingController, provideHttpClientTesting } from '@angular/common/http/testing';
import { TestBed } from '@angular/core/testing';
import { App } from './app';

describe('App', () => {
  let http: HttpTestingController;

  beforeEach(async () => {
    await TestBed.configureTestingModule({
      imports: [App],
      providers: [provideHttpClient(), provideHttpClientTesting()],
    }).compileComponents();
    http = TestBed.inject(HttpTestingController);
  });

  afterEach(() => http.verify());

  it('shows sign in after an unauthenticated session check', async () => {
    const fixture = TestBed.createComponent(App);
    fixture.detectChanges();
    http.expectOne('/api/auth/me').flush({}, { status: 401, statusText: 'Unauthorized' });
    await fixture.whenStable();
    fixture.detectChanges();
    expect((fixture.nativeElement as HTMLElement).textContent).toContain('Sign in');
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

  it('keeps unsaved job edits on a version conflict and reloads the latest version', async () => {
    const fixture = TestBed.createComponent(App);
    fixture.detectChanges();
    http.expectOne('/api/auth/me').flush({ id: '1', login_name: 'hr', role: 'hr' });
    const job = {
      id: 'job', title: 'Engineer', skills: [{
        id: 'skill', catalog_skill_id: 'catalog-skill', display_name: 'Python',
        requirement_type: 'must_have' as const, weight: 1,
      }],
      min_experience_years: 1, max_experience_years: 4, version: 1,
    };
    http.expectOne('/api/jobs').flush([job]);
    http.expectOne('/api/applications').flush([]);
    const app = fixture.componentInstance;
    app.edit(job);
    app.draft.title = 'Unsaved change';
    app.saveJob();
    http.expectOne('/api/jobs/job').flush(
      { error: { code: 'STALE_VERSION', message: 'Someone else updated this record. Reload and try again.' } },
      { status: 409, statusText: 'Conflict' },
    );
    expect(app.stale).toBe(true);
    expect(app.draft.title).toBe('Unsaved change');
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
      ...application, summary: { summary_text: 'Python is mentioned.', freshness: 'Current', evidence: [
        { id: 'one', skill_name: 'Python', source_line: 'Skills: Python' },
      ] },
    });
    http.expectOne('/api/applications').flush([]);
    await fixture.whenStable();
    fixture.detectChanges();
    const content = (fixture.nativeElement as HTMLElement).textContent;
    expect(content).toContain('Python is mentioned.');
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
      summary: { summary_text: 'Old summary', freshness: 'Outdated', evidence: [] },
    });
    await fixture.whenStable();
    fixture.detectChanges();
    expect((fixture.nativeElement as HTMLElement).textContent).toContain('Outdated — rerun the comparison and summary.');
    const buttons = Array.from(fixture.nativeElement.querySelectorAll('button')) as HTMLButtonElement[];
    expect(buttons.find((button) => button.textContent?.includes('Generate summary'))?.disabled).toBe(true);
  });
});

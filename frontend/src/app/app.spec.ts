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
    expect(fixture.nativeElement.querySelector('nav')).toBeNull();
  });

  it('navigates the protected sections and groups unfiltered status history', async () => {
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
    expect((fixture.nativeElement as HTMLElement).textContent).toContain('In Review: 1');
    const nav = fixture.nativeElement.querySelector('nav') as HTMLElement;
    const clickNav = (label: string) => {
      Array.from(nav.querySelectorAll('button')).find((button) => button.textContent?.includes(label))?.click();
    };
    clickNav('Job Openings');
    http.expectOne('/api/jobs/saved').flush([]);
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
    await fixture.whenStable();
    fixture.detectChanges();
    expect((fixture.nativeElement as HTMLElement).textContent).toContain('Change status');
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
    expect(workspace.querySelector('input')).toBeNull();
  });

  it('saves and restores browser theme settings', async () => {
    const fixture = TestBed.createComponent(App);
    fixture.detectChanges();
    http.expectOne('/api/auth/me').flush({ id: '1', login_name: 'hr', role: 'hr' });
    http.expectOne('/api/jobs').flush([]);
    http.expectOne('/api/applications').flush([]);
    fixture.detectChanges();
    const nav = fixture.nativeElement.querySelector('nav') as HTMLElement;
    Array.from(nav.querySelectorAll('button')).find((button) => button.textContent?.includes('Settings'))?.click();
    await fixture.whenStable();
    fixture.detectChanges();
    const select = fixture.nativeElement.querySelector('.workspace select') as HTMLSelectElement;
    select.value = 'dark';
    select.dispatchEvent(new Event('change'));
    await fixture.whenStable();
    expect(localStorage.getItem('resume-screening-theme')).toBe('dark');
    expect(document.documentElement.dataset['theme']).toBe('dark');
    const restored = TestBed.createComponent(App);
    expect(restored.componentInstance.theme).toBe('dark');
    localStorage.removeItem('resume-screening-theme');
    delete document.documentElement.dataset['theme'];
  });

  it('saves and removes a job using the signed-in user endpoint', async () => {
    const fixture = TestBed.createComponent(App);
    fixture.detectChanges();
    http.expectOne('/api/auth/me').flush({ id: '1', login_name: 'hr', role: 'hr' });
    const job = { id: 'job', title: 'Engineer', skills: [], min_experience_years: 0, max_experience_years: 3, version: 1 };
    http.expectOne('/api/jobs').flush([job]);
    http.expectOne('/api/applications').flush([]);
    fixture.detectChanges();
    const nav = fixture.nativeElement.querySelector('nav') as HTMLElement;
    Array.from(nav.querySelectorAll('button')).find((button) => button.textContent?.includes('Job Openings'))?.click();
    http.expectOne('/api/jobs/saved').flush([]);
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
    }]);
    await fixture.whenStable();
    fixture.detectChanges();
    expect((fixture.nativeElement as HTMLElement).textContent).toContain('Selected profile skills: JavaScript');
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

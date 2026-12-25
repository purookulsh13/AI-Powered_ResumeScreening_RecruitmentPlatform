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
    await fixture.whenStable();
    fixture.detectChanges();
    expect((fixture.nativeElement as HTMLElement).textContent).toContain('No jobs yet');
  });

  it('keeps unsaved job edits on a version conflict and reloads the latest version', async () => {
    const fixture = TestBed.createComponent(App);
    fixture.detectChanges();
    http.expectOne('/api/auth/me').flush({ id: '1', login_name: 'hr', role: 'hr' });
    const job = {
      id: 'job', title: 'Engineer', skills: [{ id: 'skill', display_name: 'Python' }],
      min_experience_years: 1, max_experience_years: 4, version: 1,
    };
    http.expectOne('/api/jobs').flush([job]);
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
});

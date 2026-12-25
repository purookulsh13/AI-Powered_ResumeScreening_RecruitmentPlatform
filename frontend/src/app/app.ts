import { HttpClient, HttpErrorResponse } from '@angular/common/http';
import { ChangeDetectorRef, Component, OnInit, inject } from '@angular/core';
import { FormsModule } from '@angular/forms';

interface User {
  id: string;
  login_name: string;
  role: 'admin' | 'hr';
}

interface HRUser {
  id: string;
  login_name: string;
  is_active: boolean;
}

interface JobSkill {
  id: string;
  display_name: string;
}

interface Job {
  id: string;
  title: string;
  skills: JobSkill[];
  min_experience_years: number;
  max_experience_years: number;
  version: number;
}

interface JobDraft {
  title: string;
  skills: string;
  minimum: number | null;
  maximum: number | null;
}

@Component({
  selector: 'app-root',
  imports: [FormsModule],
  templateUrl: './app.html',
  styleUrl: './app.css',
})
export class App implements OnInit {
  private readonly http = inject(HttpClient);
  private readonly changeDetector = inject(ChangeDetectorRef);

  user: User | null = null;
  loading = true;
  workspaceLoading = false;
  busy = false;
  error = '';
  success = '';
  stale = false;
  loginName = '';
  loginPassword = '';
  newLoginName = '';
  newPassword = '';
  hrUsers: HRUser[] = [];
  jobs: Job[] = [];
  editingId: string | null = null;
  editingVersion = 0;
  draft: JobDraft = this.emptyDraft();

  ngOnInit(): void {
    this.http.get<User>('/api/auth/me').subscribe({
      next: (user) => {
        this.changeDetector.markForCheck();
        this.user = user;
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
        this.loginPassword = '';
        this.busy = false;
        this.loadWorkspace();
      },
      error: (error: HttpErrorResponse) => this.showError(error),
    });
  }

  signOut(): void {
    this.begin();
    this.http.post('/api/auth/logout', {}).subscribe({
      next: () => {
        this.changeDetector.markForCheck();
        this.user = null;
        this.hrUsers = [];
        this.jobs = [];
        this.cancelEdit();
        this.busy = false;
        this.success = 'Signed out.';
      },
      error: (error: HttpErrorResponse) => this.showError(error),
    });
  }

  loadWorkspace(): void {
    if (this.user?.role === 'admin') this.loadHR();
    if (this.user?.role === 'hr') this.loadJobs();
  }

  loadHR(): void {
    this.workspaceLoading = true;
    this.http.get<HRUser[]>('/api/admin/hr-users').subscribe({
      next: (users) => { this.changeDetector.markForCheck(); this.hrUsers = users; this.workspaceLoading = false; },
      error: (error: HttpErrorResponse) => { this.workspaceLoading = false; this.showError(error); },
    });
  }

  addHR(): void {
    this.begin();
    this.http.post('/api/admin/hr-users', {
      login_name: this.newLoginName,
      password: this.newPassword,
    }).subscribe({
      next: () => {
        this.changeDetector.markForCheck();
        this.newLoginName = '';
        this.newPassword = '';
        this.busy = false;
        this.success = 'HR account created.';
        this.loadHR();
      },
      error: (error: HttpErrorResponse) => this.showError(error),
    });
  }

  setActive(account: HRUser, active: boolean): void {
    this.begin();
    this.http.patch(`/api/admin/hr-users/${account.id}`, { is_active: active }).subscribe({
      next: () => {
        this.changeDetector.markForCheck();
        this.busy = false;
        this.success = active ? 'HR account activated.' : 'HR account deactivated.';
        this.loadHR();
      },
      error: (error: HttpErrorResponse) => this.showError(error),
    });
  }

  loadJobs(updateEditingVersion = false): void {
    this.workspaceLoading = true;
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
      error: (error: HttpErrorResponse) => { this.workspaceLoading = false; this.showError(error); },
    });
  }

  edit(job: Job): void {
    this.editingId = job.id;
    this.editingVersion = job.version;
    this.draft = {
      title: job.title,
      skills: job.skills.map((skill) => skill.display_name).join(', '),
      minimum: job.min_experience_years,
      maximum: job.max_experience_years,
    };
    this.error = '';
    this.success = '';
    this.stale = false;
  }

  cancelEdit(): void {
    this.editingId = null;
    this.editingVersion = 0;
    this.draft = this.emptyDraft();
    this.stale = false;
  }

  saveJob(): void {
    this.begin();
    const body = {
      title: this.draft.title,
      skills: this.draft.skills.split(/[,\n]/).map((skill) => skill.trim()),
      min_experience_years: this.draft.minimum,
      max_experience_years: this.draft.maximum,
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
        if (this.editingId === job.id) this.cancelEdit();
        this.loadJobs();
      },
      error: (error: HttpErrorResponse) => this.showError(error),
    });
  }

  private emptyDraft(): JobDraft {
    return { title: '', skills: '', minimum: null, maximum: null };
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
          return;
        }
      }
    }
    this.error = 'The request failed. Check that the backend is running and try again.';
  }
}

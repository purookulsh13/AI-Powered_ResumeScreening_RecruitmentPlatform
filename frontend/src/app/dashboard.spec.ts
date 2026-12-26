import { provideHttpClient } from '@angular/common/http';
import { HttpTestingController, provideHttpClientTesting } from '@angular/common/http/testing';
import { TestBed } from '@angular/core/testing';
import { vi } from 'vitest';
import { Dashboard } from './dashboard';

const chart = vi.hoisted(() => ({ create: vi.fn(), update: vi.fn(), destroy: vi.fn() }));
vi.mock('chart.js', () => ({
  ArcElement: {}, DoughnutController: {}, Tooltip: {},
  Chart: class {
    static register() {}
    data: unknown;
    constructor(_context: unknown, config: { data: unknown }) {
      this.data = config.data;
      chart.create();
    }
    update() { chart.update(); }
    destroy() { chart.destroy(); }
  },
}));

describe('Dashboard', () => {
  let http: HttpTestingController;
  let visibility: 'visible' | 'hidden';
  const data = {
    jobs: 1,
    applications_by_status: { New: 1, 'In Review': 0, Shortlisted: 0, Interview: 0,
      Offer: 0, Hired: 0, 'Not Proceeding': 0 },
    recent_applications: [{ id: 'one', name: 'Synthetic', job_title: 'Engineer', status: 'New' }],
  };

  beforeEach(async () => {
    vi.useFakeTimers();
    visibility = 'visible';
    vi.spyOn(document, 'visibilityState', 'get').mockImplementation(() => visibility);
    vi.spyOn(HTMLCanvasElement.prototype, 'getContext')
      .mockReturnValue({} as CanvasRenderingContext2D);
    chart.create.mockClear();
    chart.update.mockClear();
    chart.destroy.mockClear();
    await TestBed.configureTestingModule({
      imports: [Dashboard],
      providers: [provideHttpClient(), provideHttpClientTesting()],
    }).compileComponents();
    http = TestBed.inject(HttpTestingController);
  });

  afterEach(() => {
    http.verify();
    vi.restoreAllMocks();
    vi.useRealTimers();
  });

  it('shows loading, accessible status values, a chart and the review action', () => {
    const fixture = TestBed.createComponent(Dashboard);
    const review = vi.fn();
    fixture.componentInstance.review.subscribe(review);
    fixture.detectChanges();
    expect((fixture.nativeElement as HTMLElement).textContent).toContain('Dashboard');
    expect(fixture.nativeElement.querySelector('[aria-label="Loading your dashboard"]')).not.toBeNull();
    http.expectOne('/api/dashboard').flush(data);
    fixture.detectChanges();
    const element = fixture.nativeElement as HTMLElement;
    expect(element.textContent).toContain('New1');
    expect(element.textContent).toContain('Synthetic');
    expect(chart.create).toHaveBeenCalled();
    element.querySelector<HTMLButtonElement>('.recent-list button')!.click();
    expect(review).toHaveBeenCalledWith('one');
    fixture.destroy();
    expect(chart.destroy).toHaveBeenCalled();
  });

  it('polls every 30 seconds only while visible and stops when destroyed', () => {
    const fixture = TestBed.createComponent(Dashboard);
    fixture.detectChanges();
    http.expectOne('/api/dashboard').flush(data);
    vi.advanceTimersByTime(29999);
    http.expectNone('/api/dashboard');
    vi.advanceTimersByTime(1);
    http.expectOne('/api/dashboard').flush(data);
    vi.advanceTimersByTime(30000);
    const pending = http.expectOne('/api/dashboard');
    visibility = 'hidden';
    document.dispatchEvent(new Event('visibilitychange'));
    expect(pending.cancelled).toBe(true);
    vi.advanceTimersByTime(90000);
    http.expectNone('/api/dashboard');
    visibility = 'visible';
    document.dispatchEvent(new Event('visibilitychange'));
    http.expectOne('/api/dashboard').flush(data);
    fixture.destroy();
    vi.advanceTimersByTime(30000);
    http.expectNone('/api/dashboard');
  });

  it('reports an error, retries, and displays empty states', () => {
    const fixture = TestBed.createComponent(Dashboard);
    fixture.detectChanges();
    http.expectOne('/api/dashboard').flush({}, { status: 500, statusText: 'Error' });
    fixture.detectChanges();
    const element = fixture.nativeElement as HTMLElement;
    expect(element.textContent).toContain('could not be loaded');
    element.querySelector<HTMLButtonElement>('button')!.click();
    http.expectOne('/api/dashboard').flush({
      jobs: 0, applications_by_status: { ...data.applications_by_status, New: 0 }, recent_applications: [],
    });
    fixture.detectChanges();
    expect(element.textContent).toContain('No jobs yet');
    expect(element.textContent).toContain('No applications yet');
    fixture.destroy();
  });

  it('reports session expiry to the app', () => {
    const fixture = TestBed.createComponent(Dashboard);
    const expired = vi.fn();
    fixture.componentInstance.sessionExpired.subscribe(expired);
    fixture.detectChanges();
    http.expectOne('/api/dashboard').flush({}, { status: 401, statusText: 'Unauthorized' });
    expect(expired).toHaveBeenCalled();
    fixture.destroy();
  });

  it('keeps status text available if the chart cannot be rendered', () => {
    vi.mocked(HTMLCanvasElement.prototype.getContext).mockReturnValue(null);
    const fixture = TestBed.createComponent(Dashboard);
    fixture.detectChanges();
    http.expectOne('/api/dashboard').flush(data);
    fixture.detectChanges();
    const element = fixture.nativeElement as HTMLElement;
    expect(element.textContent).toContain('Chart unavailable');
    expect(element.textContent).toContain('New1');
    fixture.destroy();
  });
});

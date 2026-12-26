import { DOCUMENT } from '@angular/common';
import { HttpErrorResponse } from '@angular/common/http';
import { Component, ElementRef, EventEmitter, OnDestroy, Output, ViewChild, effect, inject, signal } from '@angular/core';
import { takeUntilDestroyed } from '@angular/core/rxjs-interop';
import { ArcElement, Chart, DoughnutController, Tooltip } from 'chart.js';
import { EMPTY, Subject, catchError, distinctUntilChanged, fromEvent, interval, map, merge, of, startWith, switchMap, tap } from 'rxjs';
import { DashboardData, DashboardService } from './dashboard.service';

Chart.register(ArcElement, DoughnutController, Tooltip);

type DashboardState =
  | { kind: 'loading' }
  | { kind: 'error' }
  | { kind: 'ready'; data: DashboardData };

@Component({
  selector: 'app-dashboard',
  templateUrl: './dashboard.html',
  styleUrl: './dashboard.css',
})
export class Dashboard implements OnDestroy {
  @Output() readonly review = new EventEmitter<string>();
  @Output() readonly sessionExpired = new EventEmitter<HttpErrorResponse>();
  readonly statuses = ['New', 'In Review', 'Shortlisted', 'Interview', 'Offer', 'Hired', 'Not Proceeding'];
  readonly state = signal<DashboardState>({ kind: 'loading' });
  readonly chartUnavailable = signal(false);
  private readonly document = inject(DOCUMENT);
  private readonly service = inject(DashboardService);
  private readonly retries = new Subject<void>();
  private chart: Chart<'doughnut'> | null = null;
  private canvas: HTMLCanvasElement | null = null;

  @ViewChild('statusCanvas')
  set statusCanvas(element: ElementRef<HTMLCanvasElement> | undefined) {
    this.chart?.destroy();
    this.chart = null;
    this.canvas = element?.nativeElement ?? null;
    this.renderChart(this.state());
  }

  constructor() {
    effect(() => this.renderChart(this.state()));
    fromEvent(this.document, 'visibilitychange').pipe(
      startWith(null),
      map(() => this.document.visibilityState === 'visible'),
      distinctUntilChanged(),
      switchMap((visible) => visible ? merge(of(0), interval(30000), this.retries).pipe(
        tap(() => {
          if (this.state().kind === 'error') this.state.set({ kind: 'loading' });
        }),
        switchMap(() => this.service.load().pipe(
          map((data): DashboardState => ({ kind: 'ready', data })),
          catchError((error: HttpErrorResponse) => {
            if (error.status === 401) this.sessionExpired.emit(error);
            return of<DashboardState>({ kind: 'error' });
          }),
        )),
      ) : EMPTY),
      takeUntilDestroyed(),
    ).subscribe((state) => this.state.set(state));
  }

  retry(): void {
    this.retries.next();
  }

  total(data: DashboardData): number {
    return this.statuses.reduce((sum, status) => sum + data.applications_by_status[status], 0);
  }

  ngOnDestroy(): void {
    this.chart?.destroy();
  }

  private renderChart(state: DashboardState): void {
    if (!this.canvas || state.kind !== 'ready') return;
    const values = this.statuses.map((status) => state.data.applications_by_status[status]);
    if (this.chart) {
      this.chart.data.datasets[0].data = values;
      this.chart.update();
      return;
    }
    const context = this.canvas.getContext('2d');
    if (!context) {
      this.chartUnavailable.set(true);
      return;
    }
    try {
      this.chart = new Chart(context, {
        type: 'doughnut',
        data: {
          labels: this.statuses,
          datasets: [{ data: values, backgroundColor: ['#294875', '#c69a1c', '#61799c', '#8e6e1d',
            '#8194a8', '#376b55', '#864a43'], borderWidth: 0 }],
        },
        options: { responsive: true, maintainAspectRatio: false, animation: false, plugins: { legend: { display: false } } },
      });
      this.chartUnavailable.set(false);
    } catch {
      this.chartUnavailable.set(true);
    }
  }
}

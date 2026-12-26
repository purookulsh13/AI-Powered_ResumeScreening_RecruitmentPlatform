import { HttpClient } from '@angular/common/http';
import { Injectable, inject } from '@angular/core';
import { Observable } from 'rxjs';

export interface DashboardData {
  jobs: number;
  applications_by_status: Record<string, number>;
  recent_applications: { id: string; name: string; job_title: string; status: string }[];
}

@Injectable({ providedIn: 'root' })
export class DashboardService {
  private readonly http = inject(HttpClient);

  load(): Observable<DashboardData> {
    return this.http.get<DashboardData>('/api/dashboard');
  }
}

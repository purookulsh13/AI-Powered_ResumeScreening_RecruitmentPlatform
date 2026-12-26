import { provideHttpClient } from '@angular/common/http';
import { HttpTestingController, provideHttpClientTesting } from '@angular/common/http/testing';
import { TestBed } from '@angular/core/testing';
import { vi } from 'vitest';

import { SkillPicker } from './skill-picker';

describe('SkillPicker', () => {
  let http: HttpTestingController;

  beforeEach(async () => {
    vi.useFakeTimers();
    await TestBed.configureTestingModule({
      imports: [SkillPicker],
      providers: [provideHttpClient(), provideHttpClientTesting()],
    }).compileComponents();
    http = TestBed.inject(HttpTestingController);
  });

  afterEach(() => {
    http.verify();
    vi.useRealTimers();
  });

  it('searches by alias, selects one chip with Enter and prevents duplicates', () => {
    const fixture = TestBed.createComponent(SkillPicker);
    const picker = fixture.componentInstance;
    picker.selectedChange.subscribe((selected) => { picker.selected = selected; });
    fixture.detectChanges();
    const element = fixture.nativeElement as HTMLElement;
    const input = element.querySelector<HTMLInputElement>('[role="combobox"]')!;
    const javascript = { id: 'js', display_name: 'JavaScript', aliases: ['JS'] };

    input.value = 'JS';
    input.dispatchEvent(new Event('input'));
    vi.advanceTimersByTime(250);
    const search = http.expectOne((request) => request.url === '/api/skills' && request.params.get('q') === 'JS');
    search.flush([javascript]);
    fixture.detectChanges();
    expect(element.querySelector('[role="option"]')?.textContent).toContain('JavaScript');
    input.dispatchEvent(new KeyboardEvent('keydown', { key: 'Enter', bubbles: true, cancelable: true }));
    fixture.detectChanges();
    expect(picker.selected).toEqual([{
      catalogSkillId: 'js', displayName: 'JavaScript', requirementType: 'must_have', weight: 1,
    }]);
    expect(element.querySelectorAll('.chip')).toHaveLength(1);

    input.value = 'js';
    input.dispatchEvent(new Event('input'));
    vi.advanceTimersByTime(250);
    http.expectOne((request) => request.url === '/api/skills' && request.params.get('q') === 'js').flush([javascript]);
    fixture.detectChanges();
    expect(element.textContent).toContain('This skill is already selected.');
    expect(element.querySelectorAll('[role="option"]')).toHaveLength(0);
    expect(picker.selected).toHaveLength(1);
  });

  it('adds pasted comma text only as one explicitly selected value', () => {
    const fixture = TestBed.createComponent(SkillPicker);
    const picker = fixture.componentInstance;
    picker.selectedChange.subscribe((selected) => { picker.selected = selected; });
    fixture.detectChanges();
    const element = fixture.nativeElement as HTMLElement;
    const input = element.querySelector<HTMLInputElement>('[role="combobox"]')!;
    input.value = 'Python, SQL';
    input.dispatchEvent(new Event('input'));
    vi.advanceTimersByTime(250);
    http.expectOne((request) => request.url === '/api/skills' && request.params.get('q') === 'Python, SQL').flush([]);
    http.expectOne('/api/skills/suggest').flush({}, { status: 503, statusText: 'Unavailable' });
    fixture.detectChanges();
    expect(picker.selected).toHaveLength(0);
    expect(element.textContent).toContain('AI suggestion unavailable');
    expect(element.textContent).toContain('Add "Python, SQL" as new skill');
    element.querySelector<HTMLButtonElement>('[role="option"]')!.click();
    const request = http.expectOne('/api/skills');
    expect(request.request.body).toEqual({ name: 'Python, SQL' });
    request.flush({ id: 'custom', display_name: 'Python, SQL', aliases: [] });
    fixture.detectChanges();
    expect(picker.selected.map((skill) => skill.displayName)).toEqual(['Python, SQL']);
  });

  it('supports arrow selection, escape, and backspace removal', () => {
    const fixture = TestBed.createComponent(SkillPicker);
    const picker = fixture.componentInstance;
    picker.selectedChange.subscribe((selected) => { picker.selected = selected; });
    fixture.detectChanges();
    const input = (fixture.nativeElement as HTMLElement).querySelector<HTMLInputElement>('[role="combobox"]')!;
    input.value = 'P';
    input.dispatchEvent(new Event('input'));
    vi.advanceTimersByTime(250);
    http.expectOne((request) => request.url === '/api/skills').flush([
      { id: 'p1', display_name: 'Perl', aliases: [] },
      { id: 'p2', display_name: 'Python', aliases: [] },
    ]);
    fixture.detectChanges();
    input.dispatchEvent(new KeyboardEvent('keydown', { key: 'ArrowDown', bubbles: true, cancelable: true }));
    input.dispatchEvent(new KeyboardEvent('keydown', { key: 'Enter', bubbles: true, cancelable: true }));
    fixture.detectChanges();
    expect(picker.selected[0].displayName).toBe('Python');
    input.dispatchEvent(new KeyboardEvent('keydown', { key: 'Backspace', bubbles: true, cancelable: true }));
    expect(picker.selected).toHaveLength(0);

    input.value = 'py';
    input.dispatchEvent(new Event('input'));
    input.dispatchEvent(new KeyboardEvent('keydown', { key: 'Escape', bubbles: true }));
    expect(picker.open).toBe(false);
    expect(picker.hasUnconfirmedInput).toBe(true);
  });

  it('retains the selection and reports search failures', () => {
    const fixture = TestBed.createComponent(SkillPicker);
    const picker = fixture.componentInstance;
    picker.selected = [{ catalogSkillId: 'p', displayName: 'Python', requirementType: 'must_have', weight: 1 }];
    fixture.detectChanges();
    const input = (fixture.nativeElement as HTMLElement).querySelector<HTMLInputElement>('[role="combobox"]')!;
    input.value = 'Java';
    input.dispatchEvent(new Event('input'));
    vi.advanceTimersByTime(250);
    http.expectOne((request) => request.url === '/api/skills').flush({}, { status: 500, statusText: 'Error' });
    fixture.detectChanges();
    expect((fixture.nativeElement as HTMLElement).textContent).toContain('Could not load skills');
    expect(picker.selected).toHaveLength(1);
  });

  it('retains original profile skills without catalog creation or alias duplicates', () => {
    const fixture = TestBed.createComponent(SkillPicker);
    const picker = fixture.componentInstance;
    picker.showRequirementControls = false;
    picker.selected = [{ catalogSkillId: null, displayName: 'JS', requirementType: 'must_have', weight: 1 }];
    fixture.detectChanges();
    const element = fixture.nativeElement as HTMLElement;
    expect(element.querySelector('select')).toBeNull();
    const input = element.querySelector<HTMLInputElement>('[role="combobox"]')!;
    input.value = 'JavaScript';
    input.dispatchEvent(new Event('input'));
    vi.advanceTimersByTime(250);
    http.expectOne((request) => request.url === '/api/skills').flush([
      { id: 'js', display_name: 'JavaScript', aliases: ['JS'] },
    ]);
    fixture.detectChanges();
    expect(element.textContent).toContain('This skill is already selected.');
    expect(picker.selected.map((skill) => skill.displayName)).toEqual(['JS']);
  });

  it('does not add a late response to a different draft', () => {
    const fixture = TestBed.createComponent(SkillPicker);
    const picker = fixture.componentInstance;
    picker.selectedChange.subscribe((selected) => { picker.selected = selected; });
    fixture.detectChanges();
    const input = (fixture.nativeElement as HTMLElement).querySelector<HTMLInputElement>('[role="combobox"]')!;
    input.value = 'NewSkill';
    input.dispatchEvent(new Event('input'));
    vi.advanceTimersByTime(250);
    http.expectOne((request) => request.url === '/api/skills').flush([]);
    http.expectOne('/api/skills/suggest').flush({}, { status: 503, statusText: 'Unavailable' });
    fixture.detectChanges();
    (fixture.nativeElement as HTMLElement).querySelector<HTMLButtonElement>('[role="option"]')!.click();
    const create = http.expectOne('/api/skills');
    picker.resetSearch();
    create.flush({ id: 'new', display_name: 'NewSkill', aliases: [] });
    expect(picker.selected).toHaveLength(0);
    expect(picker.hasUnconfirmedInput).toBe(false);
  });

  it('does not create catalog entries when used as a filter', () => {
    const fixture = TestBed.createComponent(SkillPicker);
    const picker = fixture.componentInstance;
    picker.allowNew = false;
    fixture.detectChanges();
    const element = fixture.nativeElement as HTMLElement;
    const input = element.querySelector<HTMLInputElement>('[role="combobox"]')!;
    input.value = 'UnknownSkill';
    input.dispatchEvent(new Event('input'));
    vi.advanceTimersByTime(250);
    http.expectOne((request) => request.url === '/api/skills').flush([]);
    fixture.detectChanges();
    expect(element.querySelector('[role="option"]')).toBeNull();
    expect(element.textContent).toContain('No matching skills found.');
    input.dispatchEvent(new KeyboardEvent('keydown', { key: 'Enter', bubbles: true, cancelable: true }));
    http.expectNone((request) => request.method === 'POST');
  });

  it('displays a catalog abbreviation and confirms an unsaved AI suggestion', () => {
    const fixture = TestBed.createComponent(SkillPicker);
    const picker = fixture.componentInstance;
    picker.selectedChange.subscribe((selected) => { picker.selected = selected; });
    fixture.detectChanges();
    const element = fixture.nativeElement as HTMLElement;
    const input = element.querySelector<HTMLInputElement>('[role="combobox"]')!;
    input.value = 'RAG';
    input.dispatchEvent(new Event('input'));
    vi.advanceTimersByTime(250);
    http.expectOne((request) => request.url === '/api/skills').flush([
      { id: 'rag', display_name: 'Retrieval-Augmented Generation', aliases: ['RAG'] },
    ]);
    fixture.detectChanges();
    expect(element.textContent).toContain('Retrieval-Augmented Generation (RAG)');
    http.expectNone('/api/skills/suggest');
    input.value = 'unusual';
    input.dispatchEvent(new Event('input'));
    vi.advanceTimersByTime(250);
    http.expectOne((request) => request.url === '/api/skills').flush([]);
    const suggestion = http.expectOne('/api/skills/suggest');
    expect(suggestion.request.body).toEqual({ term: 'unusual' });
    suggestion.flush({ name: 'Unusual Skill', aliases: ['USK'], category: 'Business' });
    fixture.detectChanges();
    expect(element.textContent).toContain('AI suggestion');
    expect(picker.selected).toHaveLength(0);
    element.querySelector<HTMLButtonElement>('[role="option"]')!.click();
    const create = http.expectOne('/api/skills');
    expect(create.request.body).toEqual({ name: 'Unusual Skill', aliases: ['USK', 'unusual'], category: 'Business' });
    create.flush({ id: 'u', display_name: 'Unusual Skill', aliases: ['USK', 'unusual'] });
    expect(picker.selected[0].displayName).toBe('Unusual Skill');
  });

  it('prevents normalized duplicates and lets HR resolve an ambiguous original abbreviation', () => {
    const fixture = TestBed.createComponent(SkillPicker);
    const picker = fixture.componentInstance;
    picker.selectedChange.subscribe((selected) => { picker.selected = selected; });
    picker.selected = [{ catalogSkillId: null, displayName: 'Retrieval Augmented Generation',
      requirementType: 'must_have', weight: 1 }];
    fixture.detectChanges();
    const input = (fixture.nativeElement as HTMLElement).querySelector<HTMLInputElement>('[role="combobox"]')!;
    input.value = 'RAG';
    input.dispatchEvent(new Event('input'));
    vi.advanceTimersByTime(250);
    http.expectOne((request) => request.url === '/api/skills').flush([
      { id: 'rag', display_name: 'Retrieval-Augmented Generation', aliases: ['RAG'], ambiguous_aliases: [] },
    ]);
    expect(picker.available).toHaveLength(0);
    picker.selected = [{ catalogSkillId: null, displayName: 'BA', requirementType: 'must_have', weight: 1 }];
    input.value = 'BA';
    input.dispatchEvent(new Event('input'));
    vi.advanceTimersByTime(250);
    http.expectOne((request) => request.url === '/api/skills').flush([
      { id: 'analysis', display_name: 'Business Analysis', aliases: ['BA'], ambiguous_aliases: ['BA'] },
      { id: 'analyst', display_name: 'Business Analyst', aliases: ['BA'], ambiguous_aliases: ['BA'] },
    ]);
    expect(picker.available).toHaveLength(2);
    picker.select(picker.available[1]);
    expect(picker.selected).toHaveLength(1);
    expect(picker.selected[0].displayName).toBe('Business Analyst');
    expect(picker.selected[0].catalogSkillId).toBe('analyst');
  });
});

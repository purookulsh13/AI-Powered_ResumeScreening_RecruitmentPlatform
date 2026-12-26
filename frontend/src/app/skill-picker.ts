import { HttpClient, HttpErrorResponse } from '@angular/common/http';
import { ChangeDetectorRef, Component, EventEmitter, Input, Output, inject } from '@angular/core';
import { takeUntilDestroyed } from '@angular/core/rxjs-interop';
import { FormsModule } from '@angular/forms';
import { Subject, catchError, debounceTime, map, of, switchMap } from 'rxjs';

export interface SelectedSkill {
  catalogSkillId: string | null;
  displayName: string;
  requirementType: 'must_have' | 'nice_to_have';
  weight: number | null;
}

interface CatalogSkill {
  id: string;
  display_name: string;
  aliases: string[];
  ambiguous_aliases?: string[];
}

interface SkillSuggestion {
  name: string;
  aliases: string[];
  category: string;
}

let nextPickerId = 0;

@Component({
  selector: 'app-skill-picker',
  imports: [FormsModule],
  template: `
    <div class="picker">
      <span class="label" [id]="labelId">{{ label }}</span>
      @if (selected.length) {
        <ul class="chips" aria-label="Selected skills">
          @for (skill of selected; track $index; let index = $index) {
            <li class="chip">
              <div class="chip-heading">
                <strong>{{ skill.displayName }}</strong>
                <button type="button" class="remove" [attr.aria-label]="'Remove ' + skill.displayName"
                  (click)="remove(index)">×</button>
              </div>
              @if (showRequirementControls) {
              <div class="chip-controls">
                <label>Requirement
                  <select [ngModel]="skill.requirementType" [ngModelOptions]="{standalone: true}"
                    [attr.aria-label]="skill.displayName + ' requirement'"
                    (ngModelChange)="setType(index, $event)">
                    <option value="must_have">Must-have</option>
                    <option value="nice_to_have">Nice-to-have</option>
                  </select>
                </label>
                <label>Weight
                  <input type="number" min="0" step="any"
                    [attr.aria-label]="skill.displayName + ' weight'"
                    [ngModel]="skill.weight" [ngModelOptions]="{standalone: true}"
                    (ngModelChange)="setWeight(index, $event)">
                </label>
              </div>
              }
            </li>
          }
        </ul>
      }
      <input type="text" role="combobox" autocomplete="off" aria-autocomplete="list"
        [attr.aria-labelledby]="labelId" [attr.aria-expanded]="open && query.trim().length > 0"
        [attr.aria-controls]="listId" [attr.aria-activedescendant]="activeOptionId"
        [disabled]="adding"
        [ngModel]="query" [ngModelOptions]="{standalone: true}"
        (ngModelChange)="queryChanged($event)" (keydown)="onKeydown($event)"
        (focus)="onFocus()" placeholder="Search or add a skill">
      @if (loading) { <p class="feedback" role="status">Searching skills...</p> }
      @if (error) { <p class="error" role="alert">{{ error }}</p> }
      <div class="options" [id]="listId" role="listbox" aria-label="Skill suggestions"
        [hidden]="!open || !query.trim() || loading || !!error">
          @for (skill of available; track skill.id; let index = $index) {
            <button type="button" role="option" tabindex="-1" [id]="optionId(index)"
              [attr.aria-selected]="activeIndex === index"
              [class.active]="activeIndex === index"
              (mousedown)="$event.preventDefault()" (click)="select(skill)">
              {{ skillLabel(skill.display_name, skill.aliases) }}
            </button>
          }
          @if (suggestion) {
            <button type="button" role="option" tabindex="-1" [id]="optionId(available.length)"
              [attr.aria-selected]="activeIndex === available.length"
              [class.active]="activeIndex === available.length"
              (mousedown)="$event.preventDefault()" (click)="addSuggestion()">
              {{ skillLabel(suggestion.name, suggestion.aliases) }} — AI suggestion ({{ suggestion.category }})
            </button>
          }
          @if (canAdd) {
            <button type="button" role="option" tabindex="-1" [id]="optionId(available.length + Number(!!suggestion))"
              [attr.aria-selected]="activeIndex === available.length + Number(!!suggestion)"
              [class.active]="activeIndex === available.length + Number(!!suggestion)"
              (mousedown)="$event.preventDefault()" (click)="addNew()">
              Add "{{ query.trim() }}" as new skill
            </button>
          }
      </div>
      @if (suggestionFailed) { <p class="feedback" role="status">AI suggestion unavailable. You can add the skill manually.</p> }
      @if (open && query.trim() && !loading && !error) {
        @if (!available.length && !canAdd) {
          <p class="feedback" role="status">{{ emptyMessage }}</p>
        }
      }
      <p class="feedback">Select each skill explicitly.@if (showRequirementControls) { Must-have and nice-to-have labels do not make decisions. }</p>
    </div>
  `,
  styles: [`
    :host { display: block; min-width: 0; }
    .picker { display: grid; gap: .45rem; position: relative; }
    .label { color: var(--label); font-size: .88rem; font-weight: 650; }
    .chips { display: flex; flex-wrap: wrap; gap: .5rem; margin: 0; padding: 0; list-style: none; }
    .chip { width: min(100%, 240px); box-sizing: border-box; padding: .6rem; border: 1px solid var(--border); border-radius: 8px; background: var(--subtle); }
    .chip-heading { display: flex; align-items: center; justify-content: space-between; gap: .5rem; overflow-wrap: anywhere; }
    .remove { padding: .15rem .5rem; border-color: var(--border); color: var(--accent-text); background: var(--surface); font-size: 1.1rem; }
    .chip-controls { display: grid; grid-template-columns: minmax(0, 1fr) 75px; gap: .5rem; margin-top: .5rem; }
    .chip-controls label { font-size: .75rem; }
    .chip-controls input, .chip-controls select { padding: .4rem; }
    .options { display: grid; max-height: 200px; overflow-y: auto; border: 1px solid var(--border); border-radius: 7px; background: var(--surface); }
    .options[hidden] { display: none; }
    .options button { width: 100%; max-width: none; padding: .65rem .8rem; border: 0; border-radius: 0; color: var(--text); background: var(--surface); text-align: left; }
    .options button:hover, .options button.active { background: var(--hover); }
    .feedback { margin: 0; color: var(--muted); font-size: .8rem; line-height: 1.4; }
    .error { margin: 0; color: var(--error-text); font-size: .85rem; }
  `],
})
export class SkillPicker {
  readonly Number = Number;
  @Input() label = 'Required skills';
  @Input() showRequirementControls = true;
  @Input() allowNew = true;
  @Input() selected: SelectedSkill[] = [];
  @Output() readonly selectedChange = new EventEmitter<SelectedSkill[]>();

  private readonly http = inject(HttpClient);
  private readonly changeDetector = inject(ChangeDetectorRef);
  private readonly searches = new Subject<string>();
  private readonly id = ++nextPickerId;
  readonly labelId = `skill-label-${this.id}`;
  readonly listId = `skill-options-${this.id}`;
  query = '';
  open = false;
  loading = false;
  adding = false;
  error = '';
  activeIndex = 0;
  private results: CatalogSkill[] = [];
  suggestion: SkillSuggestion | null = null;
  suggestionFailed = false;
  private searchedQuery = '';
  private requestGeneration = 0;

  constructor() {
    this.searches.pipe(
      debounceTime(250),
      switchMap((query) => query
        ? this.http.get<CatalogSkill[]>('/api/skills', { params: { q: query } }).pipe(
            switchMap((results) => results.length || !this.allowNew
              ? of({ query, results, suggestion: null, suggestionFailed: false, error: false })
              : this.http.post<SkillSuggestion>('/api/skills/suggest', { term: query }).pipe(
                  map((suggestion) => ({ query, results, suggestion, suggestionFailed: false, error: false })),
                  catchError((_error: HttpErrorResponse) =>
                    of({ query, results, suggestion: null, suggestionFailed: true, error: false })),
                )),
            catchError((_error: HttpErrorResponse) =>
              of({ query, results: [], suggestion: null, suggestionFailed: false, error: true })),
          )
        : of({ query, results: [], suggestion: null, suggestionFailed: false, error: false })),
      takeUntilDestroyed(),
    ).subscribe(({ query, results, suggestion, suggestionFailed, error }) => {
      if (query !== this.query.trim()) return;
      this.results = results;
      this.suggestion = suggestion;
      this.suggestionFailed = suggestionFailed;
      this.searchedQuery = query;
      this.loading = false;
      this.error = error ? 'Could not load skills. Check the connection and try again.' : '';
      this.activeIndex = 0;
      this.changeDetector.markForCheck();
    });
  }

  get available(): CatalogSkill[] {
    return this.results.filter((skill) => !this.isSelected(skill));
  }

  get canAdd(): boolean {
    const query = this.skillKey(this.query.trim());
    return this.allowNew && !!query && this.searchedQuery === this.query.trim() && !this.loading && !this.error
      && !this.selected.some((skill) => this.skillKey(skill.displayName) === query)
      && !this.results.some((skill) =>
        [skill.display_name, ...skill.aliases].some((name) => this.skillKey(name) === query));
  }

  get emptyMessage(): string {
    return !this.allowNew && !this.results.length
      ? 'No matching skills found.' : 'This skill is already selected.';
  }

  get hasUnconfirmedInput(): boolean {
    return this.query.trim().length > 0;
  }

  get activeOptionId(): string | null {
    const count = this.available.length + Number(!!this.suggestion) + Number(this.canAdd);
    return this.open && count && this.activeIndex < count ? this.optionId(this.activeIndex) : null;
  }

  optionId(index: number): string {
    return `${this.listId}-${index}`;
  }

  queryChanged(value: string): void {
    this.query = value;
    this.open = !!value.trim();
    this.loading = !!value.trim();
    this.error = '';
    this.results = [];
    this.suggestion = null;
    this.suggestionFailed = false;
    this.searchedQuery = '';
    this.searches.next(value.trim());
  }

  onFocus(): void {
    if (this.query.trim()) this.open = true;
  }

  onKeydown(event: KeyboardEvent): void {
    const count = this.available.length + Number(!!this.suggestion) + Number(this.canAdd);
    if (event.key === 'Escape') {
      this.open = false;
    } else if (event.key === 'Backspace' && !this.query && this.selected.length) {
      event.preventDefault();
      this.remove(this.selected.length - 1);
    } else if ((event.key === 'ArrowDown' || event.key === 'ArrowUp') && count) {
      event.preventDefault();
      if (!this.open) {
        this.open = true;
        this.activeIndex = 0;
      } else {
        this.activeIndex = (this.activeIndex + (event.key === 'ArrowDown' ? 1 : -1) + count) % count;
      }
    } else if (event.key === 'Enter' && this.query.trim()) {
      event.preventDefault();
      if (!this.open || this.loading || this.error) return;
      const item = this.available[this.activeIndex];
      if (item) this.select(item);
      else if (this.suggestion && this.activeIndex === this.available.length) this.addSuggestion();
      else if (this.canAdd && this.activeIndex === this.available.length + Number(!!this.suggestion)) this.addNew();
    }
  }

  select(skill: CatalogSkill): void {
    if (!this.isSelected(skill)) {
      const ambiguous = (skill.ambiguous_aliases ?? []).map((name) => this.skillKey(name));
      const unresolved = this.selected.findIndex((item) =>
        !item.catalogSkillId && ambiguous.includes(this.skillKey(item.displayName)));
      const selection: SelectedSkill = {
        catalogSkillId: skill.id, displayName: skill.display_name, requirementType: 'must_have', weight: 1,
      };
      this.selectedChange.emit(unresolved < 0 ? [...this.selected, selection]
        : this.selected.map((item, index) => index === unresolved
          ? { ...item, catalogSkillId: skill.id, displayName: skill.display_name } : item));
    }
    this.query = '';
    this.open = false;
    this.results = [];
    this.suggestion = null;
    this.suggestionFailed = false;
    this.searches.next('');
  }

  skillLabel(name: string, aliases: string[]): string {
    const abbreviation = aliases.find((alias) => /^[A-Z][A-Z0-9+#.]{1,9}$/.test(alias));
    return abbreviation && abbreviation.toLowerCase() !== name.toLowerCase()
      ? `${name} (${abbreviation})` : name;
  }

  addNew(): void {
    if (!this.canAdd) return;
    this.createSkill({ name: this.query.trim() });
  }

  addSuggestion(): void {
    if (!this.suggestion || this.loading) return;
    this.createSkill({ ...this.suggestion, aliases: [...this.suggestion.aliases, this.query.trim()] });
  }

  private createSkill(payload: { name: string; aliases?: string[]; category?: string }): void {
    const generation = this.requestGeneration;
    this.loading = true;
    this.adding = true;
    this.http.post<CatalogSkill>('/api/skills', payload).subscribe({
      next: (skill) => {
        if (generation !== this.requestGeneration) return;
        this.loading = false;
        this.adding = false;
        this.select(skill);
        this.changeDetector.markForCheck();
      },
      error: () => {
        if (generation !== this.requestGeneration) return;
        this.loading = false;
        this.adding = false;
        this.error = 'Could not add this skill. Check the connection and try again.';
        this.changeDetector.markForCheck();
      },
    });
  }

  remove(index: number): void {
    this.selectedChange.emit(this.selected.filter((_, position) => position !== index));
  }

  setType(index: number, requirementType: SelectedSkill['requirementType']): void {
    this.selectedChange.emit(this.selected.map((skill, position) =>
      position === index ? { ...skill, requirementType } : skill));
  }

  setWeight(index: number, weight: number | null): void {
    this.selectedChange.emit(this.selected.map((skill, position) =>
      position === index ? { ...skill, weight } : skill));
  }

  resetSearch(): void {
    this.requestGeneration++;
    this.query = '';
    this.open = false;
    this.loading = false;
    this.adding = false;
    this.error = '';
    this.results = [];
    this.suggestion = null;
    this.suggestionFailed = false;
    this.searchedQuery = '';
    this.searches.next('');
  }

  private isSelected(skill: CatalogSkill): boolean {
    const canonical = this.skillKey(skill.display_name);
    const aliases = skill.aliases.map((name) => this.skillKey(name));
    const ambiguous = (skill.ambiguous_aliases ?? []).map((name) => this.skillKey(name));
    return this.selected.some((item) => {
      if (item.catalogSkillId) return item.catalogSkillId === skill.id;
      const name = this.skillKey(item.displayName);
      return name === canonical || (aliases.includes(name) && !ambiguous.includes(name));
    });
  }

  private skillKey(name: string): string {
    return (name.toLowerCase().match(/[\p{L}\p{N}_.+#]+/gu) ?? []).map((word) => {
      if (word.length > 4 && word.endsWith('ies')) return word.slice(0, -3) + 'y';
      if (word.length > 3 && word.endsWith('s') && !/(ss|is|us)$/.test(word)) return word.slice(0, -1);
      return word;
    }).join('');
  }
}

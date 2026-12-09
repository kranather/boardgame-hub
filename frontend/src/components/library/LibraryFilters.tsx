// Search box, players filter and "Best only" switch (F5-05, GH-13).
import { t } from 'i18next';
import { Input } from '../ui/input';
import { Label } from '../ui/label';
import { Switch } from '../ui/switch';
import { Select, SelectContent, SelectItem, SelectTrigger, SelectValue } from '../ui/select';
import { Search } from 'lucide-react';
import type { Library } from './useLibrary';

const PLAYER_COUNTS = [1, 2, 3, 4, 5, 6, 7, 8];

export const LibraryFilters = ({ searchQuery, setSearchQuery, filters, setFilters }: Pick<Library, 'searchQuery' | 'setSearchQuery' | 'filters' | 'setFilters'>) => (
  <div className="flex flex-col sm:flex-row gap-4">
    <div className="relative flex-1">
      <Search className="absolute left-3 top-1/2 -translate-y-1/2 h-4 w-4 text-muted-foreground" />
      <Input
        placeholder={t('library.filters.search')}
        value={searchQuery}
        onChange={(e) => setSearchQuery(e.target.value)}
        className="pl-10"
        data-testid="library-search-input"
      />
    </div>
    <div className="flex items-center gap-4">
      <Select
        value={filters.players?.toString() || 'any'}
        onValueChange={(v) => setFilters(v === 'any'
          ? { ...filters, players: null, bestOnly: false }
          : { ...filters, players: parseInt(v) })}
      >
        <SelectTrigger className="w-48" aria-label={t('library.detail.players')}>
          <SelectValue placeholder={t('library.detail.players')} />
        </SelectTrigger>
        <SelectContent>
          <SelectItem value="any">{t('library.filters.any')}</SelectItem>
          {PLAYER_COUNTS.map((n) => (
            <SelectItem key={n} value={String(n)}>{t('library.filters.players', { count: n })}</SelectItem>
          ))}
        </SelectContent>
      </Select>
      <div className="flex items-center gap-2" title={t('library.filters.bestOnlyHint')}>
        <Switch
          id="library-best-only"
          checked={filters.bestOnly}
          disabled={filters.players === null}
          onCheckedChange={(checked) => setFilters({ ...filters, bestOnly: checked })}
          data-testid="library-best-only"
        />
        <Label htmlFor="library-best-only" className="whitespace-nowrap">{t('library.filters.bestOnly')}</Label>
      </div>
    </div>
  </div>
);

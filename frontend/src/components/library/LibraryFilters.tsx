// Search box and players filter (F5-05).
import { t } from 'i18next';
import { Input } from '../ui/input';
import { Select, SelectContent, SelectItem, SelectTrigger, SelectValue } from '../ui/select';
import { Search } from 'lucide-react';
import type { Library } from './useLibrary';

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
    <Select 
      value={filters.minPlayers?.toString() || 'any'}
      onValueChange={(v) => setFilters({ ...filters, minPlayers: v === 'any' ? null : parseInt(v) })}
    >
      <SelectTrigger className="w-40">
        <SelectValue placeholder={t('library.detail.players')} />
      </SelectTrigger>
      <SelectContent>
        <SelectItem value="any">{t('library.filters.any')}</SelectItem>
        <SelectItem value="2">{t('library.filters.plus2')}</SelectItem>
        <SelectItem value="3">{t('library.filters.plus3')}</SelectItem>
        <SelectItem value="4">{t('library.filters.plus4')}</SelectItem>
        <SelectItem value="5">{t('library.filters.plus5')}</SelectItem>
        <SelectItem value="6">{t('library.filters.plus6')}</SelectItem>
      </SelectContent>
    </Select>
  </div>
);

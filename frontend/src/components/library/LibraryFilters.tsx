// Search box and players filter (F5-05).
import { Input } from '../ui/input';
import { Select, SelectContent, SelectItem, SelectTrigger, SelectValue } from '../ui/select';
import { Search } from 'lucide-react';
import type { Library } from './useLibrary';

export const LibraryFilters = ({ searchQuery, setSearchQuery, filters, setFilters }: Pick<Library, 'searchQuery' | 'setSearchQuery' | 'filters' | 'setFilters'>) => (
  <div className="flex flex-col sm:flex-row gap-4">
    <div className="relative flex-1">
      <Search className="absolute left-3 top-1/2 -translate-y-1/2 h-4 w-4 text-muted-foreground" />
      <Input
        placeholder="Search your library..."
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
        <SelectValue placeholder="Players" />
      </SelectTrigger>
      <SelectContent>
        <SelectItem value="any">Any players</SelectItem>
        <SelectItem value="2">2+ players</SelectItem>
        <SelectItem value="3">3+ players</SelectItem>
        <SelectItem value="4">4+ players</SelectItem>
        <SelectItem value="5">5+ players</SelectItem>
        <SelectItem value="6">6+ players</SelectItem>
      </SelectContent>
    </Select>
  </div>
);

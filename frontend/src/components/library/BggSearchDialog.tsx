// Search a single game on BoardGameGeek and import it (F5-05).
import { Button } from '../ui/button';
import { Input } from '../ui/input';
import { Dialog, DialogContent, DialogDescription, DialogHeader, DialogTitle, DialogTrigger } from '../ui/dialog';
import { Import } from 'lucide-react';
import type { Library } from './useLibrary';

export const BggSearchDialog = ({ importDialogOpen, setImportDialogOpen, bggSearchQuery, setBggSearchQuery, bggSearching, bggResults, importing, handleBggSearch, handleBggImport }: Pick<Library, 'importDialogOpen' | 'setImportDialogOpen' | 'bggSearchQuery' | 'setBggSearchQuery' | 'bggSearching' | 'bggResults' | 'importing' | 'handleBggSearch' | 'handleBggImport'>) => (
  <Dialog open={importDialogOpen} onOpenChange={setImportDialogOpen}>
    <DialogTrigger asChild>
      <Button variant="outline" className="rounded-full gap-2" data-testid="import-bgg-btn">
        <Import className="h-4 w-4" /> Search BGG
      </Button>
    </DialogTrigger>
    <DialogContent className="max-w-lg">
      <DialogHeader>
        <DialogTitle>Search BoardGameGeek</DialogTitle>
        <DialogDescription>
          Search for a specific game on BoardGameGeek to import
        </DialogDescription>
      </DialogHeader>
      <div className="space-y-4 mt-4">
        <div className="flex gap-2">
          <Input
            placeholder="Search BoardGameGeek..."
            value={bggSearchQuery}
            onChange={(e) => setBggSearchQuery(e.target.value)}
            onKeyDown={(e) => e.key === 'Enter' && handleBggSearch()}
            data-testid="bgg-search-input"
          />
          <Button onClick={handleBggSearch} disabled={bggSearching} data-testid="bgg-search-btn">
            {bggSearching ? '...' : 'Search'}
          </Button>
        </div>
        <div className="max-h-64 overflow-y-auto space-y-2 scrollbar-thin">
          {bggResults.map((result) => (
            <div 
              key={result.bgg_id}
              className="flex items-center justify-between p-3 rounded-lg bg-secondary/50"
            >
              <div>
                <p className="font-medium text-foreground">{result.name}</p>
                {result.year && (
                  <p className="text-sm text-muted-foreground">({result.year})</p>
                )}
              </div>
              <Button 
                size="sm" 
                onClick={() => handleBggImport(result.bgg_id)}
                disabled={importing[result.bgg_id]}
                className="rounded-full"
                data-testid={`import-btn-${result.bgg_id}`}
              >
                {importing[result.bgg_id] ? '...' : 'Import'}
              </Button>
            </div>
          ))}
          {bggResults.length === 0 && bggSearchQuery && !bggSearching && (
            <p className="text-center text-muted-foreground py-4">No results found</p>
          )}
        </div>
      </div>
    </DialogContent>
  </Dialog>
);

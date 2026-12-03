import { useNavigate } from 'react-router-dom';
import { useTranslation } from 'react-i18next';
import { useLibrary } from '../components/library/useLibrary';
import { LibraryHeader } from '../components/library/LibraryHeader';
import { ImportProgress } from '../components/library/ImportProgress';
import { LibraryFilters } from '../components/library/LibraryFilters';
import { GamesGrid } from '../components/library/GamesGrid';
import { GameDetailDialog } from '../components/library/GameDetailDialog';

// The library page: header with the imports, filters, the grid of games and the
// details of the selected one. State and actions are in useLibrary (F5-05).
export const LibraryPage = () => {
  useTranslation(); // draws again when the language changes
  const navigate = useNavigate();
  const library = useLibrary({ navigate });
  const { api, loading, importJob, selectedGameId, setSelectedGameId } = library;

  if (loading) {
    return (
      <div className="flex items-center justify-center min-h-[50vh]">
        <div className="animate-spin rounded-full h-8 w-8 border-2 border-primary border-t-transparent"></div>
      </div>
    );
  }

  return (
    <div className="space-y-8 animate-fade-in" data-testid="library-page">
      <LibraryHeader {...library} />

      {importJob && (importJob.status === 'running' || importJob.status === 'done') && (
        <ImportProgress importJob={importJob} />
      )}

      <LibraryFilters {...library} />
      <GamesGrid {...library} />

      {selectedGameId && (
        <GameDetailDialog
          gameId={selectedGameId}
          open={!!selectedGameId}
          onClose={() => setSelectedGameId(null)}
          api={api}
        />
      )}
    </div>
  );
};

export default LibraryPage;

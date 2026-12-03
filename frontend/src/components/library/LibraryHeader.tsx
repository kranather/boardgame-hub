// Title, count and the import buttons of the library (F5-05).
import { t } from 'i18next';
import { hiddenCount } from '../../lib/library';
import { ImportCollectionButton } from './ImportCollectionButton';
import { ImportResultDialog } from './ImportResultDialog';
import { BggSearchDialog } from './BggSearchDialog';
import type { Library } from './useLibrary';

export const LibraryHeader = ({ games, importJob, setImportJob, importResultOpen, setImportResultOpen, importDialogOpen, setImportDialogOpen, bggSearchQuery, setBggSearchQuery, bggSearching, bggResults, importing, handleStartImport, handleAcknowledgeImport, handleBggSearch, handleBggImport }: Pick<Library, 'games' | 'importJob' | 'setImportJob' | 'importResultOpen' | 'setImportResultOpen' | 'importDialogOpen' | 'setImportDialogOpen' | 'bggSearchQuery' | 'setBggSearchQuery' | 'bggSearching' | 'bggResults' | 'importing' | 'handleStartImport' | 'handleAcknowledgeImport' | 'handleBggSearch' | 'handleBggImport'>) => (
  <div className="flex flex-col sm:flex-row sm:items-center sm:justify-between gap-4">
    <div>
      <h1 className="text-3xl font-bold text-foreground">{t('library.title')}</h1>
      <p className="text-muted-foreground mt-1">
        {t('library.count', { count: games.filter(g => !g.subtype || g.subtype === 'boardgame').length })}
      </p>
      <p className="text-xs text-muted-foreground mt-1" data-testid="library-visibility-hint">
        {t('library.hint')}
        {hiddenCount(games) > 0 && ` ${hiddenCount(games)} hidden.`}
      </p>
    </div>
    <div className="flex flex-wrap gap-3">
      <ImportCollectionButton importJob={importJob} handleStartImport={handleStartImport} handleAcknowledgeImport={handleAcknowledgeImport} />
      <ImportResultDialog importResultOpen={importResultOpen} setImportResultOpen={setImportResultOpen} importJob={importJob} setImportJob={setImportJob} />
      <BggSearchDialog
        importDialogOpen={importDialogOpen} setImportDialogOpen={setImportDialogOpen}
        bggSearchQuery={bggSearchQuery} setBggSearchQuery={setBggSearchQuery}
        bggSearching={bggSearching} bggResults={bggResults} importing={importing}
        handleBggSearch={handleBggSearch} handleBggImport={handleBggImport}
      />
    </div>
  </div>
);

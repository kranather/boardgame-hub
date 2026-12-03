// The import button of the library, by state of the import job (F5-05).
import { t } from 'i18next';
import { Button } from '../ui/button';
import { Download, Loader2, CheckCircle2 } from 'lucide-react';
import type { Library } from './useLibrary';

export const ImportCollectionButton = ({ importJob, handleStartImport, handleAcknowledgeImport }: Pick<Library, 'importJob' | 'handleStartImport' | 'handleAcknowledgeImport'>) => (
  importJob?.status === 'running' ? (
    <Button variant="outline" className="rounded-full gap-2" disabled data-testid="import-collection-btn">
      <Loader2 className="h-4 w-4 animate-spin" /> {t('library.import.inProgress')}
    </Button>
  ) : importJob?.status === 'done' ? (
    <Button
      variant="outline"
      className="rounded-full gap-2 border-green-500/50 text-green-400 hover:bg-green-500/10"
      onClick={handleAcknowledgeImport}
      data-testid="import-done-btn"
    >
      <CheckCircle2 className="h-4 w-4" /> {t('library.import.done')}
    </Button>
  ) : (
    <Button
      variant="outline"
      className="rounded-full gap-2"
      onClick={handleStartImport}
      data-testid="import-collection-btn"
    >
      <Download className="h-4 w-4" /> {t('library.import.start')}
    </Button>
  )
);

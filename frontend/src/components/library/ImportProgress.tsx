// Progress bar of a running or finished collection import (F5-05).
import { t } from 'i18next';
import { Progress } from '../ui/progress';
import type { Library } from './useLibrary';

export const ImportProgress = ({ importJob }: Pick<Library, 'importJob'>) => (
  importJob && (importJob.status === 'running' || importJob.status === 'done') && (
    <div className="space-y-1.5">
      <Progress
        value={importJob.total > 0 ? Math.round((importJob.processed / importJob.total) * 100) : (importJob.status === 'running' ? 2 : 100)}
        className="h-2"
      />
      <p className="text-xs text-muted-foreground">
        {importJob.status === 'running'
          ? t('library.import.processing', { processed: importJob.processed, total: importJob.total || '?' })
          : t('library.import.summary', { imported: importJob.imported, skipped: importJob.skipped }) + (importJob.errors > 0 ? t('library.import.summaryErrors', { count: importJob.errors }) : '')
        }
      </p>
    </div>
  )
);

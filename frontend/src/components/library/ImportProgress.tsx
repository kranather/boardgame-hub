// Progress bar of a running or finished collection import (F5-05).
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
          ? `Processing ${importJob.processed} / ${importJob.total || '?'} games…`
          : `Done — ${importJob.imported} new, ${importJob.skipped} already in library${importJob.errors > 0 ? `, ${importJob.errors} errors` : ''}`
        }
      </p>
    </div>
  )
);

// Summary of a finished collection import (F5-05).
import { t } from 'i18next';
import { Button } from '../ui/button';
import { Dialog, DialogContent, DialogDescription, DialogHeader, DialogTitle } from '../ui/dialog';
import type { Library } from './useLibrary';

export const ImportResultDialog = ({ importResultOpen, setImportResultOpen, importJob, setImportJob }: Pick<Library, 'importResultOpen' | 'setImportResultOpen' | 'importJob' | 'setImportJob'>) => (
  <Dialog open={importResultOpen} onOpenChange={setImportResultOpen}>
    <DialogContent className="max-w-md">
      <DialogHeader>
        <DialogTitle>{t('library.result.title')}</DialogTitle>
        <DialogDescription>
          {t('library.result.description')}
        </DialogDescription>
      </DialogHeader>
      {importJob && (
        <div className="space-y-4 mt-4">
          <div className="grid grid-cols-3 gap-4 text-center">
            <div className="p-3 rounded-lg bg-green-500/10">
              <p className="text-2xl font-bold text-green-400">{importJob.imported}</p>
              <p className="text-xs text-muted-foreground">{t('library.result.imported')}</p>
            </div>
            <div className="p-3 rounded-lg bg-yellow-500/10">
              <p className="text-2xl font-bold text-yellow-400">{importJob.skipped}</p>
              <p className="text-xs text-muted-foreground">{t('library.result.skipped')}</p>
            </div>
            <div className="p-3 rounded-lg bg-muted">
              <p className="text-2xl font-bold text-muted-foreground">{importJob.total}</p>
              <p className="text-xs text-muted-foreground">{t('library.result.total')}</p>
            </div>
          </div>
          {importJob.errors > 0 && (
            <p className="text-sm text-destructive text-center">{t('library.result.errors', { count: importJob.errors })}</p>
          )}
          {(importJob.games?.length ?? 0) > 0 && (
            <div>
              <p className="text-sm font-medium text-foreground mb-2">{t('library.result.games')}</p>
              <div className="max-h-40 overflow-y-auto space-y-1 scrollbar-thin">
                {importJob.games?.map((name, i) => (
                  <p key={i} className="text-sm text-muted-foreground">• {name}</p>
                ))}
              </div>
            </div>
          )}
          <Button
            onClick={() => { setImportResultOpen(false); setImportJob(null); }}
            className="w-full rounded-full"
          >
            {t('library.result.done')}
          </Button>
        </div>
      )}
    </DialogContent>
  </Dialog>
);

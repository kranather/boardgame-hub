// ForceCloseDialog of the session detail page (F5-04). Renders the state of useSessionDetail.
import { t } from 'i18next';
import { Label } from '../ui/label';
import { AlertDialog, AlertDialogAction, AlertDialogCancel, AlertDialogContent, AlertDialogDescription, AlertDialogFooter, AlertDialogHeader, AlertDialogTitle } from '../ui/alert-dialog';
import { cn } from '../../lib/utils';
import type { SessionDetail } from './useSessionDetail';
import { formatDate } from '@/i18n/dates';

export const ForceCloseDialog = ({ forceCloseDateId, forceCloseGameId, forceCloseOpen, forceClosing, games, handleForceClose, hasTieOnDate, hasTieOnGame, session, setForceCloseDateId, setForceCloseGameId, setForceCloseOpen, tiedDateIds, tiedGameIds }: Pick<SessionDetail, 'forceCloseDateId' | 'forceCloseGameId' | 'forceCloseOpen' | 'forceClosing' | 'games' | 'handleForceClose' | 'hasTieOnDate' | 'hasTieOnGame' | 'session' | 'setForceCloseDateId' | 'setForceCloseGameId' | 'setForceCloseOpen' | 'tiedDateIds' | 'tiedGameIds'>) => (
  <AlertDialog open={forceCloseOpen} onOpenChange={setForceCloseOpen}>
    <AlertDialogContent className="max-w-lg">
      <AlertDialogHeader>
        <AlertDialogTitle>{t('session.finalizeTitle')}</AlertDialogTitle>
        <AlertDialogDescription>
          {t('session.finalizeText')}
        </AlertDialogDescription>
      </AlertDialogHeader>
      <div className="space-y-4 max-h-[50vh] overflow-y-auto">
        {session.date_poll && (
          <div className="space-y-2">
            <Label className="text-sm font-medium">{t('session.date')}</Label>
            {session.date_poll.options
              .slice()
              .sort((a, b) => new Date(a.date).getTime() - new Date(b.date).getTime())
              .map(option => {
                const voteCount = (session.date_poll?.votes || []).filter(v => v.option_id === option.id).length;
                const isSelected = forceCloseDateId === option.id;
                const isTied = tiedDateIds.has(option.id) && hasTieOnDate;
                return (
                  <div
                    key={option.id}
                    onClick={() => setForceCloseDateId(option.id)}
                    className={cn(
                      'flex items-center justify-between px-3 py-2 rounded-lg text-sm border cursor-pointer transition-colors',
                      isSelected
                        ? 'border-primary bg-primary/10 text-primary'
                        : isTied
                          ? 'border-orange-500/40 bg-orange-500/5 hover:bg-orange-500/10'
                          : 'border-border hover:bg-secondary/50'
                    )}
                  >
                    <span className="font-medium">
                      {formatDate(new Date(option.date), 'dayShortYear')}
                      {option.time && <span className="ml-1 text-muted-foreground font-normal">· {option.time}</span>}
                    </span>
                    <span className="text-xs text-muted-foreground">
                      {isTied ? t('session.votesTied', { count: voteCount }) : t('session.votes', { count: voteCount })}
                    </span>
                  </div>
                );
              })}
          </div>
        )}
        {session.game_poll && (
          <div className="space-y-2">
            <Label className="text-sm font-medium">{t('session.game')}</Label>
            {session.game_poll.options.map(option => {
              const voteCount = (session.game_poll?.votes || []).filter(v => v.option_id === option.id).length;
              const isSelected = forceCloseGameId === option.id;
              const isTied = tiedGameIds.has(option.id) && hasTieOnGame;
              const game = games[option.boardgame_id];
              return (
                <div
                  key={option.id}
                  onClick={() => setForceCloseGameId(option.id)}
                  className={cn(
                    'flex items-center justify-between px-3 py-2 rounded-lg text-sm border cursor-pointer transition-colors',
                    isSelected
                      ? 'border-primary bg-primary/10 text-primary'
                      : isTied
                        ? 'border-orange-500/40 bg-orange-500/5 hover:bg-orange-500/10'
                        : 'border-border hover:bg-secondary/50'
                  )}
                >
                  <span className="font-medium truncate">{game?.canonical_name || t('session.unknownGame')}</span>
                  <span className="text-xs text-muted-foreground shrink-0 ml-2">
                    {isTied ? t('session.votesTied', { count: voteCount }) : t('session.votes', { count: voteCount })}
                  </span>
                </div>
              );
            })}
          </div>
        )}
      </div>
      <AlertDialogFooter>
        <AlertDialogCancel disabled={forceClosing}>{t('session.back')}</AlertDialogCancel>
        <AlertDialogAction
          onClick={handleForceClose}
          disabled={
            forceClosing ||
            (!!session.date_poll && !forceCloseDateId) ||
            (!!session.game_poll && !forceCloseGameId)
          }
        >
          {forceClosing ? t('session.finalizing') : t('session.finalize')}
        </AlertDialogAction>
      </AlertDialogFooter>
    </AlertDialogContent>
  </AlertDialog>
);

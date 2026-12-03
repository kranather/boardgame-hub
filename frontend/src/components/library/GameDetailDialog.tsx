// The details of a game, open from the library grid (F5-05).
import { t } from 'i18next';
import { useState, useEffect, useRef } from 'react';
import { useQuery } from '@tanstack/react-query';
import { Button } from '../ui/button';
import { Badge } from '../ui/badge';
import { Dialog, DialogContent, DialogDescription, DialogTitle } from '../ui/dialog';
import { Dice6, Clock, Loader2, ExternalLink } from 'lucide-react';
import { PlayerCountBar } from '../PlayerCountBar';
import { queryKeys } from '../../lib/queryClient';
import type { BoardGame } from '../../lib/types';
import type { AxiosInstance } from 'axios';

const weightColor = (w: number) => {
  if (w <= 2) return { bg: 'bg-green-500/15', text: 'text-green-400', label: 'text-green-400/70' };
  if (w <= 3) return { bg: 'bg-green-500/15', text: 'text-green-400', label: 'text-green-400/70' };
  if (w <= 4) return { bg: 'bg-yellow-500/15', text: 'text-yellow-400', label: 'text-yellow-400/70' };
  return { bg: 'bg-red-500/15', text: 'text-red-400', label: 'text-red-400/70' };
};

const ratingColor = (r: number) => {
  const floor = Math.min(10, Math.max(1, Math.floor(r)));
  const map: Record<number, string> = {
    10: '#249563', 9: '#249563',
    8: '#2fc482', 7: '#1d8acd',
    6: '#5369a2', 5: '#5369a2',
    4: '#df4751', 3: '#df4751',
    2: '#db303b', 1: '#db303b',
  };
  return map[floor] ?? '#5369a2';
};

interface GameDetailDialogProps {
  gameId: string | null;
  open: boolean;
  onClose: () => void;
  api: () => AxiosInstance;
}

export const GameDetailDialog = ({ gameId, open, onClose, api }: GameDetailDialogProps) => {
  // A game that cannot be loaded shows as "not found"
  const { data: game = null, isLoading: loading } = useQuery<BoardGame | null>({
    queryKey: queryKeys.game(gameId as string),
    queryFn: async () => (await api().get(`/boardgames/${gameId}`)).data,
    enabled: !!gameId,
  });
  const [descExpanded, setDescExpanded] = useState(false);
  useEffect(() => {
    setDescExpanded(false);
  }, [gameId]);

  // the latest onClose, for the listener below, which is set once per opening
  const onCloseRef = useRef(onClose);
  useEffect(() => {
    onCloseRef.current = onClose;
  });

  // Intercept Android back gesture / browser back button to close the dialog
  useEffect(() => {
    if (!open) return;
    window.history.pushState({ gameDialog: true }, '');
    const handlePopState = () => onCloseRef.current();
    window.addEventListener('popstate', handlePopState);
    return () => window.removeEventListener('popstate', handlePopState);
  }, [open]);

  return (
    <Dialog open={open} onOpenChange={(v) => { if (!v) onClose(); }}>
      <DialogContent className="!w-[calc(100%-1.5rem)] sm:!w-full max-w-2xl sm:max-w-3xl max-h-[90vh] overflow-y-auto p-0 rounded-lg">
        {/* Always-present title for screen readers */}
        <DialogTitle className="sr-only">{game?.canonical_name ?? t('library.detail.title')}</DialogTitle>
        <DialogDescription className="sr-only">{t('library.detail.description')}</DialogDescription>
        {loading ? (
          <div className="flex items-center justify-center py-20">
            <Loader2 className="h-8 w-8 animate-spin text-primary" />
          </div>
        ) : !game ? (
          <div className="flex items-center justify-center py-20">
            <p className="text-muted-foreground">{t('library.detail.notFound')}</p>
          </div>
        ) : (
          <div className="flex flex-col sm:flex-row">
            {/* Left: image */}
            <div className="sm:w-56 shrink-0">
              {game.image_url ? (
                <img
                  src={game.image_url}
                  alt={game.canonical_name}
                  className="w-full sm:h-full object-contain bg-secondary/30 sm:rounded-l-lg max-h-56 sm:max-h-none"
                />
              ) : (
                <div className="w-full h-56 sm:h-full bg-secondary/50 flex items-center justify-center sm:rounded-l-lg">
                  <Dice6 className="h-16 w-16 text-muted-foreground" />
                </div>
              )}
            </div>

            {/* Right: details */}
            <div className="flex-1 p-6 space-y-4">
              {/* Header: title + weight top-right */}
              <div className="flex items-start justify-between gap-3 pr-6">
                <div className="flex-1 space-y-1">
                  <p className="text-xl font-semibold leading-tight pr-2">
                    {game.canonical_name}
                    {game.year_released && (
                      <span className="ml-2 text-sm font-normal text-muted-foreground">({game.year_released})</span>
                    )}
                  </p>
                  {game.bgg_id && (
                    <a
                      href={`https://boardgamegeek.com/boardgame/${game.bgg_id}`}
                      target="_blank"
                      rel="noopener noreferrer"
                      className="inline-flex items-center gap-1 text-xs text-primary hover:underline w-fit"
                    >
                      {t('library.detail.viewBgg')} <ExternalLink className="h-3 w-3" />
                    </a>
                  )}
                </div>
                <div className="shrink-0 flex items-start gap-2">
                  {game.average_rating && (() => {
                    const color = ratingColor(game.average_rating);
                    return (
                      <div className="flex flex-col items-center rounded-xl px-3 py-2" style={{ backgroundColor: `${color}22` }}>
                        <div className="flex items-baseline gap-1">
                          <span className="text-2xl font-bold leading-none" style={{ color }}>{game.average_rating.toFixed(1)}</span>
                          <span className="text-sm text-muted-foreground">/ 10</span>
                        </div>
                        <p className="text-[10px] font-semibold uppercase tracking-wide mt-1" style={{ color: `${color}bb` }}>{t('library.detail.avgRating')}</p>
                      </div>
                    );
                  })()}
                  {game.weight && (() => {
                    const wc = weightColor(game.weight);
                    return (
                      <div className={`flex flex-col items-center ${wc.bg} rounded-xl px-3 py-2`}>
                        <div className="flex items-baseline gap-1">
                          <span className={`text-2xl font-bold leading-none ${wc.text}`}>{game.weight.toFixed(1)}</span>
                          <span className="text-sm text-muted-foreground">/ 5</span>
                        </div>
                        <p className={`text-[10px] font-semibold uppercase tracking-wide mt-1 ${wc.label}`}>{t('wizard.games.weight')}</p>
                      </div>
                    );
                  })()}
                </div>
              </div>

              {/* Description */}
              {game.description && (
                <div>
                  <p className={`text-sm text-muted-foreground leading-relaxed ${descExpanded ? '' : 'line-clamp-3'}`}>
                    {game.description}
                  </p>
                  <button
                    onClick={() => setDescExpanded(!descExpanded)}
                    className="text-xs text-primary mt-1 hover:underline"
                  >
                    {descExpanded ? t('library.detail.showLess') : t('library.detail.readMore')}
                  </button>
                </div>
              )}

              {/* Stats: time */}
              {game.playing_time && (
                <div className="flex gap-3">
                  <div className="bg-secondary/40 rounded-lg px-4 py-3 text-center flex-1">
                    <Clock className="h-4 w-4 mx-auto mb-1 text-primary" />
                    <p className="text-sm font-semibold">{t('library.detail.minutes', { count: game.playing_time })}</p>
                    <p className="text-xs text-muted-foreground">{t('library.detail.playTime')}</p>
                  </div>
                </div>
              )}

              {/* Player count — segmented bar */}
              {game.min_players && game.max_players && (
                <div>
                  <p className="text-xs font-semibold text-muted-foreground uppercase tracking-wide mb-3">{t('library.detail.players')}</p>
                  <PlayerCountBar game={game} />
                  <div className="flex gap-3 mt-2">
                    <span className="flex items-center gap-1 text-[10px] text-muted-foreground"><span className="w-2 h-2 rounded-sm bg-purple-500 inline-block" />{t('library.detail.best')}</span>
                    <span className="flex items-center gap-1 text-[10px] text-muted-foreground"><span className="w-2 h-2 rounded-sm bg-green-500 inline-block" />{t('library.detail.recommended')}</span>
                    <span className="flex items-center gap-1 text-[10px] text-muted-foreground"><span className="w-2 h-2 rounded-sm bg-red-400 inline-block" />{t('library.detail.notRecommended')}</span>
                  </div>
                </div>
              )}

              {/* Categories */}
              {(game.categories?.length ?? 0) > 0 && (
                <div>
                  <p className="text-xs font-semibold text-muted-foreground uppercase tracking-wide mb-2">{t('library.detail.categories')}</p>
                  <div className="flex flex-wrap gap-1">
                    {game.categories?.map((cat: string, i: number) => (
                      <Badge key={i} variant="outline" className="text-xs">{cat}</Badge>
                    ))}
                  </div>
                </div>
              )}

              {/* Mechanics / Genres */}
              {(game.genres?.length ?? 0) > 0 && (
                <div>
                  <p className="text-xs font-semibold text-muted-foreground uppercase tracking-wide mb-2">{t('library.detail.mechanics')}</p>
                  <div className="flex flex-wrap gap-1">
                    {game.genres?.map((g: string, i: number) => (
                      <Badge key={i} variant="secondary" className="text-xs">{g}</Badge>
                    ))}
                  </div>
                </div>
              )}
            </div>
          </div>
        )}
        {/* Mobile close button — large tap target, hidden on desktop */}
        <div className="sm:hidden sticky bottom-0 p-3">
          <Button onClick={onClose} variant="outline" className="w-full h-12 text-base rounded-full bg-card">
            {t('library.detail.close')}
          </Button>
        </div>
      </DialogContent>
    </Dialog>
  );
};

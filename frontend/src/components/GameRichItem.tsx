import { Dice6, Clock } from 'lucide-react';
import { t } from 'i18next';
import { Badge } from './ui/badge';
import { PlayerCountBar } from './PlayerCountBar';
import type { BoardGame } from '../lib/types';
import { listImage } from '../lib/library';

export const weightColor = (w: number) => {
  if (w <= 2) return '#4ade80';
  if (w <= 3) return '#facc15';
  return '#f87171';
};

export const ratingColor = (r: number) => {
  const floor = Math.min(10, Math.max(1, Math.floor(r)));
  const map: Record<number, string> = {
    10: '#249563', 9: '#249563', 8: '#2fc482', 7: '#1d8acd',
    6: '#5369a2', 5: '#5369a2', 4: '#df4751', 3: '#df4751',
    2: '#db303b', 1: '#db303b',
  };
  return map[floor] ?? '#5369a2';
};

/**
 * GameRichItem — shared game row used everywhere a game needs to be displayed.
 *
 * Layout (desktop):
 *   [image     ] [name              ] [weight/rating]
 *   [image     ] [time  · desc      ] [weight/rating]
 *   [image     ] [player count bar                  ]
 *
 * Layout (mobile portrait):
 *   [img] [name         ] [W] [R]
 *   [img] [time · desc  ]
 *   [img] [player count bar     ]
 *
 * Props:
 *   game          — full game object
 *   acceptedCount — optional: highlights that player count in the bar
 *   voteCount     — optional: shows a vote count badge
 */
interface GameRichItemProps {
  game: BoardGame;
  acceptedCount?: number;
  voteCount?: number;
}

const GameRichItem = ({ game, acceptedCount, voteCount }: GameRichItemProps) => {
  const wc = game.weight != null ? weightColor(game.weight) : null;
  const rc = game.average_rating != null ? ratingColor(game.average_rating) : null;
  const hasBadges = wc || rc;
  const hasPlayerBar = game.min_players && game.max_players;

  return (
    <div className="flex gap-3 flex-1 min-w-0">
      {/* Thumbnail — fixed column, vertically centered */}
      <div className="shrink-0 self-center">
        {listImage(game) ? (
          <img
            src={listImage(game) ?? undefined}
            alt=""
            loading="lazy"
            decoding="async"
            className="h-16 w-16 sm:h-[4.5rem] sm:w-[4.5rem] rounded-lg object-cover"
          />
        ) : (
          <div className="h-16 w-16 sm:h-[4.5rem] sm:w-[4.5rem] rounded-lg bg-secondary flex items-center justify-center">
            <Dice6 className="h-7 w-7 text-muted-foreground" />
          </div>
        )}
      </div>

      {/* Content grid */}
      <div className="flex-1 min-w-0 grid grid-cols-[1fr_auto] items-start gap-x-3">
        {/* Row 1: name */}
        <p className="font-medium text-foreground text-sm leading-snug truncate self-end">
          {game.canonical_name}
        </p>

        {/* Row 1-2 right: weight + rating badges */}
        {hasBadges ? (
          <div className="row-span-2 flex items-center gap-1 self-center">
            {wc && (
              <div
                className="flex flex-col items-center rounded-lg px-1.5 py-1 sm:px-2.5 sm:py-1.5 min-w-[2rem] sm:min-w-[2.5rem]"
                style={{ backgroundColor: `${wc}22` }}
              >
                <span className="text-sm sm:text-base font-bold leading-none" style={{ color: wc }}>
                  {game.weight?.toFixed(1)}
                </span>
                <span className="text-[8px] sm:text-[9px] font-semibold uppercase tracking-wide" style={{ color: `${wc}99` }}>
                  {t('wizard.games.weight')}
                </span>
              </div>
            )}
            {rc && (
              <div
                className="flex flex-col items-center rounded-lg px-1.5 py-1 sm:px-2.5 sm:py-1.5 min-w-[2rem] sm:min-w-[2.5rem]"
                style={{ backgroundColor: `${rc}22` }}
              >
                <span className="text-sm sm:text-base font-bold leading-none" style={{ color: rc }}>
                  {game.average_rating?.toFixed(1)}
                </span>
                <span className="text-[8px] sm:text-[9px] font-semibold uppercase tracking-wide" style={{ color: `${rc}99` }}>
                  {t('wizard.games.rating')}
                </span>
              </div>
            )}
          </div>
        ) : (
          <div className="row-span-2" />
        )}

        {/* Row 2: time + description */}
        <div className="flex items-center gap-2 min-w-0 self-start">
          {game.playing_time && (
            <span className="flex items-center gap-1 text-xs text-muted-foreground shrink-0">
              <Clock className="h-3 w-3" />{t('library.detail.minutes', { count: game.playing_time })}
            </span>
          )}
          {game.description && (
            <span className="text-xs text-muted-foreground truncate hidden sm:inline">
              {game.description}
            </span>
          )}
          {voteCount != null && (
            <Badge variant="secondary" className="text-xs shrink-0 ml-auto">
              {t('session.votes', { count: voteCount })}
            </Badge>
          )}
        </div>

        {/* Row 3: player count bar — full width */}
        {hasPlayerBar && (
          <div className="col-span-2 mt-2 pt-2 border-t border-border/40">
            <PlayerCountBar game={game} activeCount={acceptedCount} compact />
          </div>
        )}
      </div>
    </div>
  );
};

export default GameRichItem;

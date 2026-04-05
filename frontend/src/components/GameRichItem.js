import { Dice6, Clock } from 'lucide-react';
import { Badge } from './ui/badge';
import { PlayerCountBar } from './PlayerCountBar';

export const weightColor = (w) => {
  if (w <= 2) return '#4ade80';
  if (w <= 3) return '#facc15';
  return '#f87171';
};

export const ratingColor = (r) => {
  const floor = Math.min(10, Math.max(1, Math.floor(r)));
  const map = {
    10: '#249563', 9: '#249563', 8: '#2fc482', 7: '#1d8acd',
    6: '#5369a2', 5: '#5369a2', 4: '#df4751', 3: '#df4751',
    2: '#db303b', 1: '#db303b',
  };
  return map[floor] ?? '#5369a2';
};

/**
 * GameRichItem — shared game row content (thumbnail + info + badges).
 * Renders as a React fragment — must be inside a flex parent.
 *
 * Props:
 *   game          — full game object
 *   acceptedCount — optional: highlights that player count in the bar (voting view)
 *   voteCount     — optional: shows a vote count badge
 */
const GameRichItem = ({ game, acceptedCount, voteCount }) => {
  const wc = game.weight != null ? weightColor(game.weight) : null;
  const rc = game.average_rating != null ? ratingColor(game.average_rating) : null;

  return (
    <>
      {/* Thumbnail */}
      {game.image_url ? (
        <img src={game.image_url} alt="" className="h-12 w-12 rounded object-cover shrink-0 self-center" />
      ) : (
        <div className="h-12 w-12 rounded bg-secondary flex items-center justify-center shrink-0 self-center">
          <Dice6 className="h-6 w-6 text-muted-foreground" />
        </div>
      )}

      {/* Info */}
      <div className="flex-1 min-w-0 flex flex-col justify-center gap-1">
        <div className="flex items-center gap-2 flex-wrap">
          <p className="font-medium text-foreground text-sm leading-tight">{game.canonical_name}</p>
          {game.playing_time && (
            <span className="flex items-center gap-1 text-xs text-muted-foreground shrink-0">
              <Clock className="h-3 w-3" />{game.playing_time}min
            </span>
          )}
        </div>
        <PlayerCountBar game={game} activeCount={acceptedCount} compact />
      </div>

      {/* Right: weight + rating badges — hidden on mobile, visible from sm up */}
      <div className="hidden sm:flex shrink-0 flex-col items-end gap-1 self-center">
        <div className="flex items-center gap-1">
          {wc && (
            <div className="flex flex-col items-center rounded-lg px-2.5 py-1.5 min-w-[2.5rem]" style={{ backgroundColor: `${wc}22` }}>
              <span className="text-base font-bold leading-none" style={{ color: wc }}>{game.weight.toFixed(1)}</span>
              <span className="text-[9px] font-semibold uppercase tracking-wide" style={{ color: `${wc}99` }}>Weight</span>
            </div>
          )}
          {rc && (
            <div className="flex flex-col items-center rounded-lg px-2.5 py-1.5 min-w-[2.5rem]" style={{ backgroundColor: `${rc}22` }}>
              <span className="text-base font-bold leading-none" style={{ color: rc }}>{game.average_rating.toFixed(1)}</span>
              <span className="text-[9px] font-semibold uppercase tracking-wide" style={{ color: `${rc}99` }}>Avg.Rat.</span>
            </div>
          )}
        </div>
        {voteCount != null && (
          <Badge variant="secondary" className="text-xs">{voteCount} vote{voteCount !== 1 ? 's' : ''}</Badge>
        )}
      </div>

      {/* Vote count only — always visible on mobile when present */}
      {voteCount != null && (
        <Badge variant="secondary" className="sm:hidden shrink-0 self-center text-xs">
          {voteCount} vote{voteCount !== 1 ? 's' : ''}
        </Badge>
      )}
    </>
  );
};

export default GameRichItem;

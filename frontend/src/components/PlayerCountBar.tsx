import type { BoardGame } from '../lib/types';

/**
 * PlayerCountBar — segmented horizontal bar showing player count recommendations.
 *
 * Props:
 *  game         — game object with min_players, max_players, player_count
 *  activeCount  — optional: highlight this player count (used in voting/session view)
 *  compact      — smaller bar height, used inside list items
 */
interface PlayerCountBarProps {
  game: Pick<BoardGame, 'min_players' | 'max_players' | 'player_count'> | null | undefined;
  activeCount?: number;
  compact?: boolean;
}

export const PlayerCountBar = ({ game, activeCount, compact = false }: PlayerCountBarProps) => {
  if (!game?.min_players || !game?.max_players) return null;
  const { min_players, max_players } = game;

  const players = Array.from(
    { length: max_players - min_players + 1 },
    (_, i) => min_players + i
  );

  const getRec = (n: number) =>
    game.player_count?.[String(n)] ?? null;

  const barColor = (rec: string | null, isActive: boolean) => {
    if (isActive) return 'bg-primary';
    if (rec === 'Best') return 'bg-purple-500';
    if (rec === 'Recommended') return 'bg-green-500';
    if (rec === 'Not Recommended') return 'bg-red-400';
    return 'bg-secondary/60';
  };

  const labelColor = (rec: string | null, isActive: boolean) => {
    if (isActive) return 'text-primary font-extrabold';
    if (rec === 'Best') return 'text-purple-300';
    if (rec === 'Recommended') return 'text-green-400';
    if (rec === 'Not Recommended') return 'text-red-400';
    return 'text-muted-foreground';
  };

  const barHeight = (rec: string | null, isActive: boolean) => {
    if (isActive) return compact ? 'h-4' : 'h-7';
    if (rec === 'Best') return compact ? 'h-4' : 'h-7';
    if (rec === 'Recommended') return compact ? 'h-3' : 'h-5';
    return compact ? 'h-1.5' : 'h-3';
  };

  return (
    <div className="w-full">
      {/* Bar */}
      <div className="flex items-end gap-px">
        {players.map((n) => {
          const rec = getRec(n);
          const isActive = n === activeCount;
          return (
            <div
              key={n}
              className={[
                'flex-1 transition-all',
                barHeight(rec, isActive),
                barColor(rec, isActive),
              ].join(' ')}
            />
          );
        })}
      </div>
      {/* Labels */}
      <div className="flex gap-px mt-1">
        {players.map((n) => {
          const rec = getRec(n);
          const isActive = n === activeCount;
          return (
            <span
              key={n}
              className={[
                'flex-1 text-center leading-none',
                compact ? 'text-[9px]' : 'text-[11px]',
                labelColor(rec, isActive),
              ].join(' ')}
            >
              {n}
            </span>
          );
        })}
      </div>
    </div>
  );
};

export default PlayerCountBar;

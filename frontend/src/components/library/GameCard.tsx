// One game of the library grid (F5-05).
import { t } from 'i18next';
import { Card, CardContent } from '../ui/card';
import { Button } from '../ui/button';
import { Badge } from '../ui/badge';
import { Dice6, Clock, Users, Star, Trash2, Eye, EyeOff } from 'lucide-react';
import { isGameVisible } from '../../lib/library';
import { GameImage } from '../GameImage';
import type { LibraryGame } from '../../lib/types';

interface GameCardProps {
  game: LibraryGame;
  index: number;
  onRemove: () => void;
  onToggleVisibility: () => void;
  onSelect: () => void;
  small?: boolean;
}

export const GameCard = ({ game, index, onRemove, onToggleVisibility, onSelect, small = false }: GameCardProps) => {
  const visible = isGameVisible(game);
  return (
    <Card
      className={`bg-card border-border card-hover group relative overflow-hidden cursor-pointer ${visible ? '' : 'opacity-60'}`}
      style={{ animationDelay: `${index * 30}ms` }}
      onClick={onSelect}
    >
      {game.image_url || game.thumbnail_url ? (
        <div className="aspect-square overflow-hidden bg-secondary/50">
          <GameImage
            thumbnail={game.thumbnail_url}
            image={game.image_url}
            alt={game.canonical_name}
            className="transition-transform duration-300 group-hover:scale-105"
          />
        </div>
      ) : (
        <div className="aspect-square bg-secondary/50 flex items-center justify-center">
          <Dice6 className={small ? "h-8 w-8 text-muted-foreground" : "h-12 w-12 text-muted-foreground"} />
        </div>
      )}
      <CardContent className={small ? "p-2" : "p-3"}>
        <p className={`font-medium text-foreground truncate ${small ? 'text-xs' : 'text-sm'}`} title={game.canonical_name}>
          {game.canonical_name}
        </p>
        {!small && game.year_released && (
          <p className="text-xs text-muted-foreground">({game.year_released})</p>
        )}
        {!small && (
          <div className="flex flex-wrap items-center gap-2 mt-1 text-xs text-muted-foreground">
            {game.min_players && game.max_players && (
              <span className="flex items-center gap-1">
                <Users className="h-3 w-3" />
                {game.min_players}-{game.max_players}
              </span>
            )}
            {game.playing_time && (
              <span className="flex items-center gap-1">
                <Clock className="h-3 w-3" />
                {game.playing_time}m
              </span>
            )}
            {game.weight && (
              <span className="flex items-center gap-1">
                <Star className="h-3 w-3" />
                {game.weight.toFixed(1)}
              </span>
            )}
          </div>
        )}
        {!small && (
          <div className="flex flex-wrap gap-1 mt-2">
            {game.categories?.slice(0, 2).map((cat: string, i: number) => (
              <Badge key={i} variant="outline" className="text-xs py-0">{cat}</Badge>
            ))}
            {game.bgg_id && (
              <Badge variant="secondary" className="text-xs py-0">BGG</Badge>
            )}
          </div>
        )}
      </CardContent>
      <Button
        variant="ghost"
        size="icon"
        // Shown on hover with a mouse; always on touch screens, which have no
        // hover (GH-10); and with the keyboard focus.
        className="absolute top-2 right-2 opacity-0 group-hover:opacity-100 [@media(hover:none)]:opacity-100 focus-visible:opacity-100 transition-opacity bg-background/80 hover:bg-destructive hover:text-destructive-foreground rounded-full h-8 w-8"
        onClick={(e) => { e.stopPropagation(); onRemove(); }}
        title={t('library.remove')}
        aria-label={t('library.remove')}
        data-testid={`library-remove-${game.id}`}
      >
        <Trash2 className="h-4 w-4" />
      </Button>
      <Button
        variant="ghost"
        size="icon"
        className={`absolute top-2 left-2 transition-opacity bg-background/80 rounded-full h-8 w-8 ${
          visible ? 'opacity-80 hover:opacity-100' : 'text-muted-foreground'
        }`}
        onClick={(e) => { e.stopPropagation(); onToggleVisibility(); }}
        title={visible ? t('library.hide') : t('library.hiddenHint')}
        aria-label={visible ? t('library.hide') : t('library.show')}
        aria-pressed={!visible}
        data-testid={`library-visibility-${game.id}`}
      >
        {visible ? <Eye className="h-4 w-4" /> : <EyeOff className="h-4 w-4" />}
      </Button>
    </Card>
  );
};

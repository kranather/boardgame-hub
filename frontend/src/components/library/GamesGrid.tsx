// The grid of games and expansions, or the empty state (F5-05).
import { t } from 'i18next';
import { Card, CardContent } from '../ui/card';
import { Button } from '../ui/button';
import { Dice6, Import } from 'lucide-react';
import { GameCard } from './GameCard';
import type { Library } from './useLibrary';

export const GamesGrid = ({ games, setImportDialogOpen, handleRemoveFromLibrary, handleToggleVisibility, setSelectedGameId }: Pick<Library, 'games' | 'setImportDialogOpen' | 'handleRemoveFromLibrary' | 'handleToggleVisibility' | 'setSelectedGameId'>) => {
  const baseGames = games.filter(g => !g.subtype || g.subtype === 'boardgame');
  const expansions = games.filter(g => g.subtype === 'boardgameexpansion');

  if (games.length === 0) {
    return (
      <Card className="bg-card border-border">
        <CardContent className="flex flex-col items-center justify-center py-16">
          <Dice6 className="h-16 w-16 text-muted-foreground mb-4" />
          <h3 className="text-xl font-semibold text-foreground mb-2">{t('library.empty.title')}</h3>
          <p className="text-muted-foreground text-center max-w-md mb-6">
            {t('library.empty.description')}
          </p>
          <div className="flex gap-3">
            <Button variant="outline" className="rounded-full" onClick={() => setImportDialogOpen(true)}>
              <Import className="h-4 w-4 mr-2" /> {t('library.empty.import')}
            </Button>
          </div>
        </CardContent>
      </Card>
    );
  }

  return (
    <div className="space-y-8">
      {/* Boardgames section */}
      {baseGames.length > 0 && (
        <div>
          <div className="grid grid-cols-2 md:grid-cols-4 lg:grid-cols-5 gap-4">
            {baseGames.map((game, index) => (
              <GameCard
                key={game.id}
                game={game}
                index={index}
                onRemove={() => handleRemoveFromLibrary(game.id)}
                onToggleVisibility={() => handleToggleVisibility(game)}
                onSelect={() => setSelectedGameId(game.id)}
              />
            ))}
          </div>
        </div>
      )}

      {/* Expansions section */}
      {expansions.length > 0 && (
        <div>
          <div className="flex items-center gap-2 mb-3">
            <h2 className="text-sm font-semibold text-muted-foreground uppercase tracking-wide">
              {t('library.expansions')}
            </h2>
            <span className="text-xs text-muted-foreground/60">({expansions.length})</span>
          </div>
          <div className="grid grid-cols-3 md:grid-cols-5 lg:grid-cols-7 gap-3">
            {expansions.map((game, index) => (
              <GameCard
                key={game.id}
                game={game}
                index={index}
                small
                onRemove={() => handleRemoveFromLibrary(game.id)}
                onToggleVisibility={() => handleToggleVisibility(game)}
                onSelect={() => setSelectedGameId(game.id)}
              />
            ))}
          </div>
        </div>
      )}
    </div>
  );
      
};
